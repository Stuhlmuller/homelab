#!/usr/bin/env bash
set -euo pipefail
umask 077

mode=ci
if [[ "${1:-}" == --local-upload ]]; then
  mode=local
  [[ $# == 9 ]] || exit 2
  [[ "$2" == --expected-sha && "$4" == --expected-pvc-uid &&
     "$6" == --expected-pv-uid && "$8" == --receipt-dir ]] || exit 2
  checkpoint_sha="$3"
  EXPECTED_PVC_UID="$5"
  EXPECTED_PV_UID="$7"
  receipt_dir="$9"
  [[ "${GITHUB_ACTIONS:-}" != true && "$checkpoint_sha" =~ ^[0-9a-f]{40}$ &&
     "$EXPECTED_PVC_UID" =~ ^[0-9a-f-]{36}$ &&
     "$EXPECTED_PV_UID" =~ ^[0-9a-f-]{36}$ &&
     "$receipt_dir" == /* && ! -L "$receipt_dir" ]] || exit 2
  [[ "$(git rev-parse --show-toplevel)" == "$PWD" &&
     -z "$(git status --porcelain --untracked-files=all)" &&
     "$(git rev-parse HEAD)" == "$checkpoint_sha" ]] || exit 1
else
  [[ $# == 0 && "${GITHUB_ACTIONS:-}" == true &&
     "${GITHUB_REPOSITORY:-}" == Stuhlmuller/homelab &&
     "${GITHUB_SHA:-}" =~ ^[0-9a-f]{40}$ &&
     "${EXPECTED_SHA:-}" == "$GITHUB_SHA" &&
     "${EXPECTED_PVC_UID:-}" =~ ^[0-9a-f-]{36}$ &&
     "${EXPECTED_PV_UID:-}" =~ ^[0-9a-f-]{36}$ &&
     "${GITHUB_RUN_ID:-}" =~ ^[1-9][0-9]*$ &&
     "${GITHUB_RUN_ATTEMPT:-}" =~ ^[1-9][0-9]*$ ]] || exit 2
  checkpoint_sha="$GITHUB_SHA"
  checkpoint_run_id="$GITHUB_RUN_ID"
  checkpoint_attempt="$GITHUB_RUN_ATTEMPT"
fi
verify_current_main() {
  [[ "$checkpoint_sha" == "$(gh api repos/Stuhlmuller/homelab/git/ref/heads/main --jq .object.sha)" ]] || return 1
  if [[ "$mode" == local ]]; then
    [[ "$(git rev-parse HEAD)" == "$checkpoint_sha" &&
       -z "$(git status --porcelain --untracked-files=all)" ]] || return 1
  fi
}
verify_current_main
if [[ "$mode" == local ]]; then
  receipt_dir="$(realpath "$receipt_dir")"
  python3 - "$receipt_dir" <<'PY' || exit 1
import os
import stat
import sys

path = sys.argv[1]
info = os.stat(path)
if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid():
    raise SystemExit(1)
if stat.S_IMODE(info.st_mode) != 0o700:
    raise SystemExit(1)
PY
  case "$receipt_dir/" in "$PWD/"*) exit 1 ;; esac
  kubectl config view --minify --raw -o json |
    jq -e '(.clusters | length) == 1 and
      .clusters[0].cluster.server == "https://10.1.0.199:6443" and
      .clusters[0].cluster."insecure-skip-tls-verify" != true and
      .clusters[0].cluster."proxy-url" == null and
      ((.clusters[0].cluster."certificate-authority-data" // "") | length > 0)' >/dev/null
  checkpoint_run_id="$(python3 -c 'import time; print(time.time_ns())')"
  checkpoint_attempt=1
fi

aws_checkpoint() {
  if [[ "$mode" == local ]]; then
    aws --profile default "$@"
  else
    aws "$@"
  fi
}

bucket="$(sed -nE 's/^[[:space:]]*bucket[[:space:]]*=[[:space:]]*"([a-z0-9-]+)"[[:space:]]*$/\1/p' IaC/homelab/us-west-2/operator/application-backup-storage.hcl)"
[[ "$bucket" =~ ^homelab-application-backups-([0-9]{12})-us-east-1$ ]] || exit 1
account="${BASH_REMATCH[1]}"
[[ "$(aws_checkpoint --region us-east-1 sts get-caller-identity --query Account --output text)" == "$account" ]] || exit 1
[[ "$(aws_checkpoint --region us-east-1 s3api get-bucket-versioning --bucket "$bucket" --expected-bucket-owner "$account" --query Status --output text)" == Enabled ]] || exit 1
[[ "$(aws_checkpoint --region us-east-1 s3api get-bucket-encryption --bucket "$bucket" --expected-bucket-owner "$account" --query 'ServerSideEncryptionConfiguration.Rules[0].ApplyServerSideEncryptionByDefault.SSEAlgorithm' --output text)" == aws:kms ]] || exit 1

image="$(yq -r 'select(.kind == "Deployment" and .metadata.name == "langfuse-postgres") | .spec.template.spec.containers[] | select(.name == "postgres") | .image' clusters/homelab/apps/langfuse/datastores.yaml)"
[[ "$image" =~ ^harbor\.stinkyboi\.com/mirror/docker\.io/pgvector/pgvector:[^@]+@sha256:[0-9a-f]{64}$ ]] || exit 1
restore_image="docker.io/pgvector/pgvector@${image##*@}"
[[ "$(kubectl auth can-i get deployments -n langfuse)" == yes ]] || exit 1
[[ "$(kubectl auth can-i list pods -n langfuse)" == yes ]] || exit 1
[[ "$(kubectl auth can-i get replicasets -n langfuse)" == yes ]] || exit 1
[[ "$(kubectl auth can-i get persistentvolumeclaims -n langfuse)" == yes ]] || exit 1
[[ "$(kubectl auth can-i get persistentvolumes)" == yes ]] || exit 1
[[ "$(kubectl auth can-i create pods/exec -n langfuse)" == yes ]] || exit 1
select_deployment() {
  kubectl -n langfuse get deployment langfuse-postgres -o json |
    jq -er --arg image "$image" '
      select(.spec.replicas == 1 and .status.readyReplicas == 1 and
        .status.updatedReplicas == 1 and .status.observedGeneration == .metadata.generation and
        ([.spec.template.spec.containers[] | select(.name == "postgres" and .image == $image and
          ([.volumeMounts[] | select(.name == "data" and .mountPath == "/var/lib/postgresql/data")] | length == 1))] | length == 1) and
        ([.spec.template.spec.volumes[] | select(.name == "data" and
          .persistentVolumeClaim.claimName == "langfuse-postgres-data")] | length == 1)) |
      .metadata.uid'
}
deployment_uid="$(select_deployment)"
[[ "$deployment_uid" =~ ^[0-9a-f-]{36}$ ]] || exit 1

select_binding() {
  local claim_record claim_uid pv_name pv_uid
  claim_record="$(kubectl -n langfuse get pvc langfuse-postgres-data -o json |
    jq -er '
      select(.kind == "PersistentVolumeClaim" and .metadata.namespace == "langfuse" and
        .metadata.name == "langfuse-postgres-data" and .metadata.deletionTimestamp == null and
        .status.phase == "Bound" and
        .spec.storageClassName == "nfs-default" and .spec.accessModes == ["ReadWriteOnce"]) |
      [.metadata.uid, .spec.volumeName] | @tsv')"
  IFS=$'\t' read -r claim_uid pv_name <<<"$claim_record"
  [[ "$claim_uid" == "$EXPECTED_PVC_UID" && "$pv_name" == "pvc-$claim_uid" ]] || return 1
  pv_uid="$(kubectl get pv "$pv_name" -o json |
    jq -er --arg name "$pv_name" --arg claim_uid "$claim_uid" '
      select(.kind == "PersistentVolume" and .metadata.name == $name and
        .metadata.deletionTimestamp == null and
        .status.phase == "Bound" and .spec.storageClassName == "nfs-default" and
        .spec.persistentVolumeReclaimPolicy == "Retain" and
        .spec.nfs.server == "10.1.0.2" and
        .spec.nfs.path == ("/homelab/langfuse-langfuse-postgres-data-pvc-" + $claim_uid) and
        .spec.claimRef.namespace == "langfuse" and
        .spec.claimRef.name == "langfuse-postgres-data" and
        .spec.claimRef.uid == $claim_uid) | .metadata.uid')"
  [[ "$pv_uid" == "$EXPECTED_PV_UID" ]] || return 1
  printf '%s\t%s\t%s\n' "$claim_uid" "$pv_name" "$pv_uid"
}
binding_record="$(select_binding)"
IFS=$'\t' read -r claim_uid pv_name pv_uid <<<"$binding_record"

select_pod() {
  # kubectl get pods -o json emits a generic List without the server's list resourceVersion.
  kubectl get --raw '/api/v1/namespaces/langfuse/pods?labelSelector=app.kubernetes.io%2Fname%3Dlangfuse%2Capp.kubernetes.io%2Finstance%3Dlangfuse%2Capp.kubernetes.io%2Fcomponent%3Dpostgresql' |
    jq -er --arg image "$image" '
      select(.kind == "PodList" and
        (.metadata.resourceVersion | type == "string" and . != "" and . != "0") and
        (.metadata.continue // "") == "" and (.items | type == "array")) |
      .items | if length == 1 then .[0] else error("expected exactly one PostgreSQL Pod") end |
      select(.metadata.deletionTimestamp == null and .status.phase == "Running" and
        ([.spec.containers[] | select(.name == "postgres" and .image == $image and
          ([.volumeMounts[] | select(.name == "data" and .mountPath == "/var/lib/postgresql/data")] | length == 1))] | length == 1) and
        ([.spec.volumes[] | select(.name == "data" and
          .persistentVolumeClaim.claimName == "langfuse-postgres-data")] | length == 1) and
        ([.status.containerStatuses[] | select(.name == "postgres" and .ready == true)] | length == 1)) |
      ([.metadata.ownerReferences[]? | select(.controller == true and .kind == "ReplicaSet")] ) as $owners |
      select($owners | length == 1) |
      [.metadata.name, .metadata.uid, $owners[0].name, $owners[0].uid] | @tsv'
}
pod_record="$(select_pod)"
read -r pod pod_uid replica_set replica_set_uid <<<"$pod_record"
[[ "$pod" =~ ^langfuse-postgres-[a-z0-9-]+$ && "$pod_uid" =~ ^[0-9a-f-]{36}$ &&
   "$replica_set" =~ ^langfuse-postgres-[a-z0-9]+$ && "$replica_set_uid" =~ ^[0-9a-f-]{36}$ ]] || exit 1
verify_replica_set() {
  kubectl -n langfuse get replicaset "$replica_set" -o json |
    jq -e --arg uid "$replica_set_uid" --arg deployment "$deployment_uid" '
      .metadata.uid == $uid and
      ([.metadata.ownerReferences[]? | select(.controller == true and .kind == "Deployment" and
        .name == "langfuse-postgres" and .uid == $deployment)] | length == 1)' >/dev/null
}
verify_replica_set

# shortcut: one GiB bound fits single PUT and hosted-runner scratch; use multipart and larger runner if this database grows.
database_bytes="$(kubectl -n langfuse exec "$pod" -c postgres -- \
  psql -XAt -w -U langfuse -d langfuse -c 'SELECT pg_database_size(current_database())')"
[[ "$database_bytes" =~ ^[1-9][0-9]*$ && "$database_bytes" -lt 1073741824 ]] || exit 1

# Prove the hosted runner can pull the pinned image before creating a dump.
if [[ "$mode" == ci ]]; then
  docker pull "$restore_image" >/dev/null
fi

work="$(mktemp -d)"
container=
volume=
cleanup() {
  if [[ -n "$container" ]]; then docker rm -f "$container" >/dev/null 2>&1 || true; fi
  if [[ -n "$volume" ]]; then docker volume rm -f "$volume" >/dev/null 2>&1 || true; fi
  rm -rf -- "$work"
}
trap cleanup EXIT

kubectl -n langfuse exec "$pod" -c postgres -- \
  pg_dump --format=custom --no-owner --no-privileges --no-password \
  -U langfuse -d langfuse >"$work/langfuse.dump"
[[ "$(select_deployment)" == "$deployment_uid" && "$(select_pod)" == "$pod_record" ]] || exit 1
verify_replica_set
[[ "$(select_binding)" == "$binding_record" ]] || exit 1
bytes="$(wc -c <"$work/langfuse.dump" | tr -d '[:space:]')"
[[ "$bytes" =~ ^[1-9][0-9]*$ && "$bytes" -lt 1073741824 ]] || exit 1
checksum="$(openssl dgst -sha256 -binary "$work/langfuse.dump" | openssl base64 -A)"
digest="$(sha256sum "$work/langfuse.dump" | cut -d' ' -f1)"
if [[ "$mode" == local ]]; then verify_current_main; fi

key="langfuse/postgresql/${checkpoint_sha}/${checkpoint_run_id}/${checkpoint_attempt}/langfuse.dump"
aws_checkpoint --region us-east-1 s3api list-object-versions --bucket "$bucket" \
  --expected-bucket-owner "$account" --prefix "$key" --output json |
  jq -e --arg key "$key" '[.Versions[]?, .DeleteMarkers[]?] | all(.Key != $key)' >/dev/null
put="$(aws_checkpoint --region us-east-1 s3api put-object --bucket "$bucket" --key "$key" \
  --expected-bucket-owner "$account" --body "$work/langfuse.dump" \
  --server-side-encryption aws:kms --if-none-match '*' \
  --metadata "source-revision=$checkpoint_sha,source-pvc-uid=$claim_uid,source-pv-uid=$pv_uid" \
  --checksum-algorithm SHA256 --checksum-sha256 "$checksum")"
version="$(jq -er '.VersionId | select(type == "string" and . != "" and . != "null")' <<<"$put")"
head="$(aws_checkpoint --region us-east-1 s3api head-object --bucket "$bucket" --key "$key" \
  --expected-bucket-owner "$account" --version-id "$version" --checksum-mode ENABLED)"
jq -e --arg version "$version" --arg checksum "$checksum" --argjson bytes "$bytes" \
  --arg revision "$checkpoint_sha" --arg pvc "$claim_uid" --arg pv "$pv_uid" \
  '.VersionId == $version and .ChecksumSHA256 == $checksum and
    .ContentLength == $bytes and .ServerSideEncryption == "aws:kms" and
    .Metadata["source-revision"] == $revision and
    .Metadata["source-pvc-uid"] == $pvc and .Metadata["source-pv-uid"] == $pv' <<<"$head" >/dev/null
aws_checkpoint --region us-east-1 s3api get-object --bucket "$bucket" --key "$key" \
  --expected-bucket-owner "$account" --version-id "$version" --checksum-mode ENABLED \
  "$work/retrieved.dump" >"$work/readback.json"
jq -e --arg version "$version" --arg checksum "$checksum" --argjson bytes "$bytes" \
  --arg revision "$checkpoint_sha" --arg pvc "$claim_uid" --arg pv "$pv_uid" \
  '.VersionId == $version and .ChecksumSHA256 == $checksum and
    .ContentLength == $bytes and .ServerSideEncryption == "aws:kms" and
    .Metadata["source-revision"] == $revision and
    .Metadata["source-pvc-uid"] == $pvc and .Metadata["source-pv-uid"] == $pv' "$work/readback.json" >/dev/null
[[ "$(sha256sum "$work/retrieved.dump" | cut -d' ' -f1)" == "$digest" ]] || exit 1

if [[ "$mode" == local ]]; then
  verify_current_main
  receipt="$(mktemp "$receipt_dir/langfuse-checkpoint-pending.XXXXXXXX")"
  printf 'Pending Langfuse PostgreSQL restore: key=%s version=%s sha256=%s bytes=%s pvc_uid=%s pv=%s pv_uid=%s\n' \
    "$key" "$version" "$digest" "$bytes" "$claim_uid" "$pv_name" "$pv_uid" >"$receipt"
  printf 'Pending receipt: %s\n' "$receipt"
  exit 0
fi

volume="langfuse-checkpoint-${checkpoint_run_id}-${checkpoint_attempt}"
docker volume create "$volume" >/dev/null
container="$(docker run --detach --rm --pull never --network none \
  --mount "type=volume,src=$volume,dst=/var/lib/postgresql/data" \
  --mount "type=bind,src=$work/retrieved.dump,dst=/checkpoint.dump,readonly" \
  --env POSTGRES_DB=langfuse --env POSTGRES_USER=langfuse \
  --env POSTGRES_HOST_AUTH_METHOD=trust "$restore_image")"
ready=false
# The temporary init server accepts sockets before the final server starts.
for _ in {1..60}; do
  if docker exec "$container" pg_isready -h 127.0.0.1 -U langfuse -d langfuse >/dev/null 2>&1; then
    ready=true
    break
  fi
  sleep 2
done
[[ "$ready" == true ]] || exit 1
docker exec "$container" pg_restore --clean --if-exists --exit-on-error \
  --no-owner --no-privileges \
  -U langfuse -d langfuse /checkpoint.dump >/dev/null
tables="$(docker exec "$container" psql -XAt -w -U langfuse -d langfuse \
  -v ON_ERROR_STOP=1 -c "SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public' AND table_type = 'BASE TABLE'")"
[[ "$tables" =~ ^[1-9][0-9]*$ ]] || exit 1
[[ "$(select_binding)" == "$binding_record" ]] || exit 1

printf 'Verified Langfuse PostgreSQL checkpoint: key=%s version=%s sha256=%s bytes=%s tables=%s pvc_uid=%s pv=%s pv_uid=%s\n' \
  "$key" "$version" "$digest" "$bytes" "$tables" "$claim_uid" "$pv_name" "$pv_uid" >"${RUNNER_TEMP:?}/langfuse-checkpoint-receipt"

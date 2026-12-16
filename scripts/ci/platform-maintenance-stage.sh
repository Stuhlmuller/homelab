#!/usr/bin/env bash
# Protected, source-pinned entry point. Activation remains false until the
# private recovery, publication, and isolated-canary gates are fulfilled.
set -euo pipefail
umask 077

stage="${RUN_STAGE:-}"
case "$stage" in
  inspect|cilium-route-preflight|cilium-evacuate-worker|canary-admit|canary-release|qualify|ownership-capture|ownership-approve|owned-cleanup|talos-1.11.6|talos-1.12.12|talos-1.13.11|talos-1.14.4|kubernetes-1.35.9) ;;
  *) exit 2 ;;
esac
[[ "${GITHUB_ACTIONS:-}" == true && "${GITHUB_REF:-}" == refs/heads/main &&
   "${GITHUB_SHA:-}" =~ ^[0-9a-f]{40}$ && "${EXPECTED_SHA:-}" == "$GITHUB_SHA" &&
   "${GITHUB_RUN_ID:-}" =~ ^[0-9]+$ ]] || exit 2
[[ "$GITHUB_SHA" == "$(gh api repos/Stuhlmuller/homelab/branches/main --jq .commit.sha)" ]] || exit 1

config=scripts/config/platform-maintenance.json
jq -e '.schemaVersion == 1 and .sourceRevisionPolicy == "exact-current-main-sha-from-protected-workflow"' "$config" >/dev/null
if [[ "$stage" == canary-admit || "$stage" == canary-release ]]; then
  jq -e '(.canary.node | type) == "string"' "$config" >/dev/null
elif [[ "$stage" != inspect && "$stage" != cilium-route-preflight && "$stage" != cilium-evacuate-worker ]]; then
  jq -e '.activationEnabled == true and (.canary.node | type == "string")' "$config" >/dev/null
fi

work="$(mktemp -d)"
chmod 700 "$work"
private_log="$work/tunnel.log"
tunnel_pid=
cleanup() {
  if [[ -n "$tunnel_pid" ]]; then
    kill "$tunnel_pid" 2>/dev/null || true
    wait "$tunnel_pid" 2>/dev/null || true
  fi
  if [[ -d "$work" ]]; then rm -rf -- "$work"; fi
}
trap cleanup EXIT

bucket="$(terragrunt render --config IaC/homelab/us-west-2/operator/application-backup-storage.hcl --json --write=false --log-disable | jq -er .inputs.bucket)"
[[ "$(aws s3api get-bucket-versioning --bucket "$bucket" --query Status --output text)" == Enabled ]]
[[ "$(aws s3api get-bucket-encryption --bucket "$bucket" \
  --query 'ServerSideEncryptionConfiguration.Rules[0].ApplyServerSideEncryptionByDefault.SSEAlgorithm' \
  --output text)" == 'aws:kms' ]]

retain_result() {
  local result="$1" name="$2" key response checksum version readback
  [[ -f "$result" && ! -L "$result" && "$(stat -c %a "$result")" == 600 &&
     "$(stat -c %s "$result")" -le 1048576 ]] || exit 1
  key="openclaw-enterprise/platform/${GITHUB_SHA}/${GITHUB_RUN_ID}/${name}.json"
  checksum="$(openssl dgst -sha256 -binary "$result" | base64 -w0)"
  response="$(aws s3api put-object --bucket "$bucket" --key "$key" --body "$result" \
    --server-side-encryption aws:kms --if-none-match '*' \
    --checksum-algorithm SHA256 --checksum-sha256 "$checksum")"
  version="$(jq -er .VersionId <<<"$response")"
  [[ "$version" != null && "$version" != "" ]] || exit 1
  readback="$(aws s3api head-object --bucket "$bucket" --key "$key" \
    --version-id "$version" --checksum-mode ENABLED)"
  jq -e --arg version "$version" --arg checksum "$checksum" \
    '.VersionId == $version and .ChecksumSHA256 == $checksum and .ServerSideEncryption == "aws:kms"' \
    <<<"$readback" >/dev/null
}

finish_cilium_preflight() {
  local stage_status="$1" receipt_status
  trap - EXIT
  set +e
  (
    set -e
    jq -n --arg stage "$stage" --arg sourceSha "$GITHUB_SHA" --arg runId "$GITHUB_RUN_ID" \
      --arg runAttempt "$preflight_attempt" --arg phase "$preflight_phase" \
      --argjson verifiedApiHostCount "${verified_api_host_count:-null}" \
      --argjson exitCode "$stage_status" --rawfile detail "$work/cilium-route-check.log" \
      '{format: 1, stage: $stage, sourceSha: $sourceSha, runId: $runId,
        runAttempt: $runAttempt, phase: $phase, exitCode: $exitCode,
        verified: ($exitCode == 0), detail: $detail} +
       (if $verifiedApiHostCount == null then {} else {verifiedApiHostCount: $verifiedApiHostCount} end)' >"$work/cilium-route-preflight.json"
    retain_result "$work/cilium-route-preflight.json" "${stage}-${preflight_attempt}"
  )
  receipt_status=$?
  cleanup
  if ((receipt_status != 0)); then exit "$receipt_status"; fi
  exit "$stage_status"
}

load_receipt() {
  local key="$1" target="$2" versions version metadata checksum actual
  versions="$(aws s3api list-object-versions --bucket "$bucket" --prefix "$key" --no-paginate)"
  version="$(jq -er --arg key "$key" '
    if .IsTruncated == false and (.DeleteMarkers // []) == [] and
       (.Versions | length) == 1 and .Versions[0].Key == $key and
       (.Versions[0].IsLatest == true) and
       (.Versions[0].VersionId | type == "string" and . != "" and . != "null")
    then .Versions[0].VersionId else empty end' <<<"$versions")"
  metadata="$(aws s3api head-object --bucket "$bucket" --key "$key" \
    --version-id "$version" --checksum-mode ENABLED)"
  checksum="$(jq -er --arg version "$version" '
    select(.VersionId == $version and .ServerSideEncryption == "aws:kms" and
      (.ContentLength | type == "number" and . >= 1 and . <= 1048576)) |
    .ChecksumSHA256 | select(type == "string" and . != "")' <<<"$metadata")"
  aws s3api get-object --bucket "$bucket" --key "$key" --version-id "$version" "$target" >/dev/null
  chmod 600 "$target"
  actual="$(openssl dgst -sha256 -binary "$target" | base64 -w0)"
  [[ "$actual" == "$checksum" ]]
}

read_talos_routes() {
    local node="$1" address="$2" status reason diagnostic="$work/talos-route.stderr"
    preflight_phase=talos-route-inventory
    if talosctl --talosconfig "$work/talosconfig" --endpoints "$endpoint" --nodes "$address" \
        get routes -o json >"$work/routes.json" 2>"$diagnostic"; then
      preflight_phase=talos-route-decode
      jq -r '.spec.dst // empty' "$work/routes.json" >"$work/$node.routes"
    else
      status=$?
      # Only fixed categories and the reviewed node name enter the receipt.
      if grep -Eiq 'certificate has expired|certificate is not yet valid' "$diagnostic"; then
        reason=certificate-validity
      elif grep -Eiq 'x509:|tls:|certificate verify failed' "$diagnostic"; then
        reason=tls
      elif grep -Eiq 'PermissionDenied|Unauthenticated|permission denied' "$diagnostic"; then
        reason=authorization
      elif grep -Eiq 'NotFound|resource .*not (found|registered)' "$diagnostic"; then
        reason=resource-not-found
      elif grep -Eiq 'DeadlineExceeded|deadline exceeded|timed out' "$diagnostic"; then
        reason=timeout
      elif grep -Eiq 'Unavailable|connection refused|connection reset|unexpected EOF|dial tcp' "$diagnostic"; then
        reason=connection
      else
        reason=unclassified
      fi
      printf '%s %s\n' "$node" "$reason" >"$work/cilium-route-check.log"
      return "$status"
    fi
}

enable_cilium_gateway_route() {
    local node address peer snapshot status updated_peer service
    local api=homelab-ci-api.tail67beb.ts.net
    # Bind the Service to the authenticated ProxyGroup and MagicDNS independently
    # of the route advertisements. Never infer a VIP from a peer or its tag.
    api_service() {
      local group a aaaa
      group="$(kubectl --request-timeout=15s get proxygroup.tailscale.com homelab-ci-api -o json)" || return 1
      a="$(sudo tailscale dns query --json "$api" A)" || return 1
      aaaa="$(sudo tailscale dns query --json "$api" AAAA)" || return 1
      jq -cen --arg api "$api" --argjson group "$group" --argjson a "$a" --argjson aaaa "$aaaa" '
        def records($kind):
          select(.Name == $api and .QueryType == $kind and .ResponseCode == "RCodeSuccess") |
          (.Answers // []) |
          select(all(.[]; .Name == ($api + ".") and .Type == ("Type" + $kind) and .Class == "ClassINET")) |
          map(.Body);
        def v4: test("^100[.](6[4-9]|[7-9][0-9]|1[01][0-9]|12[0-7])[.][0-9]{1,3}[.][0-9]{1,3}$");
        def v6: test("^fd7a:115c:a1e0:[0-9a-f:]+$");
        ($a | records("A")) as $v4 |
        ($aaaa | records("AAAA")) as $v6 |
        select(($v4 | length) == 1 and ($v4[0] | v4) and ($v6 | length) == 1 and ($v6[0] | v6)) |
        $group | select(.metadata.name == "homelab-ci-api" and .metadata.deletionTimestamp == null and
                        .spec.type == "kube-apiserver" and .spec.replicas == 1 and
                        .spec.tags == ["tag:homelab-ci-api"] and .spec.kubeAPIServer.mode == "auth" and
                        .status.url == ("https://" + $api) and (.status.devices | length) == 1) |
        .status.devices[0] | select(.hostname == "homelab-ci-api-0") |
        (.tailnetIPs | sort) as $ips |
        select(($ips | length) == 2 and ($ips[0] | v4) and ($ips[1] | v6) and
               (($v4 + $v6) - $ips == ($v4 + $v6))) |
        {ips: $ips, routes: (($v4 | map(. + "/32")) + ($v6 | map(. + "/128")))}'
    }
    local subnet_routes select_peer
    subnet_routes="$(cat <<'JQ'
      def hosts:
        [.TailscaleIPs[]? | . + (if contains(":") then "/128" else "/32" end)];
      def subnets:
        (.AllowedIPs // []) - hosts - ["0.0.0.0/0", "::/0"];
      def route_owners:
        [.[] | select((subnets | length) > 0 or ((.PrimaryRoutes // []) | length) > 0)];
      def api_host:
        .DNSName == "homelab-ci-api-0.tail67beb.ts.net." and .Tags == ["tag:homelab-ci-api"] and
        .Online == true and .Expired != true and (.TailscaleIPs | sort) == $service.ips;
      def api_routes:
        ((.AllowedIPs // []) - hosts | sort) as $routes |
        $routes == $service.routes and
        ((.PrimaryRoutes // []) - $routes == []);
      def verified_api: api_host and api_routes;
JQ
)"
    select_peer="$subnet_routes
$(cat <<'JQ'
      select(.BackendState == "Running" and .Self.Tags == ["tag:homelab-ci-apply"]) |
      [.Peer[]] | route_owners |
      map(select(verified_api)) as $api | select(($api | length) <= 1) |
      map(select(verified_api | not)) | select(length == 1) | .[0] |
      select(.Online == true and .Expired != true and
             .DNSName == "homelab-exit-node.tail67beb.ts.net." and .Tags == ["tag:k8s"] and
             subnets == ["10.1.0.0/24"] and all(.PrimaryRoutes[]?; . == "10.1.0.0/24")) |
      .ID as $router | [.TailscaleIPs[] | select(test("^100[.]"))] | select(length == 1) |
      {address: .[0], router: $router, service: ($api | map({id: .ID, routes: (subnets | sort)}))}
JQ
)"
    preflight_phase=tailnet-api-service
    service="$(api_service)" || {
      printf '%s\n' api-device-or-dual-stack-dns-mismatch >"$work/cilium-route-check.log"
      return 1
    }
    preflight_phase=tailnet-subnet-peer
    snapshot="$(sudo tailscale status --json)"
    # Tailscale installs subnet routes from AllowedIPs. Check every candidate
    # even when the control plane provides no primary-route metadata.
    peer="$(jq -ec --argjson service "$service" "$select_peer" <<<"$snapshot")" || {
      status=$?
      jq -c --argjson service "$service" "$subnet_routes"'
        [(.Peer // {})[]] as $peers |
        [$peers[] | select(.DNSName == "homelab-exit-node.tail67beb.ts.net.")] as $expected |
        {
          runnerReady: (.BackendState == "Running"),
          runnerTagMatches: (.Self.Tags == ["tag:homelab-ci-apply"]),
          primaryOwnerCount: ([$peers[] | select((.PrimaryRoutes // []) | length > 0)] | length),
          routeOwnerCount: ($peers | route_owners | length),
          apiNameCount: ([$peers[] | select(.DNSName == "homelab-ci-api-0.tail67beb.ts.net.")] | length),
          apiDeviceCount: ([$peers[] | select((.TailscaleIPs | sort) == $service.ips)] | length),
          apiHostCount: ($peers | route_owners | map(select(api_host)) | length),
          apiRouteCount: ($peers | route_owners | map(select(api_routes)) | length),
          verifiedApiCount: ($peers | route_owners | map(select(verified_api)) | length),
          lanOwnerCount: ([$peers[] | select((subnets + (.PrimaryRoutes // [])) | index("10.1.0.0/24"))] | length),
          expectedRouterCount: ($expected | length),
          expectedRouterOnline: any($expected[]; .Online == true),
          expectedRouterTagMatches: any($expected[]; .Tags == ["tag:k8s"]),
          expectedRouterRouteMatches: any($expected[]; .PrimaryRoutes == ["10.1.0.0/24"]),
          expectedRouterAllowedRouteMatches: any($expected[]; subnets == ["10.1.0.0/24"]),
          expectedRouterIPv4Count: ([$expected[] | .TailscaleIPs[]? | select(test("^100[.]"))] | length)
        }' <<<"$snapshot" >"$work/cilium-route-check.log"
      return "$status"
    }
    preflight_phase=tailnet-subnet-reachability
    sudo tailscale ping --tsmp --c=1 --timeout=10s "$(jq -er .address <<<"$peer")" >/dev/null
    sudo tailscale set --accept-routes=true
    if ! updated_peer="$(sudo tailscale status --json | jq -ec --argjson service "$service" "$select_peer")" ||
      [[ "$updated_peer" != "$peer" ]]; then
      sudo tailscale set --accept-routes=false
      return 1
    fi
    verified_api_host_count="$(jq -er '.service | length' <<<"$peer")"
    # Confirm the route to every inventoried Talos node, including the API endpoint.
    for node in acer zimaboard-0 zimaboard-1 zimaboard-2; do
      address="$(jq -er --arg node "$node" '.expectedStart.nodes[$node].address' "$config")"
      if ! ip -j route get "$address" | jq -e --arg dst "$address" '
        length == 1 and .[0].dst == $dst and .[0].dev == "tailscale0"' >/dev/null; then
        sudo tailscale set --accept-routes=false
        return 1
      fi
    done
}

scope_cilium_api_dns() {
    sudo resolvectl default-route tailscale0 false
    sudo resolvectl domain tailscale0 '~tail67beb.ts.net'
    sudo resolvectl dns tailscale0 100.100.100.100
    # Require a fresh lookup through the link, then verify the host resolver used by kubectl.
    resolvectl query --interface=tailscale0 --cache=no --type=A \
      homelab-ci-api.tail67beb.ts.net >/dev/null
    getent ahostsv4 homelab-ci-api.tail67beb.ts.net >/dev/null
}

read_cilium_api() {
    local status reason diagnostic="$work/kubernetes-read.stderr"
    if kubectl --request-timeout=15s "$@" 2>"$diagnostic"; then
      return 0
    else
      status=$?
    fi
    if grep -Eiq 'no such host|temporary failure in name resolution|lookup .*server misbehaving' "$diagnostic"; then
      reason=dns
    elif grep -Eiq 'unauthorized|forbidden|provide credentials' "$diagnostic"; then
      reason=authorization
    elif grep -Eiq 'x509:|tls:' "$diagnostic"; then
      reason=tls
    elif grep -Eiq 'timed out|deadline exceeded|timeout' "$diagnostic"; then
      reason=timeout
    elif grep -Eiq 'connection refused|connection reset|no route to host|dial tcp' "$diagnostic"; then
      reason=connection
    else
      reason=unclassified
    fi
    printf '%s\n' "$reason" >"$work/cilium-route-check.log"
    return "$status"
}

connect_cilium_preflight() {
    [[ -n "${CILIUM_TALOSCONFIG_B64:-}" ]] || exit 1
    preflight_phase=tailnet-initial-dns
    scope_cilium_api_dns
    preflight_phase=kubeconfig-install
    bash scripts/ci/install-kubeconfig.sh --tailscale
    preflight_phase=kubernetes-identity
    python3 -I scripts/ci/tailscale-access-check.py apply
    enable_cilium_gateway_route
    # Tailscale reconfigures DNS when the kernel routes change.
    preflight_phase=tailnet-routed-dns
    scope_cilium_api_dns
    preflight_phase=talosconfig-decode
    printf %s "$CILIUM_TALOSCONFIG_B64" | base64 --decode >"$work/talosconfig"
    chmod 600 "$work/talosconfig"
    preflight_phase=talos-reader-identity
    talosctl --talosconfig "$work/talosconfig" config info -o json |
      jq -e '.roles == ["os:reader"]' >/dev/null
    yq -er '.contexts[.context].crt' "$work/talosconfig" |
      base64 --decode >"$work/reader.crt"
    openssl x509 -in "$work/reader.crt" -noout -dates | python3 -I -c '
import ssl, sys, time
dates = dict(line.strip().split("=", 1) for line in sys.stdin)
start = ssl.cert_time_to_seconds(dates["notBefore"])
end = ssl.cert_time_to_seconds(dates["notAfter"])
sys.exit(0 if start <= time.time() < end and end - start <= 3600 else 1)
'
}

connect_talos() {
    # Octelium clientless credentials cannot reach TCP Services. This separate
    # CLIENT credential is limited by homelab-platform-talos-ci-access.
    [[ -n "${OCTELIUM_AUTH_TOKEN:-}" && -n "${OCE_OCTELIUM_CLIENT_AUTH_TOKEN:-}" &&
       -n "${OCE_TALOSCONFIG_B64:-}" ]] || exit 1
    preflight_phase=kubeconfig-install
    bash scripts/ci/install-kubeconfig.sh
    preflight_phase=talosconfig-decode
    printf %s "$OCE_TALOSCONFIG_B64" | base64 --decode >"$work/talosconfig"
    chmod 600 "$work/talosconfig"
    preflight_phase=octelium-client-install
    bash scripts/ci/install-octelium-client.sh >/dev/null
    preflight_phase=talos-tunnel
    install -m 0700 -d "$work/octelium"
    OCTELIUM_AUTH_TOKEN="$OCE_OCTELIUM_CLIENT_AUTH_TOKEN" \
      "${HOME}/.local/bin/octelium" --homedir "$work/octelium" connect \
      --domain stinkyboi.com --implementation gvisor --ip-mode v4 --no-dns \
      --publish talos-api-ci.homelab:127.0.0.1:15000 >"$private_log" 2>&1 &
    tunnel_pid=$!
    # Preserve the reviewed certificate hostname while connecting to the
    # runner-local Octelium TCP listener; Talos mTLS remains mandatory.
    printf '127.0.0.1 talos-api.homelab.local.stinkyboi.com\n' | sudo tee -a /etc/hosts >/dev/null
    python3 - <<'PY'
import socket
import time
for attempt in range(60):
    try:
        with socket.create_connection(("127.0.0.1", 15000), timeout=2):
            break
    except OSError:
        time.sleep(2)
else:
    raise SystemExit("Talos TCP tunnel did not become ready")
PY
}

case "$stage" in
  inspect)
    connect_talos
    python3 -I scripts/platform-maintenance.py inspect --config "$config" \
      --talosconfig "$work/talosconfig" --output "$work/inspect.json"
    retain_result "$work/inspect.json" inspect
    ;;
  cilium-route-preflight)
    preflight_attempt="${GITHUB_RUN_ATTEMPT:-1}"
    [[ "$preflight_attempt" =~ ^[1-9][0-9]*$ ]] || exit 2
    preflight_phase=transport-inputs
    : >"$work/cilium-route-check.log"
    trap 'finish_cilium_preflight "$?"' EXIT
    connect_cilium_preflight
    preflight_phase=cilium-daemonset-check
    current_cilium="$(read_cilium_api -n kube-system get daemonset cilium --ignore-not-found -o name)"
    inspection="$(jq -er --arg sha "$GITHUB_SHA" '
      select(.head_commit.id == $sha and .ref == "refs/heads/main") |
      .head_commit.message as $message | ($message | split("\n")[0]) as $subject |
      ($message | ascii_downcase | contains("[acer-pilot]")) as $pilot |
      ($message | ascii_downcase | contains("[staged-coexistence]")) as $staged |
      ($message | ascii_downcase | contains("[steady-cni]")) as $steady |
      ($message | ascii_downcase | contains("[service-replacement]")) as $replacement |
      ($message | ascii_downcase | contains("[policy-audit]")) as $audit |
      ($message | ascii_downcase | contains("[node-identities]")) as $nodes |
      ([$pilot, $staged, $steady, $replacement, $audit, $nodes] | map(select(.)) | length) as $markers |
      if $markers > 1 then "invalid"
      elif $pilot or $staged or $steady or $replacement or $audit or $nodes then
        if ($subject | contains("[cilium-preflight]") and contains("[acer-pilot]")) then "pilot"
        elif ($subject | contains("[cilium-preflight]") and contains("[staged-coexistence]")) then "staged"
        elif ($subject | contains("[cilium-preflight]") and contains("[steady-cni]")) then "steady"
        elif ($subject | contains("[cilium-preflight]") and contains("[service-replacement]")) then "replacement"
        elif ($subject | contains("[cilium-preflight]") and contains("[policy-audit]")) then "audit"
        elif ($subject | contains("[cilium-preflight]") and contains("[node-identities]")) then "nodes"
        else "invalid" end
      else "initial" end
    ' "$GITHUB_EVENT_PATH")"
    case "$inspection" in
      pilot) mode=--inspect-acer-pilot; marker=verified-scoped-acer-pilot ;;
      staged) mode=--inspect-staged-coexistence; marker=verified-staged-coexistence-routes ;;
      steady) mode=--inspect-staged-steady; marker=verified-staged-steady-cni ;;
      replacement) mode=--inspect-staged-replacement; marker=verified-staged-service-replacement ;;
      audit) mode=--inspect-staged-audit; marker=verified-staged-policy-audit ;;
      nodes) mode=--inspect-staged-nodes; marker=verified-staged-node-identities ;;
      initial) ;;
      *) exit 1 ;;
    esac
    if [[ "$inspection" != initial ]]; then
      [[ "$current_cilium" == daemonset.apps/cilium ]] || exit 1
      preflight_phase="$inspection-route-check"
      pool="$(yq -o=json '.ipam.operator.clusterPoolIPv4PodCIDRList' \
        clusters/homelab/platform/cilium/values-migration.yaml | jq -er 'select(length == 1) | .[0]')"
      if ! python3 -I scripts/cilium-route-preflight.py --pool "$pool" "$mode" \
          --protected-reader "$work/talosconfig" >"$work/pilot-result" 2>"$work/pilot-error"; then
        printf '%s\n' "$inspection-verification-failed" >"$work/cilium-route-check.log"
        exit 1
      fi
      printf '%s\n' "$marker" >"$work/cilium-route-check.log"
      exit 0
    fi
    if [[ -n "$current_cilium" ]]; then
      printf '%s\n' daemonset-present >"$work/cilium-route-check.log"
      exit 1
    fi
    preflight_phase=kubernetes-node-inventory
    read_cilium_api get nodes -o json >"$work/nodes.json"
    preflight_phase=kubernetes-service-cidr-inventory
    read_cilium_api get servicecidrs -o json >"$work/services.json"
    preflight_phase=reviewed-route-inputs
    endpoint="$(jq -er .expectedStart.nodes.acer.address "$config")"
    pool="$(yq -o=json '.ipam.operator.clusterPoolIPv4PodCIDRList' \
      clusters/homelab/platform/cilium/values-migration.yaml | jq -er 'select(length == 1) | .[0]')"
    route_args=()
    for node in acer zimaboard-0 zimaboard-1 zimaboard-2; do
      preflight_phase=reviewed-node-identity
      address="$(jq -er --arg node "$node" '.expectedStart.nodes[$node].address' "$config")"
      jq -e --arg node "$node" --arg address "$address" \
        'any(.items[]; .metadata.name == $node and any(.status.addresses[]; .address == $address))' \
        "$work/nodes.json" >/dev/null
      read_talos_routes "$node" "$address"
      route_args+=(--node-routes "$node=$work/$node.routes")
    done
    preflight_phase=route-check
    # The checker reports CIDR conflicts. Keep its output within the private
    # receipt and exclude transport output and credentials.
    python3 -I scripts/cilium-route-preflight.py --pool "$pool" --nodes "$work/nodes.json" \
      --service-cidrs "$work/services.json" "${route_args[@]}" >"$work/cilium-route-check.log" 2>&1
    ;;
  cilium-evacuate-worker)
    bash scripts/ci/install-kubeconfig.sh
    python3 -I scripts/cilium-evacuate-worker.py --expected-sha "$GITHUB_SHA"
    ;;
  canary-admit|canary-release)
    [[ -n "${OCTELIUM_AUTH_TOKEN:-}" ]] || exit 1
    bash scripts/ci/install-kubeconfig.sh
    install -m 0700 -d "$work/receipts"
    if [[ "$stage" == canary-release ]]; then
      [[ "${CLEANUP_RUN_ID:-}" =~ ^[1-9][0-9]*$ ]] || exit 2
      load_receipt "openclaw-enterprise/platform/${GITHUB_SHA}/${CLEANUP_RUN_ID}/cleanup.json" \
        "$work/receipts/cleanup.json"
      capture_run_id="$(jq -er '.captureRunId | select(type == "string" and test("^[1-9][0-9]*$"))' \
        "$work/receipts/cleanup.json")"
      load_receipt "openclaw-enterprise/platform/receipts/${GITHUB_SHA}/firewall-ownership/${capture_run_id}.json" \
        "$work/receipts/firewall-ownership.json"
      evidence_source_sha="$(jq -er '.evidenceSourceSha | select(type == "string" and test("^[0-9a-f]{40}$"))' \
        "$work/receipts/firewall-ownership.json")"
      load_receipt "openclaw-enterprise/platform/receipts/${evidence_source_sha}/placement.json" \
        "$work/receipts/placement.json"
    else
      load_receipt "openclaw-enterprise/platform/receipts/${GITHUB_SHA}/placement.json" \
        "$work/receipts/placement.json"
    fi
    jq -n --arg stage "$stage" --arg sourceSha "$GITHUB_SHA" --arg runId "$GITHUB_RUN_ID" \
      '{format: 1, stage: $stage, status: "attempted", verified: false,
        sourceSha: $sourceSha, runId: $runId}' >"$work/canary-attempt.json"
    chmod 600 "$work/canary-attempt.json"
    retain_result "$work/canary-attempt.json" "${stage}-attempt"
    if ! python3 -I scripts/network-policy-canary-node.py "${stage#canary-}" \
      --config "$config" --expected-sha "$GITHUB_SHA" \
      --receipt-dir "$work/receipts" --output "$work/canary.json"; then
      if [[ -f "$work/canary.json" && ! -L "$work/canary.json" ]]; then
        retain_result "$work/canary.json" "${stage}-interrupted"
      fi
      exit 1
    fi
    retain_result "$work/canary.json" "$stage"
    ;;
  qualify)
    [[ -n "${OCTELIUM_AUTH_TOKEN:-}" ]] || exit 1
    bash scripts/ci/install-kubeconfig.sh
    python3 scripts/network-policy-qualification.py --config "$config" --output "$work/qualification.json"
    retain_result "$work/qualification.json" qualification
    ;;
  ownership-capture|ownership-approve)
    [[ -n "${OCTELIUM_AUTH_TOKEN:-}" ]] || exit 1
    bash scripts/ci/install-kubeconfig.sh
    if [[ "$stage" == ownership-capture ]]; then
      python3 -I scripts/network-policy-ownership.py capture --config "$config" \
        --expected-sha "$GITHUB_SHA" --bucket "$bucket" \
        --evidence-source-sha "${EVIDENCE_SOURCE_SHA:-}" \
        --qualification-run-id "${QUALIFICATION_RUN_ID:-}"
    else
      python3 -I scripts/network-policy-ownership.py approve --config "$config" \
        --expected-sha "$GITHUB_SHA" --bucket "$bucket" \
        --capture-run-id "${CAPTURE_RUN_ID:-}" \
        --reviewed-snapshot-sha256 "${REVIEWED_SNAPSHOT_SHA256:-}"
    fi
    ;;
  owned-cleanup)
    [[ -n "${OCTELIUM_AUTH_TOKEN:-}" ]] || exit 1
    bash scripts/ci/install-kubeconfig.sh
    install -m 0700 -d "$work/receipts"
    [[ "${CAPTURE_RUN_ID:-}" =~ ^[1-9][0-9]*$ ]] || exit 1
    load_receipt "openclaw-enterprise/platform/receipts/${GITHUB_SHA}/firewall-ownership/${CAPTURE_RUN_ID}.json" \
      "$work/receipts/firewall-ownership.json"
    evidence_source_sha="$(jq -er '.evidenceSourceSha | select(type == "string" and test("^[0-9a-f]{40}$"))' \
      "$work/receipts/firewall-ownership.json")"
    load_receipt "openclaw-enterprise/platform/receipts/${evidence_source_sha}/placement.json" \
      "$work/receipts/placement.json"
    # A versioned private attempt must exist before any firewall operation.
    # If the final upload fails, this marker still requires direct review.
    jq -n --arg sourceSha "$GITHUB_SHA" --arg runId "$GITHUB_RUN_ID" \
      --arg captureRunId "$CAPTURE_RUN_ID" \
      '{format: 1, stage: "owned-firewall-cleanup", status: "attempted", verified: false,
        sourceSha: $sourceSha, runId: $runId, captureRunId: $captureRunId}' >"$work/cleanup-attempt.json"
    chmod 600 "$work/cleanup-attempt.json"
    retain_result "$work/cleanup-attempt.json" cleanup-attempt
    if ! python3 scripts/network-policy-cleanup.py --config "$config" \
      --expected-sha "$GITHUB_SHA" --capture-run-id "$CAPTURE_RUN_ID" \
      --receipt-dir "$work/receipts" \
      --output "$work/cleanup.json"; then
      if [[ -f "$work/cleanup.json" && ! -L "$work/cleanup.json" ]]; then
        retain_result "$work/cleanup.json" cleanup-interrupted
      fi
      exit 1
    fi
    retain_result "$work/cleanup.json" cleanup
    ;;
  talos-*|kubernetes-*)
    [[ -n "${OCE_CONTROLPLANE_CONFIG_B64:-}" && -n "${OCE_WORKER_CONFIG_B64:-}" ]] || exit 1
    connect_talos
    printf %s "$OCE_CONTROLPLANE_CONFIG_B64" | base64 --decode >"$work/controlplane.yaml"
    printf %s "$OCE_WORKER_CONFIG_B64" | base64 --decode >"$work/worker.yaml"
    chmod 600 "$work/controlplane.yaml" "$work/worker.yaml"
    install -m 0700 -d "$work/receipts"
    if ! python3 -I scripts/platform-maintenance.py execute --config "$config" \
      --stage "$stage" --expected-sha "$GITHUB_SHA" \
      --talosconfig "$work/talosconfig" \
      --control-plane-config "$work/controlplane.yaml" \
      --worker-config "$work/worker.yaml" \
      --receipt-dir "$work/receipts" --output "$work/upgrade-error.json"; then
      if [[ -f "$work/upgrade-error.json" && ! -L "$work/upgrade-error.json" ]]; then
        retain_result "$work/upgrade-error.json" upgrade-error
      fi
      exit 1
    fi
    retain_result "$work/receipts/$stage.json" "$stage"
    ;;
esac

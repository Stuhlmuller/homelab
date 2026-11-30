#!/bin/sh
set -eu
umask 077

# Only an SDK configuration-file pointer is exported. The file contains a
# credential_process, never an AWS access key; each refresh reads the current
# cert-manager certificate from the mounted Secret directory.
export AWS_SHARED_CREDENTIALS_FILE=/runtime/credentials
export PATH=/tools:/usr/local/bin:/usr/bin:/bin

restic() {
  /tools/restic --repository-file /runtime/repository \
    --password-file /repository-secret/password --cache-dir /tmp/cache "$@"
}

ensure_repository() {
  if restic cat config >/dev/null; then
    return 0
  else
    status=$?
  fi
  # Restic 0.19.1 reserves 10 for a missing repository. Authentication,
  # transport and wrong-password failures must never initialize a replacement.
  if [ "$status" -ne 10 ]; then
    echo "Repository verification failed; refusing initialization (exit $status)." >&2
    return "$status"
  fi
  restic init --repository-version 2
  restic cat config >/dev/null
}

verify_restore() {
  mkdir -p /tmp/probe /tmp/restored
  printf '%s\n' 'homelab media backup restore probe v1' > /tmp/probe/receipt.txt
  restic backup --quiet --host qnap-media --tag restore-probe /tmp/probe
  restic restore latest --host qnap-media --tag restore-probe --target /tmp/restored --verify
  cmp /tmp/probe/receipt.txt /tmp/restored/tmp/probe/receipt.txt
  echo 'Encrypted S3 backup and verified restore succeeded.'
}

verify_source() {
  source_path="$1"
  # Reject a missing mount and an empty source instead of reporting a successful
  # backup of an accidental local directory. Kubernetes also mounts the PVC and
  # its movies/tv subdirectory read-only.
  awk -v path="$source_path" '
    $5 == path && $6 ~ /(^|,)ro(,|$)/ { found=1 }
    END { exit !found }
  ' /proc/self/mountinfo || {
    echo "Required read-only media mount is absent: $source_path" >&2
    return 1
  }
  first_file=$(find "$source_path" -type f -print -quit)
  [ -n "$first_file" ] || {
    echo "Media source contains no files: $source_path" >&2
    return 1
  }
  head -c 1 "$first_file" >/dev/null || {
    echo "Media source sample cannot be read: $source_path" >&2
    return 1
  }
}

run_backup() {
  verify_source /media/movies
  verify_source /media/tv
  restic cat config >/dev/null
  # Exit 3 (unreadable files) remains a failed Kubernetes Job. No snapshot
  # expiry, forget, prune or source deletion is part of this workload.
  restic backup --quiet --host qnap-media --tag media --compression auto \
    --pack-size 64 /media/movies /media/tv
  echo 'Media snapshot completed successfully.'
}

main() {
  case "${1:-}" in
    initialize) ensure_repository; verify_restore ;;
    backup)
      run_backup
      if [ "$(date -u +%d)" = 01 ]; then
        restic check --read-data-subset=1%
        verify_restore
      fi
      ;;
    verify) restic check --read-data-subset=1%; verify_restore ;;
    probe) verify_source /media/movies; verify_source /media/tv; verify_restore ;;
    *) echo 'Usage: backup.sh initialize|backup|verify|probe' >&2; return 2 ;;
  esac
}

main "$@"

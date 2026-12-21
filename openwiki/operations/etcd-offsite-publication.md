---
type: operation
title: "Manual Etcd Offsite Publication"
description: "Verified etcd snapshot publication to S3, exact-version retrieval, resumable receipts, and offsite freshness boundaries."
tags: ["operations", "backup", "storage"]
---

# Manual Etcd Offsite Publication

An existing file-backed AWS/SSO profile must match the declared account.
The helper publishes a verified private working snapshot first and manifest
last, with conditional creation and full-file checksums. A retained private
receipt records exact version IDs before an independent version-specific
download repeats the existing offline verifier. Resume preserves partial
objects and local copies and never overwrites different bytes. Receipt-only
retrieval remains possible after local snapshot loss.

Synthetic tests cover failure and recovery paths;
one real publication and exact-version retrieval completed on 2026-09-07 at
`17:55:16 UTC`, using the first scheduled snapshot. Independent checks confirmed
both remote versions/checksums and matching original, working and downloaded
bytes, including the embedded etcd checksum. The source was preserved; exact
version IDs and receipts remain private. Unattended offsite freshness remains
unverified. The downloaded snapshot has not been restored; the earlier offline
restore used a different manual post-upgrade snapshot.
Database restoration uses [Offline Etcd Restore Validation](etcd-offline-restore-validation.md);
neither helper proves control-plane startup or PVC recovery.

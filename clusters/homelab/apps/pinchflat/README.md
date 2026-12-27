# Pinchflat

`POST /sources` waits for `yt-dlp` to fetch YouTube metadata before returning.
During the December 27, 2026 incident, the lookup took 21 seconds from the app
pod and Envoy returned `504 response_timeout` at its 15-second default. The
[HTTPRoute](httproute.yaml) gives this request 60 seconds.

If the error recurs, check the Pinchflat Envoy access log for `POST /sources`
and `response_timeout`, then compare its duration with the app's metadata
lookup. The homepage checks a different request path.

If Envoy reports `connection termination` with HTTP 503, check the app
container's restart count and last termination reason. During the same
incident, the source submission completed in 17 seconds, then background
indexing and downloads hit the container's 1 GiB memory limit. Two Deno
processes shared the container with Pinchflat and `yt-dlp`. The app now has a
1536 MiB limit and keeps its 256 MiB scheduling request so it fits on the node
with the local database. Check that indexing progresses without new OOM kills.

See [storage and recovery](../../../../openwiki/workloads/inventory.md#pinchflat-storage-and-recovery)
for backups and restore.

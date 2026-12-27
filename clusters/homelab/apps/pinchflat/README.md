# Pinchflat

`POST /sources` waits for `yt-dlp` to fetch YouTube metadata before returning.
During the December 27, 2026 incident, the lookup took 21 seconds from the app
pod and Envoy returned `504 response_timeout` at its 15-second default. The
[HTTPRoute](httproute.yaml) gives this request 60 seconds.

If the error recurs, check the Pinchflat Envoy access log for `POST /sources`
and `response_timeout`, then compare its duration with the app's metadata
lookup. The homepage checks a different request path.

See [storage and recovery](../../../../openwiki/workloads/inventory.md#pinchflat-storage-and-recovery)
for backups and restore.

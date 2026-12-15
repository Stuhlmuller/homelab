FROM cgr.dev/chainguard/go:latest@sha256:5369471bc1326809bb83b8ca6cbf18134d459fd01ffac286984c767cf7043e35 AS build
USER 0
WORKDIR /src/upstream/src
COPY upstream/ /src/upstream/
COPY homelab-build/original-manager.go /src/original-manager.go
COPY homelab-build/csrf-compat_test.go ./homelabcompat/csrf_test.go
COPY homelab-build/token-trust_test.go ./homelabcompat/token-trust_test.go
RUN test "$(go env GOVERSION)" = go1.27.5 && go mod download && go mod verify
RUN go run github.com/go-swagger/go-swagger/cmd/swagger@v0.33.1 generate server \
    --template-dir=../tools/swagger/templates --exclude-main \
    --additional-initialism=CVE --additional-initialism=GC --additional-initialism=OIDC \
    -f ../api/v2.0/swagger.yaml -A harbor --target server/v2.0
RUN --network=none cp pkg/artifact/manager.go /src/patched-manager.go \
    && cp /src/original-manager.go pkg/artifact/manager.go \
    && if go test ./pkg/artifact -run 'TestManager/TestCreateIdenticalRepeatedChild' -count=1 >/tmp/baseline.log 2>&1; then exit 1; fi \
    && grep -F 'duplicate key violates unique_reference' /tmp/baseline.log \
    && cp /src/patched-manager.go pkg/artifact/manager.go \
    && go test ./pkg/artifact -run TestManager -count=1 \
    && go test ./server/middleware/repoproxy -run TestProxyManifestGetDigest -count=1 \
    && go test ./server/middleware/csrf ./homelabcompat ./controller/health ./pkg/distribution/... ./pkg/registry/... ./pkg/reg/adapter/azurecr/... -count=1 \
    && go list -deps ./core >/tmp/core-packages \
    && if grep -E '^(github.com/docker/distribution($|/)|golang.org/x/crypto/openpgp($|/)|github.com/(docker|distribution)/distribution(/v3)?/registry/(proxy|handlers|storage)($|/))' /tmp/core-packages; then exit 1; fi \
    && CGO_ENABLED=0 go build -buildvcs=false -trimpath \
       -ldflags '-X github.com/goharbor/harbor/src/pkg/version.ReleaseVersion=v2.15.4 -X github.com/goharbor/harbor/src/pkg/version.GitCommit=0a6bf30d54e779962ad5b862fc67e3e9f6b010d8' \
       -o /out/harbor_core ./core

FROM docker.io/goharbor/harbor-core:v2.15.4@sha256:7d2ba5304a729887cdec7cb222a82b500278423de230ae5150c386a6c332b112 AS photon-base

# Photon rolling metadata can drop an exact version while its RPM is still available.
# Indexed RPMs can briefly return HTTP 404. Retry only these idempotent file downloads.
FROM photon-base AS photon-rpms
USER 0
RUN mkdir /rpms \
    && cd /rpms \
    && printf '%s\n' \
        '1bd2329b805b7937c6f0a04ebc34fd56aa1a5ef81924e51176a19cecb98d6578  openssl-3.5.10-1.ph5.x86_64.rpm' \
        '8def8d2520e6d7c3f97fbd4bf5d1d515f41f266962ac8ef64e1ed3991549f890  openssl-libs-3.5.10-1.ph5.x86_64.rpm' \
        '30ad8e061500b8987051fa60c33066aff50a0a83f3c2e89b35457a6824f8e81e  pcre2-libs-10.40-12.ph5.x86_64.rpm' \
        'ad5bc4aa195ddccd018311d23928b3f4504faea864844bf72e81290418bbc5cb  curl-8.23.0-1.ph5.x86_64.rpm' \
        'ff4200c7d21047b4d637c855e46a7c434634ad3eaa7caaff7a2791f110c6e0bc  curl-libs-8.23.0-1.ph5.x86_64.rpm' \
        'a0d7575ce9ec20c12e8d607e2fd5b4150a42ff4a207f51b1f0f7cc714869a9fd  expat-libs-2.10.0-1.ph5.x86_64.rpm' \
        'd2718ed741b5d6b3ee9908572a891b5d36cc70c4d53492cef2940da57cf2d26f  zlib-1.3.2-2.ph5.x86_64.rpm' \
        '0a54158ba7962c03bfe10932b9c76bea7ecdd9f3e0f50f66ba4e8ec207884414  krb5-1.20.2-17.ph5.x86_64.rpm' \
        '57b169de9e95e97ea81d228e875cdd43087226976d04528019abe60ee0c39bc6  sqlite-libs-3.54.1-2.ph5.x86_64.rpm' \
        '7f6ffb7553f55adad2f76fb9a49afd39f9bb356d5edeff161355bce942d74a79  glibc-2.43-8.ph5.x86_64.rpm' \
        '9ef0468871f487bfb2bbdd53283266ae37962ab4f76f0493be19470185676e8d  glibc-libs-2.43-8.ph5.x86_64.rpm' \
        > /tmp/photon-rpms.sha256 \
    && rpm_url=https://packages.broadcom.com/photon/5.0/photon_updates_5.0_x86_64/x86_64 \
    && while read -r _ rpm; do \
        curl --disable --fail --silent --show-error --location --proto '=https' --proto-redir '=https' \
            --retry 8 --retry-all-errors --retry-max-time 270 --max-time 60 --output "$rpm" "$rpm_url/$rpm" || exit 1; \
    done < /tmp/photon-rpms.sha256 \
    && sha256sum -c /tmp/photon-rpms.sha256

FROM photon-base
USER 0
RUN --network=none --mount=type=bind,from=photon-rpms,source=/rpms,target=/mnt/photon-rpms,ro \
    rpm_scratch="$(mktemp -d)" \
    && tdnf --setopt=repodir="$rpm_scratch" --setopt=cachedir="$rpm_scratch/cache" \
        --setopt=@cmdline.gpgcheck=1 \
        --setopt=@cmdline.gpgkey=file:///etc/pki/rpm-gpg/VMWARE-RPM-GPG-KEY-4096 \
        install -y /mnt/photon-rpms/*.rpm \
    && rm -rf "$rpm_scratch"
USER 10000
LABEL org.opencontainers.image.source="https://github.com/Stuhlmuller/homelab" \
      org.opencontainers.image.licenses="Apache-2.0" \
      org.opencontainers.image.description="Harbor core with byte-preserving identical child relation handling"
COPY --from=build --chown=10000:10000 --chmod=0755 /out/harbor_core /harbor/harbor_core
# Match upstream's loopback-only HTTP/self-signed HTTPS health probe.
HEALTHCHECK CMD curl --fail -s http://localhost:8080/api/v2.0/ping || curl -k --fail -s https://localhost:8443/api/v2.0/ping || exit 1

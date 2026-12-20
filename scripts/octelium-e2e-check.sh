#!/usr/bin/env bash
set -euo pipefail

DOMAIN="stinkyboi.com"
CLIENT_NAMESPACE="octelium-client"
CONTROL_NAMESPACE="octelium"
CATALOG="openwiki/examples/octelium/homelab-services.yaml"
IDP_NAME="entra"
TEST_PATH="/"
OCTELIUMCTL_TIMEOUT_SECONDS=20
HOMELAB_KUBECONFIG=""
HOMELAB_CONTEXT=""
OCTELIUM_KUBECONFIG=""
OCTELIUM_CONTEXT=""

usage() {
  cat <<'USAGE'
Usage: scripts/octelium-e2e-check.sh [options]

Validate that Octelium is the homelab backbone for app access, CI Kubernetes
reachability, private Kubernetes catalog state, client sessions, and reviewed
public callbacks.
The check requires a running Octelium Cluster, an applied homelab service
catalog, an active octelium-client connector, and public WEB access for the
existing app FQDNs. AFFiNE delegates login to the application; the other app
Services, including NOFX, require Octelium authentication.
AFFiNE runtime probes are skipped only when its repository Deployment explicitly
sets replicas to zero; its DNS and Octelium catalog checks remain active.

Options:
  --domain DOMAIN             Octelium Cluster domain. Default: stinkyboi.com
  --catalog PATH              Octelium catalog file. Default: openwiki/examples/octelium/homelab-services.yaml
  --idp-name NAME             Required Octelium IdentityProvider name. Default: entra
  --path PATH                 HTTPS path to probe on each app hostname. Default: /
  --homelab-kubeconfig PATH   Kubeconfig for the homelab cluster. Default: kubectl default
  --homelab-context NAME      Kube context for homelab connector checks. Default: kubectl current context
  --octelium-kubeconfig PATH  Kubeconfig for the Octelium control-plane cluster. Default: kubectl default
  --octelium-context NAME     Kube context for Octelium control-plane checks. Default: kubectl current context
  -h, --help                  Show this help.
USAGE
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --domain)
      DOMAIN="$2"
      shift 2
      ;;
    --catalog)
      CATALOG="$2"
      shift 2
      ;;
    --idp-name)
      IDP_NAME="$2"
      shift 2
      ;;
    --path)
      TEST_PATH="$2"
      shift 2
      ;;
    --homelab-kubeconfig)
      HOMELAB_KUBECONFIG="$2"
      shift 2
      ;;
    --homelab-context)
      HOMELAB_CONTEXT="$2"
      shift 2
      ;;
    --octelium-kubeconfig)
      OCTELIUM_KUBECONFIG="$2"
      shift 2
      ;;
    --octelium-context)
      OCTELIUM_CONTEXT="$2"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown argument: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

API_HOST="octelium-api.${DOMAIN}"
PORTAL_HOST="portal.${DOMAIN}"
AFFINE_HOST="affine.stinkyboi.com"
BAZARR_HOST="bazarr.stinkyboi.com"
NOFX_HOST="nofx.stinkyboi.com"
CONTROL_HOSTS=("${DOMAIN}" "${PORTAL_HOST}" "${API_HOST}")
if [ "${DOMAIN}" = "stinkyboi.com" ]; then
  CONTROL_HOSTS+=("octelium.stinkyboi.com")
fi

APP_HOSTS="
affine.stinkyboi.com
argocd.stinkyboi.com
bazarr.stinkyboi.com
compass.stinkyboi.com
cordium.stinkyboi.com
tls-audit.cordium.stinkyboi.com
console.stinkyboi.com
deluge.stinkyboi.com
dispatcharr.stinkyboi.com
grafana.stinkyboi.com
litellm.stinkyboi.com
langfuse.stinkyboi.com
multica.stinkyboi.com
n8n.stinkyboi.com
nofx.stinkyboi.com
openclaw.stinkyboi.com
policy-bot.stinkyboi.com
prowlarr.stinkyboi.com
radarr.stinkyboi.com
sonarr.stinkyboi.com
"

CALLBACK_PROBES="
n8n-webhook.stinkyboi.com /webhook/__octelium_e2e_missing__ expect-n8n-404 GET
policy-bot-hook.stinkyboi.com /api/github/hook expect-policy-bot-400 POST
"

REQUIRED_SERVICES="
kubernetes-api-ci
kubernetes-api.homelab
talos-api.homelab
affine
argocd
bazarr
compass
cordium
deluge
dispatcharr
grafana
homelab-demo.homelab
litellm
langfuse
multica
n8n
nofx
openclaw
policy-bot
prowlarr
radarr
sonarr
"

FAILURES=0
GRPC_READY=1
SERVICES_JSON=""
EXPECTED_KUBERNETES_POLICY=""
EXPECTED_TALOS_POLICY=""

note() {
  printf '==> %s\n' "$*"
}

pass() {
  printf 'PASS: %s\n' "$*"
}

fail() {
  FAILURES=$((FAILURES + 1))
  printf 'FAIL: %s\n' "$*" >&2
}

check_catalog() {
  local policies_json policy_name policy_json expected_variable
  EXPECTED_KUBERNETES_POLICY=""
  EXPECTED_TALOS_POLICY=""

  if [ ! -f "${CATALOG}" ]; then
    fail "catalog file is missing: ${CATALOG}"
    return
  fi

  if ! policies_json="$(
    yq ea -o=json -I=0 '[select(.kind == "Policy")]' "${CATALOG}" 2>/dev/null
  )"; then
    fail "catalog could not be parsed: ${CATALOG}"
    return
  fi

  for policy_name in kubernetes talos; do
    if ! policy_json="$(
      jq -ce --arg name "homelab-private-${policy_name}-access" '
        if type == "array" then
          map(select(.metadata.name == $name)) |
          if length == 1 then .[0] else error("expected exactly one policy") end
        else error("expected policy array") end
      ' <<<"${policies_json}" 2>/dev/null
    )"; then
      fail "catalog must contain exactly one Policy homelab-private-${policy_name}-access: ${CATALOG}"
      continue
    fi
    case "${policy_name}" in
      kubernetes) expected_variable=EXPECTED_KUBERNETES_POLICY ;;
      talos) expected_variable=EXPECTED_TALOS_POLICY ;;
    esac
    printf -v "${expected_variable}" '%s' "${policy_json}"
  done
}

require_command() {
  if command -v "$1" >/dev/null 2>&1; then
    pass "found $1"
  else
    fail "missing required command: $1"
  fi
}

kubectl_homelab() {
  if [ -n "${HOMELAB_CONTEXT}" ]; then
    set -- --context "${HOMELAB_CONTEXT}" "$@"
  fi
  if [ -n "${HOMELAB_KUBECONFIG}" ]; then
    set -- --kubeconfig "${HOMELAB_KUBECONFIG}" "$@"
  fi

  if kubectl "$@"; then
    return 0
  else
    return "$?"
  fi
}

kubectl_octelium() {
  if [ -n "${OCTELIUM_CONTEXT}" ]; then
    set -- --context "${OCTELIUM_CONTEXT}" "$@"
  fi
  if [ -n "${OCTELIUM_KUBECONFIG}" ]; then
    set -- --kubeconfig "${OCTELIUM_KUBECONFIG}" "$@"
  fi

  if kubectl "$@"; then
    return 0
  else
    return "$?"
  fi
}

octeliumctl_cluster() {
  octeliumctl "$@" --domain "${DOMAIN}"
}

run_with_timeout() {
  timeout_seconds="$1"
  shift

  "$@" &
  command_pid="$!"
  elapsed_seconds=0

  while kill -0 "${command_pid}" >/dev/null 2>&1; do
    if [ "${elapsed_seconds}" -ge "${timeout_seconds}" ]; then
      kill "${command_pid}" >/dev/null 2>&1 || true
      wait "${command_pid}" >/dev/null 2>&1 || true
      return 124
    fi
    sleep 1
    elapsed_seconds=$((elapsed_seconds + 1))
  done

  if wait "${command_pid}"; then
    return 0
  else
    return "$?"
  fi
}

cleanup() {
  local cleanup_status
  cleanup_status=$?
  return "${cleanup_status}"
}
trap cleanup EXIT

note "Checking local tools"
require_command kubectl
require_command curl
require_command dig
require_command octeliumctl
require_command jq
require_command yq

if [ "${FAILURES}" -gt 0 ]; then
  echo "Cannot continue without required local tools." >&2
  exit 1
fi

AFFINE_SUSPENDED="$(
  kubectl kustomize "$(dirname "${BASH_SOURCE[0]}")/../clusters/homelab/apps/affine" |
    yq -r 'select(.kind == "Deployment" and .metadata.name == "affine") | .spec.replicas | (. == 0 and tag == "!!int")'
)"

note "Checking Kubernetes control-plane and connector state"
if kubectl_octelium get namespace "${CONTROL_NAMESPACE}" >/dev/null 2>&1; then
  pass "Octelium control namespace exists: ${CONTROL_NAMESPACE}"
else
  fail "Octelium control namespace is missing: ${CONTROL_NAMESPACE}"
fi

CONTROL_SERVICES="$(kubectl_octelium -n "${CONTROL_NAMESPACE}" get svc -o name 2>/dev/null || true)"
if [ -n "${CONTROL_SERVICES}" ]; then
  pass "Octelium control-plane services are visible"
else
  fail "Octelium control-plane services are not visible"
fi

if kubectl_homelab get namespace "${CLIENT_NAMESPACE}" >/dev/null 2>&1; then
  pass "Octelium client namespace exists: ${CLIENT_NAMESPACE}"
else
  fail "Octelium client namespace is missing: ${CLIENT_NAMESPACE}"
fi

if kubectl_homelab -n "${CLIENT_NAMESPACE}" get externalsecret octelium-client-auth >/dev/null 2>&1; then
  READY="$(kubectl_homelab -n "${CLIENT_NAMESPACE}" get externalsecret octelium-client-auth -o jsonpath='{.status.conditions[?(@.type=="Ready")].status}')"
  if [ "${READY}" = "True" ]; then
    pass "octelium-client-auth ExternalSecret is Ready"
  else
    fail "octelium-client-auth ExternalSecret is not Ready"
  fi
else
  fail "octelium-client-auth ExternalSecret is missing"
fi

TARGET_SECRET="$(kubectl_homelab -n "${CLIENT_NAMESPACE}" get externalsecret octelium-client-auth -o jsonpath='{.status.binding.name}' 2>/dev/null || true)"
if [ -z "${TARGET_SECRET}" ]; then
  TARGET_SECRET="$(kubectl_homelab -n "${CLIENT_NAMESPACE}" get externalsecret octelium-client-auth -o jsonpath='{.spec.target.name}' 2>/dev/null || true)"
fi

if [ -n "${TARGET_SECRET}" ] && kubectl_homelab -n "${CLIENT_NAMESPACE}" get secret "${TARGET_SECRET}" >/dev/null 2>&1; then
  pass "octelium-client-auth target Secret exists: ${TARGET_SECRET}"
else
  fail "octelium-client-auth target Secret is missing"
fi

if kubectl_homelab -n "${CLIENT_NAMESPACE}" get deploy octelium-client >/dev/null 2>&1; then
  REPLICAS="$(kubectl_homelab -n "${CLIENT_NAMESPACE}" get deploy octelium-client -o jsonpath='{.spec.replicas}')"
  READY_REPLICAS="$(kubectl_homelab -n "${CLIENT_NAMESPACE}" get deploy octelium-client -o jsonpath='{.status.readyReplicas}')"
  READY_REPLICAS="${READY_REPLICAS:-0}"
  if [ "${REPLICAS}" -ge 1 ] && [ "${READY_REPLICAS}" -ge 1 ]; then
    pass "octelium-client Deployment is active (${READY_REPLICAS}/${REPLICAS})"
  else
    fail "octelium-client Deployment is not active (${READY_REPLICAS}/${REPLICAS})"
  fi
else
  fail "octelium-client Deployment is missing"
fi

CONNECTOR_PODS_JSON="$(
  kubectl_homelab -n "${CLIENT_NAMESPACE}" get pods \
    -l app.kubernetes.io/instance=octelium-client -o json 2>/dev/null || true
)"
if jq -e \
  '
    [.items[] | select(
      .metadata.deletionTimestamp == null and
      (.status.phase != "Succeeded" and .status.phase != "Failed")
    )] as $pods |
    ($pods | length) > 0 and
    all($pods[]; .metadata.annotations["ambient.istio.io/redirection"] == "enabled")
  ' >/dev/null 2>&1 <<<"${CONNECTOR_PODS_JSON}"; then
  pass "active octelium-client pods have Istio ambient redirection enabled"
else
  fail "active octelium-client pods do not have Istio ambient redirection enabled"
fi

note "Checking API-only ingress boundary"
API_GATEWAY_JSON="$(kubectl_homelab -n istio-system get gateway octelium-api-gateway -o json 2>/dev/null || true)"
if jq -e \
  '
    .spec.selector.istio == "octelium-api-ingressgateway" and
    [.spec.servers[].hosts[]] == ["*"] and
    all(.spec.servers[]; .port.number == 443 and .port.protocol == "HTTPS")
  ' >/dev/null 2>&1 <<<"${API_GATEWAY_JSON}"; then
  pass "dedicated Istio Gateway accepts Cloudflare origin TLS without SNI"
else
  fail "dedicated Istio Gateway does not accept Cloudflare origin TLS without SNI"
fi

API_GATEWAY_SERVICE_JSON="$(kubectl_homelab -n istio-system get service octelium-api-ingressgateway -o json 2>/dev/null || true)"
if jq -e \
  '
    .spec.type == "NodePort" and
    .spec.selector.istio == "octelium-api-ingressgateway" and
    any(.spec.ports[]; .port == 443 and .targetPort == 443 and .nodePort == 30443)
  ' >/dev/null 2>&1 <<<"${API_GATEWAY_SERVICE_JSON}"; then
  pass "dedicated Octelium API gateway owns NodePort 30443"
else
  fail "dedicated Octelium API gateway NodePort is missing or selects the shared gateway"
fi

OCTELIUM_VIRTUALSERVICE_JSON="$(kubectl_homelab -n istio-system get virtualservice octelium-cluster -o json 2>/dev/null || true)"
API_VIRTUALSERVICE_JSON="$(kubectl_homelab -n istio-system get virtualservice octelium-api -o json 2>/dev/null || true)"
if jq -e \
  --arg host "${API_HOST}" \
  '
    .spec.hosts == [$host] and
    .spec.gateways == ["istio-system/octelium-api-gateway"]
  ' >/dev/null 2>&1 <<<"${API_VIRTUALSERVICE_JSON}" &&
  ! jq -e \
    'any(.spec.gateways[]; . == "istio-system/octelium-api-gateway")' \
    >/dev/null 2>&1 <<<"${OCTELIUM_VIRTUALSERVICE_JSON}"; then
  pass "only ${API_HOST} binds to the dedicated API gateway"
else
  fail "dedicated API gateway routing is not limited to ${API_HOST}"
fi

note "Checking Octelium TLS/API endpoints"
for HOST in "${CONTROL_HOSTS[@]}"; do
  HEADER_FILE="$(mktemp "${TMPDIR:-/tmp}/octelium-headers.XXXXXX")"
  HTTP_CODE="$(curl -sS -I --max-time 15 -o "${HEADER_FILE}" -w '%{http_code}' "https://${HOST}" || true)"
  SERVER="$(awk 'tolower($1) == "server:" {print $2}' "${HEADER_FILE}" | tr -d '\r' | tail -1)"
  rm -f "${HEADER_FILE}"
  case "${HTTP_CODE}" in
    200|204|301|302|307|308|401|403|405)
      pass "https://${HOST} responded with HTTP ${HTTP_CODE}"
      ;;
    404)
      if [ "${HOST}" = "${API_HOST}" ]; then
        pass "https://${HOST} responded with HTTP 404 at the gRPC API root"
      elif [ "${SERVER}" = "istio-envoy" ]; then
        fail "https://${HOST} is still a generic Istio 404, not Octelium"
      else
        fail "https://${HOST} returned HTTP 404"
      fi
      ;;
    000|"")
      fail "https://${HOST} did not respond"
      ;;
    *)
      fail "https://${HOST} returned unexpected HTTP ${HTTP_CODE}"
      ;;
  esac
done

if python3 "$(dirname "$0")/octelium-tunnel-check.py" --domain "${DOMAIN}"; then
  pass "public browser API and native TCP tunnel reached Octelium"
else
  fail "Cloudflare Tunnel API transport verification failed"
  GRPC_READY=0
fi

note "Checking Octelium service catalog"
check_catalog

if [ "${GRPC_READY}" -eq 1 ]; then
  if run_with_timeout "${OCTELIUMCTL_TIMEOUT_SECONDS}" octeliumctl_cluster get identityprovider >/tmp/octelium-idp.$$ 2>/tmp/octelium-idp.err.$$; then
    if grep -F "${IDP_NAME}" /tmp/octelium-idp.$$ >/dev/null 2>&1; then
      pass "Octelium IdentityProvider exists: ${IDP_NAME}"
    else
      fail "Octelium IdentityProvider is missing: ${IDP_NAME}"
    fi
  else
    if [ -s /tmp/octelium-idp.err.$$ ]; then
      fail "Octelium IdentityProvider ${IDP_NAME} is not available: $(tr '\n' ' ' </tmp/octelium-idp.err.$$)"
    else
      fail "Octelium IdentityProvider ${IDP_NAME} could not be listed within ${OCTELIUMCTL_TIMEOUT_SECONDS}s"
    fi
  fi
else
  note "Skipping octeliumctl IdentityProvider check because public Octelium gRPC is not available"
fi
rm -f /tmp/octelium-idp.$$ /tmp/octelium-idp.err.$$

if [ "${GRPC_READY}" -eq 1 ]; then
  if run_with_timeout "${OCTELIUMCTL_TIMEOUT_SECONDS}" octeliumctl_cluster get service -o json >/tmp/octelium-services.$$ 2>/tmp/octelium-services.err.$$; then
    SERVICES_JSON="$(cat /tmp/octelium-services.$$)"
    for SERVICE in ${REQUIRED_SERVICES}; do
      if jq -e --arg service "${SERVICE}" '.items[] | select(.metadata.name == $service or .status.primaryHostname == $service)' >/dev/null 2>&1 <<<"${SERVICES_JSON}"; then
        pass "Octelium Service exists: ${SERVICE}"
      else
        fail "Octelium Service is missing: ${SERVICE}"
      fi
    done
    DUPLICATE_PRIMARY_HOSTNAMES="$(
      jq -r '
        [.items[] | select(.spec.isPublic == true) | .status.primaryHostname // empty | select(length > 0)]
        | group_by(.)
        | map(select(length > 1) | .[0])
        | .[]
      ' <<<"${SERVICES_JSON}"
    )"
    if [ -z "${DUPLICATE_PRIMARY_HOSTNAMES}" ]; then
      pass "Octelium public Services have unique primary hostnames"
    else
      fail "Octelium public Services have duplicate primary hostnames: $(tr '\n' ' ' <<<"${DUPLICATE_PRIMARY_HOSTNAMES}")"
    fi
    for SERVICE in affine argocd bazarr compass cordium deluge dispatcharr grafana litellm langfuse multica n8n nofx openclaw policy-bot prowlarr radarr sonarr; do
      if jq -e --arg service "${SERVICE}" '.items[] | select((.metadata.name == $service or .status.primaryHostname == $service) and .spec.mode == "WEB" and .spec.isPublic == true)' >/dev/null 2>&1 <<<"${SERVICES_JSON}"; then
        pass "Octelium Service ${SERVICE} is WEB and public"
      else
        fail "Octelium Service ${SERVICE} is not WEB with isPublic=true"
      fi
    done
    # checkov:skip=CKV_SECRET_6:Public name of an Octelium Secret, not secret data.
    if jq -e '.items[] | select(.metadata.name == "kubernetes-api.homelab" and .spec.mode == "KUBERNETES" and (.spec.isPublic // false) == false and .spec.port == 6443 and .spec.authorization.policies == ["homelab-private-kubernetes-access"] and .spec.config.upstream.url == "https://10.1.0.199:6443" and .spec.config.kubernetes.kubeconfig.fromSecret == "homelab-ci-kubeconfig" and (.spec.config.tls.insecureSkipVerify // false) == false)' >/dev/null 2>&1 <<<"${SERVICES_JSON}"; then
      pass "Octelium Service kubernetes-api.homelab is private and policy-bound"
    else
      fail "Octelium Service kubernetes-api.homelab is not private policy-bound KUBERNETES access"
    fi
    if jq -e '.items[] | select(.metadata.name == "talos-api.homelab" and .spec.mode == "TCP" and (.spec.isPublic // false) == false and (.spec.isTLS // false) == false and .spec.port == 50000 and .spec.authorization.policies == ["homelab-private-talos-access"] and .spec.config.upstream.url == "tcp://10.1.0.199:50000" and (.spec.config.tls // null) == null and (.spec.config.clientCertificate // null) == null)' >/dev/null 2>&1 <<<"${SERVICES_JSON}"; then
      pass "Octelium Service talos-api.homelab is private and policy-bound"
    else
      fail "Octelium Service talos-api.homelab is not private owner-only TCP access"
    fi
    if jq -e '.items[] | select((.metadata.name == "affine" or .status.primaryHostname == "affine") and .spec.isAnonymous == true)' >/dev/null 2>&1 <<<"${SERVICES_JSON}"; then
      pass "Octelium Service affine delegates login to the application"
    else
      fail "Octelium Service affine is not anonymous"
    fi
    for SERVICE in argocd bazarr compass cordium deluge dispatcharr grafana litellm langfuse multica n8n nofx openclaw policy-bot prowlarr radarr sonarr; do
      if jq -e --arg service "${SERVICE}" '.items[] | select((.metadata.name == $service or .status.primaryHostname == $service) and (.spec.isAnonymous // false) == false)' >/dev/null 2>&1 <<<"${SERVICES_JSON}"; then
        pass "Octelium Service ${SERVICE} still requires authentication"
      else
        fail "Octelium Service ${SERVICE} unexpectedly permits anonymous access"
      fi
    done
    if jq -e '.items[] | select((.metadata.name == "nofx" or .status.primaryHostname == "nofx") and .spec.authorization.policies == ["homelab-human-web-access"] and .spec.config.http.header.authorizationMode == "PASS")' >/dev/null 2>&1 <<<"${SERVICES_JSON}"; then
      pass "Octelium Service nofx enforces homelab-human-web-access and passes its application authorization header"
    else
      fail "Octelium Service nofx does not enforce the expected Octelium and application authorization contract"
    fi
    if jq -e '.items[] | select((.metadata.name == "bazarr.default" or .metadata.name == "bazarr" or .status.primaryHostname == "bazarr") and .spec.mode == "WEB" and .spec.isPublic == true and .spec.isAnonymous == false and .spec.port == 80 and .spec.authorization.policies == ["homelab-human-web-access"] and .spec.config.upstream.url == "http://bazarr.media.svc.cluster.local:6767")' >/dev/null 2>&1 <<<"${SERVICES_JSON}"; then
      pass "Octelium Service bazarr requires human authentication and uses its direct cluster upstream"
    else
      fail "Octelium Service bazarr does not enforce the expected authentication and upstream contract"
    fi
    if jq -e '.items[] | select(.metadata.name == "default.cordium" and .metadata.isSystem == true and .status.primaryHostname == "cordium" and .status.namespaceRef.name == "cordium" and .status.managedService != null and .spec.mode == "WEB" and .spec.isPublic == true)' >/dev/null 2>&1 <<<"${SERVICES_JSON}"; then
      pass "Cordium uses its package-managed default.cordium WEB Service"
    else
      fail "Cordium package-managed default.cordium WEB Service is missing or invalid"
    fi
    for SERVICE in affine argocd compass deluge dispatcharr grafana litellm langfuse multica n8n nofx openclaw policy-bot prowlarr radarr sonarr; do
      if jq -e --arg service "${SERVICE}" '.items[] | select((.metadata.name == $service or .status.primaryHostname == $service) and .spec.config.upstream.url == "https://istio-ingressgateway.istio-system.svc.cluster.local:443" and .spec.config.tls.insecureSkipVerify == true)' >/dev/null 2>&1 <<<"${SERVICES_JSON}"; then
        pass "Octelium Service ${SERVICE} uses the non-redirecting Istio HTTPS upstream"
      else
        fail "Octelium Service ${SERVICE} is not using the non-redirecting Istio HTTPS upstream"
      fi
    done
  else
    if [ -s /tmp/octelium-services.err.$$ ]; then
      fail "octeliumctl could not list services for ${DOMAIN}: $(tr '\n' ' ' </tmp/octelium-services.err.$$)"
    else
      fail "octeliumctl could not list services for ${DOMAIN} within ${OCTELIUMCTL_TIMEOUT_SECONDS}s"
    fi
  fi
else
  note "Skipping octeliumctl Service catalog check because public Octelium gRPC is not available"
fi
rm -f /tmp/octelium-services.$$ /tmp/octelium-services.err.$$

if [ "${GRPC_READY}" -eq 1 ]; then
  if run_with_timeout "${OCTELIUMCTL_TIMEOUT_SECONDS}" octeliumctl_cluster get policy homelab-private-kubernetes-access -o json >/tmp/octelium-kubernetes-policy.$$ 2>/tmp/octelium-kubernetes-policy.err.$$; then
    if [ -n "${EXPECTED_KUBERNETES_POLICY}" ] &&
      jq -e --argjson expected "${EXPECTED_KUBERNETES_POLICY}" \
        '.metadata.name == "homelab-private-kubernetes-access" and .spec == $expected.spec' \
        >/dev/null 2>&1 </tmp/octelium-kubernetes-policy.$$; then
      pass "Octelium private Kubernetes Policy matches the repository catalog"
    else
      fail "Octelium private Kubernetes Policy is missing or broader than declared"
    fi
  else
    if [ -s /tmp/octelium-kubernetes-policy.err.$$ ]; then
      fail "Octelium private Kubernetes Policy is unavailable: $(tr '\n' ' ' </tmp/octelium-kubernetes-policy.err.$$)"
    else
      fail "Octelium private Kubernetes Policy could not be read within ${OCTELIUMCTL_TIMEOUT_SECONDS}s"
    fi
  fi
else
  note "Skipping Octelium private Kubernetes Policy check because public Octelium gRPC is not available"
fi
rm -f /tmp/octelium-kubernetes-policy.$$ /tmp/octelium-kubernetes-policy.err.$$

if [ "${GRPC_READY}" -eq 1 ]; then
  if run_with_timeout "${OCTELIUMCTL_TIMEOUT_SECONDS}" octeliumctl_cluster get policy homelab-private-talos-access -o json >/tmp/octelium-talos-policy.$$ 2>/tmp/octelium-talos-policy.err.$$; then
    if [ -n "${EXPECTED_TALOS_POLICY}" ] &&
      jq -e --argjson expected "${EXPECTED_TALOS_POLICY}" \
        '.metadata.name == "homelab-private-talos-access" and .spec == $expected.spec' \
        >/dev/null 2>&1 </tmp/octelium-talos-policy.$$; then
      pass "Octelium private Talos Policy matches the repository catalog"
    else
      fail "Octelium private Talos Policy is missing or broader than declared"
    fi
  else
    if [ -s /tmp/octelium-talos-policy.err.$$ ]; then
      fail "Octelium private Talos Policy is unavailable: $(tr '\n' ' ' </tmp/octelium-talos-policy.err.$$)"
    else
      fail "Octelium private Talos Policy could not be read within ${OCTELIUMCTL_TIMEOUT_SECONDS}s"
    fi
  fi
else
  note "Skipping Octelium private Talos Policy check because public Octelium gRPC is not available"
fi
rm -f /tmp/octelium-talos-policy.$$ /tmp/octelium-talos-policy.err.$$

if [ "${GRPC_READY}" -eq 1 ]; then
  if run_with_timeout "${OCTELIUMCTL_TIMEOUT_SECONDS}" octeliumctl_cluster get user homelab-cordium-user -o json >/tmp/octelium-user.$$ 2>/tmp/octelium-user.err.$$; then
    USER_JSON="$(cat /tmp/octelium-user.$$)"
    if jq -e '.metadata.name == "homelab-cordium-user" and (((.spec.authorization.policies // []) | index("homelab-cordium-user-access")) != null)' >/dev/null 2>&1 <<<"${USER_JSON}"; then
      pass "Cordium access policy is attached to its dedicated human User"
    else
      fail "Cordium access policy is not attached to homelab-cordium-user"
    fi
  else
    if [ -s /tmp/octelium-user.err.$$ ]; then
      fail "octeliumctl could not get homelab-cordium-user for ${DOMAIN}: $(tr '\n' ' ' </tmp/octelium-user.err.$$)"
    else
      fail "octeliumctl could not get homelab-cordium-user for ${DOMAIN} within ${OCTELIUMCTL_TIMEOUT_SECONDS}s"
    fi
  fi
else
  note "Skipping Octelium User policy check because public Octelium gRPC is not available"
fi
rm -f /tmp/octelium-user.$$ /tmp/octelium-user.err.$$

note "Checking public app and Enterprise console hostnames"
while read -r HOST; do
    [ -n "${HOST}" ] || continue
    HEADER_FILE="$(mktemp "${TMPDIR:-/tmp}/octelium-app-headers.XXXXXX")"
    CURL_ERR="$(mktemp "${TMPDIR:-/tmp}/octelium-app-curl.XXXXXX")"
    PRIVATE_IPV4="$(
      dig +short @1.1.1.1 "${HOST}" A 2>/dev/null |
        awk '/^100\.64\./ {print; exit}'
    )"
    PRIVATE_IPV6="$(
      dig +short @1.1.1.1 "${HOST}" AAAA 2>/dev/null |
        awk '/^fdee:b76e:/ {print; exit}'
    )"
    PUBLIC_IPV4="$(
      dig +short @1.1.1.1 "${HOST}" A 2>/dev/null |
        awk '/^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$/ {print; exit}'
    )"
    if [ -n "${PRIVATE_IPV4}" ] || [ -n "${PRIVATE_IPV6}" ]; then
      fail "https://${HOST} still resolves to private Octelium service records (${PRIVATE_IPV4:-no A}/${PRIVATE_IPV6:-no AAAA})"
      rm -f "${HEADER_FILE}" "${CURL_ERR}"
      continue
    fi
    if [ -z "${PUBLIC_IPV4}" ]; then
      fail "https://${HOST} has no public IPv4 DNS answer"
      rm -f "${HEADER_FILE}" "${CURL_ERR}"
      continue
    else
      pass "https://${HOST} resolves publicly for clientless access"
    fi

    if [ "${HOST}" = "${AFFINE_HOST}" ] && [ "${AFFINE_SUSPENDED}" = true ]; then
      note "Skipping AFFiNE HTTP probe: repository Deployment has zero replicas"
      rm -f "${HEADER_FILE}" "${CURL_ERR}"
      continue
    fi

    CURL_REQUEST=(-I)
    if [ "${HOST}" = "console.stinkyboi.com" ]; then
      # Octelium returns a bare 401 to curl but a login redirect to browsers.
      CURL_REQUEST=(-H 'Accept: text/html' -A 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/138.0.0.0 Safari/537.36')
    fi
    CURL_OUT="$(
      curl -sS "${CURL_REQUEST[@]}" --max-time 20 -D "${HEADER_FILE}" -o /dev/null -w '%{http_code} %{remote_ip}' "https://${HOST}${TEST_PATH}" 2>"${CURL_ERR}" || true
    )"
    HTTP_CODE="${CURL_OUT%% *}"
    REMOTE_IP="${CURL_OUT#* }"
    SERVER="$(awk 'tolower($1) == "server:" {print $2}' "${HEADER_FILE}" | tr -d '\r' | tail -1)"
    LOCATION="$(awk 'tolower($1) == "location:" {print $2}' "${HEADER_FILE}" | tr -d '\r' | tail -1)"

    if [ "${HOST}" = "console.stinkyboi.com" ]; then
      case "${HTTP_CODE} ${LOCATION}" in
        '303 https://stinkyboi.com/login?redirect=https%3A%2F%2Fconsole.stinkyboi.com%2F'*)
          pass "https://${HOST}${TEST_PATH} returns browsers to the public console after login"
          ;;
        *)
          fail "https://${HOST}${TEST_PATH} did not return the expected console login redirect (HTTP ${HTTP_CODE}, Location: ${LOCATION:-missing})"
          ;;
      esac
      rm -f "${HEADER_FILE}" "${CURL_ERR}"
      continue
    fi

    case "${HTTP_CODE}" in
      200|204|301|302|303|307|308|401|403|405)
        pass "https://${HOST}${TEST_PATH} responded through the public access path with HTTP ${HTTP_CODE}"
        ;;
      404)
        fail "https://${HOST}${TEST_PATH} returned HTTP 404; the public access route did not match this hostname"
        ;;
      000|"")
        fail "https://${HOST}${TEST_PATH} did not respond publicly; curl: $(tr '\n' ' ' <"${CURL_ERR}")"
        ;;
      *)
        fail "https://${HOST}${TEST_PATH} returned unexpected HTTP ${HTTP_CODE} from ${REMOTE_IP:-unknown} server ${SERVER:-unknown}"
        ;;
    esac

    rm -f "${HEADER_FILE}" "${CURL_ERR}"
done <<<"${APP_HOSTS}"

note "Checking Bazarr rejects unauthenticated access"
for BAZARR_PATH in / /api/system/ping; do
  BAZARR_HEADER_FILE="$(mktemp "${TMPDIR:-/tmp}/bazarr-headers.XXXXXX")"
  BAZARR_CURL_ERR="$(mktemp "${TMPDIR:-/tmp}/bazarr-curl.XXXXXX")"
  BAZARR_HTTP_CODE="$(
    curl -sS --max-time 20 -D "${BAZARR_HEADER_FILE}" -o /dev/null -w '%{http_code}' \
      "https://${BAZARR_HOST}${BAZARR_PATH}" 2>"${BAZARR_CURL_ERR}" || true
  )"
  BAZARR_UNAUTHORIZED="$(
    awk 'tolower($1) == "x-octelium-unauthorized:" {print tolower($2)}' "${BAZARR_HEADER_FILE}" |
      tr -d '\r' |
      tail -1
  )"
  if [ "${BAZARR_HTTP_CODE}" = "401" ] && [ "${BAZARR_UNAUTHORIZED}" = "true" ]; then
    pass "https://${BAZARR_HOST}${BAZARR_PATH} requires Octelium authentication"
  else
    fail "https://${BAZARR_HOST}${BAZARR_PATH} returned HTTP ${BAZARR_HTTP_CODE:-000} with x-octelium-unauthorized=${BAZARR_UNAUTHORIZED:-missing}; curl: $(tr '\n' ' ' <"${BAZARR_CURL_ERR}")"
  fi
  rm -f "${BAZARR_HEADER_FILE}" "${BAZARR_CURL_ERR}"
done

note "Checking NOFX rejects unauthenticated access"
for NOFX_PATH in / /api/health; do
  NOFX_HEADER_FILE="$(mktemp "${TMPDIR:-/tmp}/nofx-headers.XXXXXX")"
  NOFX_CURL_ERR="$(mktemp "${TMPDIR:-/tmp}/nofx-curl.XXXXXX")"
  NOFX_HTTP_CODE="$(
    curl -sS --max-time 20 -D "${NOFX_HEADER_FILE}" -o /dev/null -w '%{http_code}' \
      "https://${NOFX_HOST}${NOFX_PATH}" 2>"${NOFX_CURL_ERR}" || true
  )"
  NOFX_UNAUTHORIZED="$(
    awk 'tolower($1) == "x-octelium-unauthorized:" {print tolower($2)}' "${NOFX_HEADER_FILE}" |
      tr -d '\r' |
      tail -1
  )"
  if [ "${NOFX_HTTP_CODE}" = "401" ] && [ "${NOFX_UNAUTHORIZED}" = "true" ]; then
    pass "https://${NOFX_HOST}${NOFX_PATH} requires Octelium authentication"
  else
    fail "https://${NOFX_HOST}${NOFX_PATH} returned HTTP ${NOFX_HTTP_CODE:-000} with x-octelium-unauthorized=${NOFX_UNAUTHORIZED:-missing}; curl: $(tr '\n' ' ' <"${NOFX_CURL_ERR}")"
  fi
  rm -f "${NOFX_HEADER_FILE}" "${NOFX_CURL_ERR}"
done

if [ "${AFFINE_SUSPENDED}" = true ]; then
  note "Skipping AFFiNE native-client probes: repository Deployment has zero replicas"
else
  note "Checking AFFiNE native-client bootstrap"
  AFFINE_ORIGIN="assets://."
  AFFINE_PREFLIGHT_HEADERS="$(mktemp "${TMPDIR:-/tmp}/affine-preflight-headers.XXXXXX")"
  AFFINE_PREFLIGHT_ERR="$(mktemp "${TMPDIR:-/tmp}/affine-preflight-curl.XXXXXX")"
  AFFINE_PREFLIGHT_CODE="$(
    curl -sS -X OPTIONS --max-time 20 \
      -D "${AFFINE_PREFLIGHT_HEADERS}" \
      -o /dev/null \
      -w '%{http_code}' \
      -H "Origin: ${AFFINE_ORIGIN}" \
      -H 'Access-Control-Request-Method: POST' \
      -H 'Access-Control-Request-Headers: content-type,x-affine-version,x-operation-name' \
      "https://${AFFINE_HOST}/graphql" 2>"${AFFINE_PREFLIGHT_ERR}" || true
  )"
  AFFINE_ALLOW_ORIGIN="$(awk 'tolower($1) == "access-control-allow-origin:" {print $2}' "${AFFINE_PREFLIGHT_HEADERS}" | tr -d '\r' | tail -1)"
  AFFINE_ALLOW_METHODS="$(awk 'tolower($1) == "access-control-allow-methods:" {$1=""; sub(/^ /, ""); print}' "${AFFINE_PREFLIGHT_HEADERS}" | tr -d '\r' | tr '[:lower:]' '[:upper:]' | tail -1)"
  AFFINE_ALLOW_HEADERS="$(awk 'tolower($1) == "access-control-allow-headers:" {$1=""; sub(/^ /, ""); print}' "${AFFINE_PREFLIGHT_HEADERS}" | tr -d '\r' | tr '[:upper:]' '[:lower:]' | tail -1)"

  if { [ "${AFFINE_PREFLIGHT_CODE}" = "200" ] || [ "${AFFINE_PREFLIGHT_CODE}" = "204" ]; } &&
    [ "${AFFINE_ALLOW_ORIGIN}" = "${AFFINE_ORIGIN}" ] &&
    grep -F 'POST' >/dev/null 2>&1 <<<"${AFFINE_ALLOW_METHODS}" &&
    grep -F 'content-type' >/dev/null 2>&1 <<<"${AFFINE_ALLOW_HEADERS}" &&
    grep -F 'x-affine-version' >/dev/null 2>&1 <<<"${AFFINE_ALLOW_HEADERS}" &&
    grep -F 'x-operation-name' >/dev/null 2>&1 <<<"${AFFINE_ALLOW_HEADERS}"; then
    pass "AFFiNE accepts the native-client CORS preflight"
  else
    fail "AFFiNE native-client CORS preflight failed with HTTP ${AFFINE_PREFLIGHT_CODE}; allow-origin=${AFFINE_ALLOW_ORIGIN:-missing}; allow-methods=${AFFINE_ALLOW_METHODS:-missing}; allow-headers=${AFFINE_ALLOW_HEADERS:-missing}; curl: $(tr '\n' ' ' <"${AFFINE_PREFLIGHT_ERR}")"
  fi
  rm -f "${AFFINE_PREFLIGHT_HEADERS}" "${AFFINE_PREFLIGHT_ERR}"

  AFFINE_GRAPHQL_HEADERS="$(mktemp "${TMPDIR:-/tmp}/affine-graphql-headers.XXXXXX")"
  AFFINE_GRAPHQL_BODY="$(mktemp "${TMPDIR:-/tmp}/affine-graphql-body.XXXXXX")"
  AFFINE_GRAPHQL_ERR="$(mktemp "${TMPDIR:-/tmp}/affine-graphql-curl.XXXXXX")"
  AFFINE_GRAPHQL_CODE="$(
    curl -sS -X POST --max-time 20 \
      -D "${AFFINE_GRAPHQL_HEADERS}" \
      -o "${AFFINE_GRAPHQL_BODY}" \
      -w '%{http_code}' \
      -H "Origin: ${AFFINE_ORIGIN}" \
      -H 'Content-Type: application/json' \
      -H 'x-affine-version: 0.27.0' \
      -H 'x-operation-name: serverConfig' \
      --data-binary '{"operationName":"serverConfig","query":"query serverConfig { serverConfig { baseUrl } }","variables":{}}' \
      "https://${AFFINE_HOST}/graphql" 2>"${AFFINE_GRAPHQL_ERR}" || true
  )"
  AFFINE_GRAPHQL_ALLOW_ORIGIN="$(awk 'tolower($1) == "access-control-allow-origin:" {print $2}' "${AFFINE_GRAPHQL_HEADERS}" | tr -d '\r' | tail -1)"
  if [ "${AFFINE_GRAPHQL_CODE}" = "200" ] &&
    [ "${AFFINE_GRAPHQL_ALLOW_ORIGIN}" = "${AFFINE_ORIGIN}" ] &&
    jq -e --arg base_url "https://${AFFINE_HOST}" '.data.serverConfig.baseUrl == $base_url' "${AFFINE_GRAPHQL_BODY}" >/dev/null 2>&1; then
    pass "AFFiNE native client can discover https://${AFFINE_HOST}"
  else
    fail "AFFiNE native-client serverConfig request failed with HTTP ${AFFINE_GRAPHQL_CODE}; allow-origin=${AFFINE_GRAPHQL_ALLOW_ORIGIN:-missing}; curl: $(tr '\n' ' ' <"${AFFINE_GRAPHQL_ERR}")"
  fi

  AFFINE_PRIVATE_CODE="$(
    curl -sS -X POST --max-time 20 \
      -D "${AFFINE_GRAPHQL_HEADERS}" \
      -o "${AFFINE_GRAPHQL_BODY}" \
      -w '%{http_code}' \
      -H "Origin: ${AFFINE_ORIGIN}" \
      -H 'Content-Type: application/json' \
      -H 'x-affine-version: 0.27.0' \
      -H 'x-operation-name: getWorkspaces' \
      --data-binary '{"operationName":"getWorkspaces","query":"query getWorkspaces { workspaces { id } }","variables":{}}' \
      "https://${AFFINE_HOST}/graphql" 2>"${AFFINE_GRAPHQL_ERR}" || true
  )"
  AFFINE_PRIVATE_ALLOW_ORIGIN="$(awk 'tolower($1) == "access-control-allow-origin:" {print $2}' "${AFFINE_GRAPHQL_HEADERS}" | tr -d '\r' | tail -1)"
  if [ "${AFFINE_PRIVATE_CODE}" = "200" ] &&
    [ "${AFFINE_PRIVATE_ALLOW_ORIGIN}" = "${AFFINE_ORIGIN}" ] &&
    jq -e '.data == null and .errors[0].extensions.status == 401 and .errors[0].extensions.type == "AUTHENTICATION_REQUIRED"' "${AFFINE_GRAPHQL_BODY}" >/dev/null 2>&1; then
    pass "AFFiNE still denies unauthenticated workspace access"
  else
    fail "AFFiNE did not return the expected authentication error for an anonymous workspace query; HTTP ${AFFINE_PRIVATE_CODE}; allow-origin=${AFFINE_PRIVATE_ALLOW_ORIGIN:-missing}; curl: $(tr '\n' ' ' <"${AFFINE_GRAPHQL_ERR}")"
  fi
  rm -f "${AFFINE_GRAPHQL_HEADERS}" "${AFFINE_GRAPHQL_BODY}" "${AFFINE_GRAPHQL_ERR}"
fi

note "Checking public callback hostnames"
while read -r HOST CALLBACK_PATH MODE METHOD; do
    [ -n "${HOST}" ] || continue
    METHOD="${METHOD:-GET}"
    HEADER_FILE="$(mktemp "${TMPDIR:-/tmp}/octelium-callback-headers.XXXXXX")"
    BODY_FILE="$(mktemp "${TMPDIR:-/tmp}/octelium-callback-body.XXXXXX")"
    CURL_ERR="$(mktemp "${TMPDIR:-/tmp}/octelium-callback-curl.XXXXXX")"
    PRIVATE_IPV4="$(
      dig +short @1.1.1.1 "${HOST}" A 2>/dev/null |
        awk '/^100\.64\./ {print; exit}'
    )"
    PRIVATE_IPV6="$(
      dig +short @1.1.1.1 "${HOST}" AAAA 2>/dev/null |
        awk '/^fdee:b76e:/ {print; exit}'
    )"
    PUBLIC_IPV4="$(
      dig +short @1.1.1.1 "${HOST}" A 2>/dev/null |
        awk '/^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$/ {print; exit}'
    )"
    if [ -n "${PRIVATE_IPV4}" ] || [ -n "${PRIVATE_IPV6}" ]; then
      fail "https://${HOST} still resolves to private Octelium service records (${PRIVATE_IPV4:-no A}/${PRIVATE_IPV6:-no AAAA})"
      rm -f "${HEADER_FILE}" "${BODY_FILE}" "${CURL_ERR}"
      continue
    fi
    if [ -z "${PUBLIC_IPV4}" ]; then
      fail "https://${HOST} has no public IPv4 DNS answer"
      rm -f "${HEADER_FILE}" "${BODY_FILE}" "${CURL_ERR}"
      continue
    else
      pass "https://${HOST} resolves publicly for callback access"
    fi

    CURL_OUT="$(
      curl -sS -X "${METHOD}" --max-time 20 -D "${HEADER_FILE}" -o "${BODY_FILE}" -w '%{http_code} %{remote_ip}' "https://${HOST}${CALLBACK_PATH}" 2>"${CURL_ERR}" || true
    )"
    HTTP_CODE="${CURL_OUT%% *}"
    REMOTE_IP="${CURL_OUT#* }"
    SERVER="$(awk 'tolower($1) == "server:" {print $2}' "${HEADER_FILE}" | tr -d '\r' | tail -1)"

    case "${HTTP_CODE}" in
      200|204|301|302|307|308|400|401|403|405)
        if [ "${MODE}" = "expect-policy-bot-400" ]; then
          if [ "${HTTP_CODE}" = "400" ]; then
            pass "${METHOD} https://${HOST}${CALLBACK_PATH} reached the Policy Bot webhook handler with HTTP 400"
          else
            fail "${METHOD} https://${HOST}${CALLBACK_PATH} returned HTTP ${HTTP_CODE}; expected Policy Bot webhook validation HTTP 400"
          fi
        else
          pass "${METHOD} https://${HOST}${CALLBACK_PATH} reached the callback route with HTTP ${HTTP_CODE}"
        fi
        ;;
      404)
        if [ "${MODE}" = "expect-n8n-404" ] && grep -qi 'webhook' "${BODY_FILE}"; then
          pass "${METHOD} https://${HOST}${CALLBACK_PATH} reached the callback host with expected app-level HTTP 404"
        else
          fail "${METHOD} https://${HOST}${CALLBACK_PATH} returned HTTP 404 without an expected app response; the callback route may be hitting an edge or gateway catch-all"
        fi
        ;;
      000|"")
        fail "${METHOD} https://${HOST}${CALLBACK_PATH} did not respond publicly; curl: $(tr '\n' ' ' <"${CURL_ERR}")"
        ;;
      *)
        fail "${METHOD} https://${HOST}${CALLBACK_PATH} returned unexpected HTTP ${HTTP_CODE} from ${REMOTE_IP:-unknown} server ${SERVER:-unknown}"
        ;;
    esac

    rm -f "${HEADER_FILE}" "${BODY_FILE}" "${CURL_ERR}"
done <<<"${CALLBACK_PROBES}"

if [ "${FAILURES}" -gt 0 ]; then
  echo "Octelium e2e check failed with ${FAILURES} failure(s)." >&2
  exit 1
fi

echo "Octelium e2e check passed."

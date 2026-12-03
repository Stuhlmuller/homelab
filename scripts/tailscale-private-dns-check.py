#!/usr/bin/env python3
"""Validate the fixed DNS migration inventory and gate public retirement."""
import sys
if __name__ == "__main__" and not sys.flags.isolated:
    raise SystemExit("Run with python3 -I")

import argparse
import hashlib
import ipaddress
import json
from pathlib import Path
import re
import runpy
import socket
import subprocess
import tempfile
import uuid

ROOT = Path(__file__).resolve().parent.parent
INVENTORY = ROOT / "scripts/config/tailscale-private-dns.json"
TARGET = "homelab-ingress.tail67beb.ts.net"
MESH = (ipaddress.ip_network("100.64.0.0/10"), ipaddress.ip_network("fd7a:115c:a1e0::/48"))
MIGRATION_NAMES_SHA256 = "4c4ce2ef575a18a2e18e6cc782a12228fc92fb4f3908c1ccc6a80da52f730b59"
OCE_NAMES = ["console.oce.stinkyboi.com", "*.agents.oce.stinkyboi.com"]
# Post-migration private additions never enter the fixed public-retirement set.
PRIVATE_ONLY_NAMES = OCE_NAMES + ["uptime-kuma.stinkyboi.com", "immich.stinkyboi.com", "cleanuparr.stinkyboi.com", "maintainerr.stinkyboi.com"]
CRITICAL_PATHS = {"fleet_setup_denied", "harbor_node_pulls", "native_api", "cordium_reconnect", "public_callbacks"}
APEX = "stinkyboi.com"
ADDRESS_TYPES = {"A", "AAAA", "CNAME"}
NATIVE_CNAME_NAMES = (
    "octelium-transport.stinkyboi.com",
    "kubernetes-api-ci.stinkyboi.com",
    "octelium-api.octelium.stinkyboi.com",
    "portal.octelium.stinkyboi.com",
)
NATIVE_NAMES = (APEX, *NATIVE_CNAME_NAMES)
NATIVE_CONNECTOR_NAMES = {*NATIVE_NAMES, "octelium-api.stinkyboi.com", "octelium.stinkyboi.com",
                          "portal.stinkyboi.com", "cordium.stinkyboi.com",
                          "*.cordium.stinkyboi.com", "console.stinkyboi.com"}
REQUIRED_SHARED_HOSTS = {"fleet.stinkyboi.com", "mastodon.stinkyboi.com",
                         "n8n-webhook.stinkyboi.com", "policy-bot-hook.stinkyboi.com"}
SHARED_HOSTS = REQUIRED_SHARED_HOSTS | {"bazel-cache.stinkyboi.com", "openwiki.stinkyboi.com"}
TAILNET_APPLY_TRANSPORT = (
    ".github/workflows/terragrunt-apply.yml",
    ".github/workflows/deployment-checks.yml",
    "scripts/ci/install-kubeconfig.sh",
    "scripts/ci/tailscale-access-check.py",
    "scripts/ci/terragrunt-current-main.sh",
    "IaC/homelab/us-west-2/apps/tailscale",
    "IaC/terragrunt-catalog/modules/tailscale-access",
    "IaC/terragrunt-catalog/units/operator/tailscale-access/terragrunt.hcl",
    "clusters/homelab/apps/tailscale/ci-rbac.yaml",
    "clusters/homelab/apps/tailscale/externalsecret.yaml",
    "clusters/homelab/apps/tailscale/values.yaml",
)


def run(*command, stdin=None):
    result = subprocess.run(command, input=stdin, capture_output=True, text=True, timeout=45)
    if result.returncode:
        raise RuntimeError(f"Preflight command failed: {command[0]}; private output withheld")
    return result.stdout


def inventory():
    value = json.loads(INVENTORY.read_text())
    fields = {"ingress_hostname", "hostnames", "retired_hostnames", "retired_private_hostnames"}
    if set(value) != fields or value["ingress_hostname"] != TARGET:
        raise RuntimeError("Unexpected private DNS target or inventory fields")
    for key in ("hostnames", "retired_hostnames"):
        if not isinstance(value[key], list) or not value[key]:
            raise RuntimeError("DNS inventory requires explicit nonempty hostname lists")
        for host in value[key]:
            if not isinstance(host, str) or not (re.fullmatch(
                    r"(?:[a-z0-9-]+\.)?stinkyboi\.com|\*\.cordium\.stinkyboi\.com", host)
                    or host in OCE_NAMES):
                raise RuntimeError("DNS inventory includes a hostname outside the reviewed scope")
    names = value["hostnames"] + value["retired_hostnames"]
    if len(names) != len(set(names)):
        raise RuntimeError("DNS inventory includes duplicate or conflicting names")
    migration = value["hostnames"][:27]
    digest = hashlib.sha256("\n".join(sorted(migration)).encode()).hexdigest()
    if digest != MIGRATION_NAMES_SHA256 or value["hostnames"][27:] != PRIVATE_ONLY_NAMES:
        raise RuntimeError("The public retirement inventory must retain the fixed 27-name migration set and reviewed private-only names")
    private_retirements = value["retired_private_hostnames"]
    if (not isinstance(private_retirements, list)
            or any(not isinstance(name, str) or name not in value["hostnames"]
                   for name in private_retirements)
            or len(private_retirements) != len(set(private_retirements))):
        raise RuntimeError("Private retirements must name unique approved inventory entries")
    return value


def active_names(value, *, migration_only=False):
    names = value["hostnames"][:27] if migration_only else value["hostnames"]
    retired = set(value["retired_private_hostnames"])
    return [name for name in names if name not in retired]


def retirement_names(value):
    names = value["hostnames"][:27]
    if len(names) != 27 or names.count(APEX) != 1 or len(set(names)) != 27:
        raise RuntimeError("Public retirement requires the fixed 27-name private inventory")
    retired = [name for name in names if name != APEX]
    if len(retired) != 26 or set(retired) & set(value["retired_hostnames"]):
        raise RuntimeError("Public retirement requires exactly 26 approved non-apex names")
    return retired


def verify_main(expected):
    if not re.fullmatch(r"[0-9a-f]{40}", expected or ""):
        raise RuntimeError("Execution requires the full reviewed main commit")
    if run("git", "-C", str(ROOT), "status", "--porcelain=v1",
           "--untracked-files=all", "--ignore-submodules=none"):
        raise RuntimeError("Execution requires a clean checkout, including untracked files")
    head = run("git", "-C", str(ROOT), "rev-parse", "HEAD").strip()
    remote = run("git", "ls-remote", "https://github.com/Stuhlmuller/homelab.git", "refs/heads/main").split()
    if head != expected or remote != [expected, "refs/heads/main"]:
        raise RuntimeError("Checkout and remote main must match the reviewed execution commit")
    for path in ("scripts/tailscale-private-dns.sh", "scripts/tailscale-private-dns-check.py",
                 "scripts/config/tailscale-private-dns.json"):
        run("git", "-C", str(ROOT), "cat-file", "-e", f"HEAD:{path}")


def mesh_address(value):
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return False
    return any(address in network for network in MESH)


def probe(host, address=None, path="/", protocol=None):
    command = ["curl", "--disable", "--silent", "--show-error", "--noproxy", "*", "--proto", "=https",
               "--connect-timeout", "10", "--max-time", "20",
               "--dump-header", "-", "--output", "/dev/null", "--write-out", "\n%{http_code}"]
    if address:
        endpoint = f"[{address}]" if ":" in address else address
        command += ["--connect-to", f"{host}:443:{endpoint}:443"]
    if protocol:
        command += ["--http2", "--header", f"content-type: {protocol}", "--header", "TE: trailers",  # codespell:ignore te
                    "--header", "x-grpc-web: 1", "--data-binary", ""]
    command += [f"https://{host}{path}"]
    with tempfile.TemporaryDirectory(prefix="homelab-api-probe-") as temporary:
        body = Path(temporary) / "body"
        command[command.index("--output") + 1] = str(body)
        headers, status = run(*command).rsplit("\n", 1)
        if protocol:
            validate = runpy.run_path(str(ROOT / "scripts/octelium-api-response.py"))["unauthenticated"]
            if int(status) != 200 or not validate(headers.encode(), body.read_bytes(), native=protocol == "application/grpc"):
                raise RuntimeError("Octelium API native and browser HTTP/2 authentication probes must pass")
    return int(status), [line.strip().lower() for line in headers.splitlines()]


def mesh_addresses():
    service = json.loads(run("kubectl", "-n", "traefik", "get", "service", "traefik-private", "-o", "json"))
    spec = service.get("spec", {})
    annotations = service.get("metadata", {}).get("annotations", {})
    ingress = service.get("status", {}).get("loadBalancer", {}).get("ingress", [])
    if (spec.get("type") != "LoadBalancer" or spec.get("loadBalancerClass") != "tailscale"
            or annotations.get("tailscale.com/hostname") != "homelab-ingress"
            or {item.get("hostname", "").rstrip(".") for item in ingress} - {"", TARGET}
            or not any(item.get("hostname", "").rstrip(".") == TARGET for item in ingress)
            or not any(port.get("port") == 443 and port.get("targetPort") == 8443 for port in spec.get("ports", []))):
        raise RuntimeError("Traefik Service must publish the declared Tailscale hostname and HTTPS port")
    published = {item["ip"] for item in ingress if item.get("ip")}
    if not published or not all(mesh_address(address) for address in published):
        raise RuntimeError("Tailscale Service must publish only nonempty mesh addresses")
    binary = "/Applications/Tailscale.app/Contents/MacOS/Tailscale"
    status = json.loads(run(binary if Path(binary).is_file() else "tailscale", "status", "--json"))
    if (status.get("BackendState") != "Running" or not status.get("Self", {}).get("Online")
            or status.get("CurrentTailnet", {}).get("MagicDNSSuffix") != "tail67beb.ts.net"):
        raise RuntimeError("The current operator Tailscale profile must be online in the declared tailnet")
    peers = [peer for peer in status.get("Peer", {}).values()
             if peer.get("DNSName", "").rstrip(".") == TARGET and peer.get("Online")]
    if len(peers) != 1 or not published <= set(peers[0].get("TailscaleIPs", [])):
        raise RuntimeError("Service addresses must belong to the unique online homelab-ingress Tailscale peer")
    addresses = {"A": [], "AAAA": []}
    for address in sorted(published):
        addresses["AAAA" if ":" in address else "A"].append(str(ipaddress.ip_address(address)))
    if any(len(items) > 1 for items in addresses.values()):
        raise RuntimeError("The single ingress peer must publish at most one address per family")
    return addresses


def declared_routes():
    config = json.loads(run("kubectl", "-n", "traefik", "get", "configmap", "traefik-routes", "-o", "json"))
    for name in ("routes.yaml", "tls.yaml"):
        if config.get("data", {}).get(name) != (ROOT / "clusters/homelab/apps/traefik" / name).read_text():
            raise RuntimeError("Deployed Traefik routes/TLS config differ from the reviewed checkout")


def deployment_suspended(namespace, name):
    live = json.loads(run("kubectl", "-n", namespace, "get", "deployment", name, "-o", "json"))
    return (live.get("metadata", {}).get("name") == name
            and live.get("metadata", {}).get("namespace") == namespace
            and type(live.get("spec", {}).get("replicas")) is int and live["spec"]["replicas"] == 0
            and live.get("status", {}).get("replicas", 0) == 0)


def affine_suspended():
    source = json.loads(run("yq", "-o=json", ".", str(ROOT / "clusters/homelab/apps/affine/deployment.yaml")))
    if (source.get("kind") != "Deployment" or source.get("metadata", {}).get("name") != "affine"
            or type(source.get("spec", {}).get("replicas")) is not int or source["spec"]["replicas"] != 0):
        return False
    return deployment_suspended("affine", "affine")


def openclaw_suspended():
    source = json.loads(run("yq", "-o=json", ".", str(ROOT / "clusters/homelab/apps/openclaw/values.yaml")))
    controllers = source.get("controllers") if isinstance(source, dict) else None
    controller = controllers.get("openclaw") if isinstance(controllers, dict) else None
    if not isinstance(controller, dict) or type(controller.get("replicas")) is not int or controller["replicas"] != 0:
        return False
    if not deployment_suspended("ai", "openclaw"):
        return False
    slices = json.loads(run("kubectl", "-n", "ai", "get", "endpointslices", "-l",
                            "kubernetes.io/service-name=openclaw", "-o", "json"))
    items = slices.get("items") if isinstance(slices, dict) else None
    return (isinstance(slices, dict) and slices.get("kind") == "List"
            and isinstance(items, list) and bool(items)
            and all(isinstance(item, dict) and isinstance(item.get("metadata"), dict)
                    and item.get("kind") == "EndpointSlice" and item["metadata"].get("namespace") == "ai"
                    and isinstance(item["metadata"].get("labels"), dict)
                    and item["metadata"]["labels"].get("kubernetes.io/service-name") == "openclaw"
                    and item.get("endpoints") in (None, []) for item in items))


def routes(value, address=None):
    for hostname in value["hostnames"]:
        if hostname == "octelium-api.stinkyboi.com":
            for protocol in ("application/grpc", "application/grpc-web+proto"):
                probe(hostname, address, "/octelium.api.main.user.v1.MainService/GetStatus", protocol)
        else:
            wildcard = hostname.startswith("*.")
            child = "agent-" + "0" * 32 if hostname == OCE_NAMES[1] else "dns-preflight"
            test_host = hostname.replace("*.", child + ".", 1) if wildcard else hostname
            path = "/v2/" if hostname == "harbor.stinkyboi.com" else "/"
            status, headers = probe(test_host, address, path)
            accepted = 200 <= status < 400 or status in (401, 403) or (wildcard and hostname != OCE_NAMES[1] and status == 404)
            if hostname == "affine.stinkyboi.com" and status in (500, 502, 503):
                accepted = affine_suspended()
            elif hostname == "openclaw.stinkyboi.com" and status in (500, 502):
                accepted = openclaw_suspended()
            if not accepted:
                raise RuntimeError(f"Traefik TLS/upstream readiness failed for {hostname}: HTTP {status}")
            if hostname == "harbor.stinkyboi.com" and (status != 401 or not any(
                    line.startswith('www-authenticate: bearer realm="https://harbor.stinkyboi.com/service/token"')
                    for line in headers)):
                raise RuntimeError("Harbor registry authentication realm must retain its canonical HTTPS hostname")
        print(f"Verified mesh TLS route: {hostname}", file=sys.stderr)


def authoritative_servers():
    output = run("dig", "+noall", "+comments", "+authority", "+time=3", "+tries=1",
                 "+norecurse", "@a.gtld-servers.net", APEX, "NS")
    authority_count = re.search(r"\bAUTHORITY:\s*(\d+)", output)
    flags = re.search(r";; flags:\s*([^;]+);", output)
    if (not re.search(r"status:\s*NOERROR\b", output) or not authority_count or not flags
            or "qr" not in flags.group(1).split() or "tc" in flags.group(1).split()):
        raise RuntimeError("Public parent delegation could not be inspected")
    names = []
    authority = False
    for line in output.splitlines():
        if line.startswith(";; AUTHORITY SECTION:"):
            authority = True
        elif line.startswith(";;") or not line.strip():
            continue
        elif authority:
            fields = line.split()
            if (len(fields) != 5 or fields[0].rstrip(".").lower() != APEX or not fields[1].isdigit()
                    or fields[2] != "IN" or fields[3] != "NS"):
                raise RuntimeError("Unexpected public parent delegation response")
            names.append(fields[4].lower())
    if len(names) < 2 or len(names) != int(authority_count.group(1)) or len(names) != len(set(names)) or any(
            not re.fullmatch(r"[a-z0-9-]+\.ns\.cloudflare\.com\.", name) for name in names):
        raise RuntimeError("Expected complete Cloudflare parent delegation")
    return sorted(names)


def verify_zone_nameservers(api_names):
    if (not isinstance(api_names, list) or len(api_names) < 2
            or any(not isinstance(name, str) or not re.fullmatch(
                r"[a-z0-9-]+\.ns\.cloudflare\.com\.?", name.lower()) for name in api_names)):
        raise RuntimeError("Cloudflare zone nameservers are incomplete")
    normalized = [name.lower().rstrip(".") + "." for name in api_names]
    if len(normalized) != len(set(normalized)) or set(normalized) != set(authoritative_servers()):
        raise RuntimeError("Selected Cloudflare zone nameservers differ from public parent delegation")


def answers(server, host, kind):
    return [(record[1], record[2], record[3]) for record in public_answers(server, host, kind)]


def previous_ttl(value, names=None):
    # API ttl=1 means automatic; measure served TTLs instead of assuming its duration.
    ttl = 0
    for server in authoritative_servers():
        for hostname in names if names is not None else retirement_names(value):
            for kind in ("A", "AAAA", "CNAME"):
                ttl = max([ttl] + [record[2] for record in answers(server, hostname, kind)])
    return ttl


def public_answers(server, hostname, kind):
    output = run("dig", "+noall", "+comments", "+answer", "+authority", "+time=3", "+tries=1",
                 "+norecurse", "@" + server, hostname, kind)
    header = re.search(r"status:\s*(\w+)", output)
    flags = re.search(r";; flags:\s*([^;]+);", output)
    answer_count = re.search(r"\bANSWER:\s*(\d+)", output)
    if (not header or header.group(1) not in ("NOERROR", "NXDOMAIN") or not flags
            or "aa" not in flags.group(1).split() or "tc" in flags.group(1).split() or not answer_count):
        raise RuntimeError(f"Incomplete authoritative DNS inspection for {hostname}")
    section = ""
    answer = []
    for line in output.splitlines():
        if line.startswith(";; ANSWER SECTION:"):
            section = "answer"
        elif line.startswith(";; AUTHORITY SECTION:"):
            section = "authority"
        elif line.startswith(";;") or not line.strip():
            continue
        elif section == "answer":
            fields = line.split()
            if len(fields) < 5 or fields[2] != "IN" or not fields[1].isdigit():
                raise RuntimeError(f"Unexpected authoritative answer for {hostname}")
            answer.append((fields[0].rstrip(".").lower(), fields[3], fields[4], int(fields[1])))
    if answer and answer[0][0] != hostname:
        raise RuntimeError(f"Unexpected authoritative answer owner for {hostname}")
    if len(answer) != int(answer_count.group(1)):
        raise RuntimeError(f"Incomplete authoritative answer for {hostname}")
    return answer


def inspect_public_zone(value, zone_records, current, names=None):
    wildcard_child = "dns-preflight.cordium.stinkyboi.com" if names is None else None
    names = list(names) if names is not None else retirement_names(value)
    targets = set(names)
    inspected = names + ([wildcard_child] if wildcard_child else [])
    if not isinstance(zone_records, list) or not isinstance(current, list):
        raise RuntimeError("Complete public-zone and selected-record snapshots are required")
    seen_ids = set()
    selected = set()
    for record in zone_records:
        if (not isinstance(record, dict) or set(record) != {"id", "name", "type"}
                or not isinstance(record["id"], str) or not record["id"] or record["id"] in seen_ids
                or not isinstance(record["name"], str) or not record["name"]
                or not isinstance(record["type"], str) or record["type"] not in ADDRESS_TYPES | {"NS"}):
            raise RuntimeError("Incomplete or duplicate public-zone record metadata")
        seen_ids.add(record["id"])
        owner = record["name"]
        kind = record["type"]
        if owner in targets and kind in ADDRESS_TYPES:
            selected.add((record["id"], owner, kind))
        if wildcard_child and owner not in targets and owner.endswith(".cordium.stinkyboi.com"):
            raise RuntimeError(f"Out-of-scope public Cordium child blocks retirement: {owner}")
        if (kind == "NS" and owner != APEX
                and any(host == owner or host.endswith("." + owner)
                        or (owner.startswith("*.") and host.endswith(owner[1:]))
                        for host in inspected)):
            raise RuntimeError(f"Public child-zone delegation blocks retirement: {owner}")
        if (kind in ADDRESS_TYPES and owner.startswith("*.") and owner not in targets
                and any(host.endswith(owner[1:]) for host in inspected)):
            raise RuntimeError(f"Out-of-scope public wildcard blocks retirement: {owner}")
    selected_current = set()
    for record in current:
        if (not isinstance(record, dict) or record.get("name") not in targets
                or not isinstance(record.get("type"), str) or record["type"] not in ADDRESS_TYPES
                or not isinstance(record.get("id"), str)):
            raise RuntimeError("Selected public record snapshot is invalid")
        selected_current.add((record["id"], record["name"], record["type"]))
    if selected != selected_current or len(selected_current) != len(current):
        raise RuntimeError("Public-zone inventory differs from selected exact-owner records")
    by_name = {name: set() for name in names}
    for record in current:
        by_name[record["name"]].add(record["type"])
    for server in authoritative_servers():
        for host in inspected:
            source = "*.cordium.stinkyboi.com" if host == wildcard_child else host
            for kind in ADDRESS_TYPES:
                response = public_answers(server, host, kind)
                if response and not by_name[source]:
                    raise RuntimeError(f"Unexpected effective public answer source for {host}")
    return len(names)


def native_record_targets():
    apex_ips = mesh_addresses()["A"]
    if len(apex_ips) != 1:
        raise RuntimeError("Exactly one verified private Traefik IPv4 is required")
    tunnel_id = run("env", "AWS_IGNORE_CONFIGURED_ENDPOINT_URLS=true", "AWS_PAGER=", "aws", "ssm", "get-parameter", "--region", "us-west-2",
                    "--name", "/homelab/octelium/cloudflare-tunnel-id", "--with-decryption",
                    "--no-cli-pager", "--query", "Parameter.Value", "--output", "text").strip()
    return apex_ips[0], f"{uuid.UUID(tunnel_id)}.cfargotunnel.com"


def validate_native_records(records, apex_ip, tunnel):
    if not isinstance(records, list):
        raise RuntimeError("Native retirement needs a complete record snapshot")
    owners = set()
    for record in records:
        if (not isinstance(record, dict) or set(record) != {"id", "name", "type", "content", "ttl", "proxied"}
                or not isinstance(record["name"], str) or record["name"] not in NATIVE_NAMES
                or record["name"] in owners or not isinstance(record["content"], str)
                or not isinstance(record["id"], str) or not re.fullmatch(r"[0-9a-f]{32}", record["id"])
                or type(record["ttl"]) is not int or record["ttl"] < 1
                or type(record["proxied"]) is not bool):
            raise RuntimeError("Invalid, duplicate or out-of-scope native DNS record")
        expected = ("A", apex_ip, False) if record["name"] == APEX else ("CNAME", tunnel, True)
        if (record["type"], record["content"].rstrip(".").lower(), record["proxied"]) != expected:
            raise RuntimeError(f"Native DNS target or proxy state drifted for {record['name']}")
        owners.add(record["name"])


def inspect_native_zone(value, zone_records, current):
    validate_native_records(current, *native_record_targets())
    if not isinstance(zone_records, list):
        raise RuntimeError("Native retirement requires a complete zone snapshot")
    for record in zone_records:
        if (not isinstance(record, dict) or set(record) != {"id", "name", "type", "content"}
                or not all(isinstance(record[field], str) for field in ("id", "name", "type"))
                or record["content"] is not None and not isinstance(record["content"], str)):
            raise RuntimeError("Invalid zone record metadata")
        content = (record["content"] or "").lower()
        if record["type"] in {"CNAME", "MX", "NS", "SRV", "HTTPS", "SVCB", "ALIAS"} and any(
                field.rstrip(".") in NATIVE_NAMES for field in content.split()):
            raise RuntimeError(f"DNS record {record['name']} still targets a native retirement name")
        if (record["type"] == "TXT" and record["name"] == APEX and content.strip('"').startswith("v=spf1 ")
                and re.search(r"(?<= )[-+?~]?a(?::stinkyboi\.com\.?)?(?:/[^ ]+)?(?= |$)", content.strip('"'))):
            raise RuntimeError("Apex SPF still uses an address-based A mechanism")
    records = [{key: record[key] for key in ("id", "name", "type")}
               for record in zone_records if record["type"] in ADDRESS_TYPES | {"NS"}]
    inspect_public_zone(value, records, current, NATIVE_NAMES)


def validate_native_evidence(evidence, expected_sha):
    if (not isinstance(evidence, dict)
            or set(evidence) != {"reviewed_main_sha", "terragrunt_apply_run_id", "previous_ttl_seconds",
                                 "checked_names", "baseline_records"}
            or evidence["reviewed_main_sha"] != expected_sha
            or evidence["checked_names"] != list(NATIVE_NAMES)
            or type(evidence["terragrunt_apply_run_id"]) is not int or evidence["terragrunt_apply_run_id"] <= 0
            or type(evidence["previous_ttl_seconds"]) is not int or evidence["previous_ttl_seconds"] < 0):
        raise RuntimeError("Native retirement requires the reviewed SHA, fixed inventory, baseline and protected apply run")
    validate_native_records(evidence["baseline_records"], *native_record_targets())
    if evidence["baseline_records"] and evidence["previous_ttl_seconds"] == 0:
        raise RuntimeError("Native retirement baseline must include measured public TTLs")


def connector_ingress(app):
    manifest = ROOT / "clusters/homelab/apps" / app / "configmap.yaml"
    desired = json.loads(run("yq", "-o=json", ".", str(manifest)))
    name = desired["metadata"]["name"]
    live = json.loads(run("kubectl", "-n", app, "get", "configmap", name, "-o", "json"))
    if live.get("data") != desired["data"]:
        raise RuntimeError(f"Deployed {app} ingress differs from reviewed main")
    return json.loads(run("yq", "-o=json", ".ingress", "-", stdin=live["data"]["config.yaml"]))


def verify_shared_connector_routes(incumbent, replacement):
    incumbent_hosts = {route.get("hostname", "") for route in incumbent}
    replacement_hosts = {route.get("hostname", "") for route in replacement}
    if any(host == name or (host.startswith("*.") and name.endswith(host[1:]))
           for host in incumbent_hosts | replacement_hosts for name in NATIVE_CONNECTOR_NAMES):
        raise RuntimeError("A Cloudflare connector still declares native Octelium routes")
    required = [route for route in incumbent if route.get("hostname") in SHARED_HOSTS]
    fallback = {"service": "http_status:404"}
    if (not incumbent or incumbent[-1] != fallback or not REQUIRED_SHARED_HOSTS <= replacement_hosts
            or replacement != required + [fallback]):
        raise RuntimeError("The incumbent and staged connector need identical surviving shared routes")


def native_cutover(value, evidence, expected_sha):
    workflow = (ROOT / ".github/workflows/terragrunt-apply.yml").read_text()
    if "tailscale-access-check.py apply" not in workflow or "OCTELIUM_CI_AUTH_TOKEN" in workflow:
        raise RuntimeError("Terragrunt Apply must use the verified Tailnet Kubernetes transport")
    if (ROOT / ".github/workflows/octelium-rscstore-backup.yml").exists():
        raise RuntimeError("The legacy Octelium resource-store backup caller must be retired")
    run_id = evidence["terragrunt_apply_run_id"]
    run_path = f"repos/Stuhlmuller/homelab/actions/runs/{run_id}"
    receipt = json.loads(run("gh", "api", run_path))
    applied_sha = receipt.get("head_sha")
    if (receipt.get("path") != ".github/workflows/terragrunt-apply.yml"
            or receipt.get("head_branch") != "main" or not isinstance(applied_sha, str)
            or not re.fullmatch(r"[0-9a-f]{40}", applied_sha)
            or receipt.get("event") != "workflow_dispatch" or receipt.get("conclusion") != "success"):
        raise RuntimeError("Provide a successful protected Terragrunt Apply dispatch from main")
    jobs = json.loads(run("gh", "api", f"{run_path}/jobs?per_page=100"))["jobs"]
    writer_steps = {"Verify Current Main Commit", "Join Tailnet as Terragrunt Apply",
                    "Scope Tailnet Routing and DNS", "Configure Kubernetes Credentials", "Run Live Terragrunt Apply"}
    if not any(job.get("name") == "Terragrunt Apply" and job.get("conclusion") == "success"
               and writer_steps <= {step.get("name") for step in job.get("steps", [])
                                    if step.get("conclusion") == "success"} for job in jobs):
        raise RuntimeError("Protected run must prove authenticated Tailnet Kubernetes access and apply")
    if applied_sha != expected_sha:
        try:
            run("git", "-C", str(ROOT), "merge-base", "--is-ancestor", applied_sha, expected_sha)
            run("git", "-C", str(ROOT), "diff", "--quiet", applied_sha, expected_sha, "--", *TAILNET_APPLY_TRANSPORT)
        except RuntimeError as error:
            raise RuntimeError("The protected apply must be from a main ancestor with unchanged Tailnet transport") from error
    if APEX in active_names(value):
        raise RuntimeError("The apex must be withdrawn from the private route inventory")
    declared_routes()
    if not deployment_suspended("public-tunnel", "cloudflared"):
        raise RuntimeError("The replacement connector must remain dormant through DNS withdrawal")
    verify_shared_connector_routes(connector_ingress("octelium-public"), connector_ingress("public-tunnel"))
    run("python3", "-I", str(ROOT / "scripts/verify-gitops.py"), "--application", "octelium-public",
        "--expected-sha", expected_sha, "--deployment", "octelium-public/cloudflared")


def validate_retirement_evidence(evidence, value, expected_sha):
    if not isinstance(evidence, dict) or set(evidence) != {
            "reviewed_main_sha", "resolver_ip", "owner_tailnet_dns_confirmed", "normal_client_dns_confirmed",
            "critical_paths_confirmed", "off_tailnet", "previous_ttl_seconds", "checked_names", "baseline_records"}:
        raise RuntimeError("Retirement evidence must contain the complete reviewed cutover fields")
    if evidence["reviewed_main_sha"] != expected_sha or not re.fullmatch(r"[0-9a-f]{40}", expected_sha or ""):
        raise RuntimeError("Retirement evidence must match the reviewed main SHA")
    try:
        resolver = ipaddress.ip_address(evidence["resolver_ip"])
    except (ValueError, TypeError):
        raise RuntimeError("Retirement evidence requires a valid resolver IPv4") from None
    if resolver.version != 4 or resolver not in MESH[0]:
        raise RuntimeError("Retirement evidence resolver must be a tailnet IPv4")
    if evidence["owner_tailnet_dns_confirmed"] is not True or evidence["normal_client_dns_confirmed"] is not True:
        raise RuntimeError("Owner tailnet DNS and normal-client acceptance must be recorded")
    critical = evidence["critical_paths_confirmed"]
    if not isinstance(critical, dict) or set(critical) != CRITICAL_PATHS or any(value is not True for value in critical.values()):
        raise RuntimeError("All critical client and callback checks must be recorded")
    off_tailnet = evidence["off_tailnet"]
    if not isinstance(off_tailnet, dict) or set(off_tailnet) != set(retirement_names(value)) or any(
            decision not in ("migrated", "accepted_loss") for decision in off_tailnet.values()):
        raise RuntimeError("Every retired app subdomain needs an off-tailnet caller decision")
    ttl = evidence["previous_ttl_seconds"]
    if type(ttl) is not int or ttl < 0:
        raise RuntimeError("Retirement evidence needs the old maximum public TTL")
    if evidence["checked_names"] != retirement_names(value):
        raise RuntimeError("Public baseline must confirm the ordered 26 non-apex names were queried")
    records = evidence["baseline_records"]
    if not isinstance(records, list) or (records and ttl == 0):
        raise RuntimeError("Public baseline records require a measured old TTL")
    ids = set()
    for record in records:
        if (not isinstance(record, dict) or set(record) != {"id", "name", "type", "content", "proxied", "ttl"}
                or not isinstance(record["id"], str) or not record["id"] or record["id"] in ids
                or record["name"] not in retirement_names(value)
                or not isinstance(record["type"], str) or record["type"] not in ADDRESS_TYPES
                or not isinstance(record["content"], str) or not record["content"]
                or type(record["proxied"]) is not bool or type(record["ttl"]) is not int or record["ttl"] < 1):
            raise RuntimeError("Public baseline contains an invalid, duplicate or out-of-scope record")
        ids.add(record["id"])
    return str(resolver)


def verify_private_dns(value, addresses, resolver_ip):
    run("python3", "-I", str(ROOT / "scripts/tailnet-dns-check.py"), "--server", resolver_ip)
    expected = set(addresses["A"] + addresses["AAAA"])
    for hostname in active_names(value):
        test_host = hostname.replace("*.", "dns-preflight.", 1)
        resolved = {item[4][0] for item in socket.getaddrinfo(test_host, 443, type=socket.SOCK_STREAM)}
        if resolved != expected:
            raise RuntimeError(f"Normal client DNS for {hostname} does not match the private Traefik Service")
    routes({"hostnames": active_names(value, migration_only=True)})
    print("Direct resolver, normal client DNS, and migration HTTPS routes verified", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--retire-private", action="store_true", help="Prepare fixed 26-name public app retirement")
    scope.add_argument("--retire-native", action="store_true", help="Retire fixed Octelium native DNS records")
    parser.add_argument("--target-names", action="store_true", help="List the fixed native record owners")
    parser.add_argument("--execute", action="store_true", help="Gate retirement on reviewed main and cutover evidence")
    parser.add_argument("--check", action="store_true", help="Read-only live route readiness check")
    parser.add_argument("--baseline-ttl", action="store_true", help="Measure the old maximum authoritative TTL")
    parser.add_argument("--zone-name-servers", help="Cloudflare zone nameservers to compare with parent delegation")
    parser.add_argument("--inspect-zone", type=Path, help="Inspect complete public-zone record metadata before deletion")
    parser.add_argument("--current", type=Path, help="Selected exact-owner records for public-zone inspection")
    parser.add_argument("--expected-sha")
    parser.add_argument("--evidence", type=Path, help="Private cutover evidence JSON outside this repository")
    args = parser.parse_args()
    value = inventory()
    retirement = args.retire_private or args.retire_native
    if args.target_names:
        if not args.retire_native or args.execute:
            parser.error("--target-names requires read-only --retire-native")
        print(json.dumps(NATIVE_NAMES))
        return
    if args.zone_name_servers is not None:
        if not retirement or args.execute:
            parser.error("--zone-name-servers requires a read-only retirement scope")
        verify_zone_nameservers(json.loads(args.zone_name_servers))
        return
    if args.inspect_zone or args.current:
        if not retirement or args.execute or not args.inspect_zone or not args.current:
            parser.error("--inspect-zone requires a read-only retirement scope and --current")
        inspect = inspect_native_zone if args.retire_native else inspect_public_zone
        inspect(value, json.loads(args.inspect_zone.read_text()), json.loads(args.current.read_text()))
        return
    if args.baseline_ttl:
        if not retirement or args.execute:
            parser.error("--baseline-ttl requires a read-only retirement scope")
        print(previous_ttl(value, NATIVE_NAMES) if args.retire_native else previous_ttl(value))
        return
    if args.execute:
        if not retirement or not args.expected_sha or not args.evidence:
            parser.error("--execute requires a retirement scope, --expected-sha and --evidence")
        verify_main(args.expected_sha)
        if args.evidence.resolve().is_relative_to(ROOT):
            raise RuntimeError("Keep retirement evidence outside the public repository")
        evidence = json.loads(args.evidence.read_text())
        if args.retire_native:
            validate_native_evidence(evidence, args.expected_sha)
            if previous_ttl(value, NATIVE_NAMES) > evidence["previous_ttl_seconds"]:
                raise RuntimeError("Current native DNS TTL exceeds the saved baseline")
            native_cutover(value, evidence, args.expected_sha)
            return
        resolver_ip = validate_retirement_evidence(evidence, value, args.expected_sha)
        if previous_ttl(value) > evidence["previous_ttl_seconds"]:
            raise RuntimeError("Current public TTL exceeds the saved baseline; capture and review a new baseline")
    elif args.evidence or args.expected_sha:
        parser.error("--evidence and --expected-sha require --execute")
    if args.retire_native:
        if args.check:
            parser.error("--check is available for the original private DNS cutover")
        print("Fixed five-name native retirement inventory verified")
        return
    if args.retire_private and not (args.execute or args.check):
        print(f"Fixed 26-name public retirement inventory verified; {len(active_names(value))} private names retained")
        return
    addresses = mesh_addresses()
    if args.execute or args.check:
        declared_routes()
    if args.execute or args.check:
        route_value = {"hostnames": active_names(value, migration_only=args.retire_private)}
        for address in addresses["A"] + addresses["AAAA"]:
            routes(route_value, address)
    if args.execute:
        verify_private_dns(value, addresses, resolver_ip)
    elif not args.check:
        print("Verified controller-owned mesh addresses: " + json.dumps(addresses))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)

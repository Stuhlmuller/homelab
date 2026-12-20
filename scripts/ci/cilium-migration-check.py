#!/usr/bin/env python3
"""Exercise mixed Flannel and Cilium pod routing in a disposable Kind cluster."""

import argparse
from contextlib import contextmanager
import hashlib
import ipaddress
import json
import re
from pathlib import Path
import subprocess
import tarfile
import tempfile
import threading
import time
import urllib.request


ROOT = Path(__file__).resolve().parents[2]
CLUSTER = "cilium-migration-check"
CONTROL = CLUSTER + "-control-plane"
WORKER = CLUSTER + "-worker"
NODE = "kindest/node:v1.34.0@sha256:7416a61b42b1662ca6ca89f02028ac133a309a2a30ba309614e8ec94d976dc5a"
PYTHON = "cgr.dev/chainguard/python:latest@sha256:5d7edd76101b0b8112b723072125f428dbfd291d7cc56a6418a5f619023e2542"
FLANNEL = "https://raw.githubusercontent.com/flannel-io/flannel/v0.27.4/Documentation/kube-flannel.yml"
CHART = "https://helm.cilium.io/cilium-1.20.5.tgz"
SELECTOR = "io.cilium.migration/cilium-default"
COEXISTENCE_SELECTOR = "homelab.stuhlmuller.dev/cilium-coexistence"


def run(*args, **kwargs):
    result = subprocess.run(args, capture_output=True, text=True, timeout=kwargs.pop("timeout", 300), **kwargs)
    if result.returncode:
        raise RuntimeError(f"{' '.join(args)}: {result.stderr or result.stdout}")
    return result.stdout


def download(url, destination, expected_hash):
    with urllib.request.urlopen(url, timeout=30) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != expected_hash:
        raise ValueError(f"Unexpected content hash for {url}")
    destination.write_bytes(data)


def apply(kubectl, obj):
    run(*kubectl, "apply", "-f", "-", input=json.dumps(obj))


def endpoint(kubectl, name, node, attachment=False, ports=(8080,), *, ambient=False):
    metadata = {"name": name, "labels": {"fixture": name}}
    if ambient:
        metadata["labels"]["istio.io/dataplane-mode"] = "ambient"
    if attachment:
        metadata["annotations"] = {"k8s.v1.cni.cncf.io/networks": "secondary"}
    apply(kubectl, {
        "apiVersion": "v1",
        "kind": "Pod",
        "metadata": metadata,
        "spec": {
            "nodeName": node,
            "serviceAccountName": name if ambient else "default",
            "automountServiceAccountToken": False,
            "containers": [{
                "name": f"http-{port}",
                "image": PYTHON,
                "command": ["/usr/bin/python3", "-m", "http.server", str(port)],
                "readinessProbe": {"httpGet": {"port": port, "path": "/"}},
            } for port in ports],
        },
    })
    run(*kubectl, "wait", f"pod/{name}", "--for=condition=Ready", "--timeout=180s")
    pod = json.loads(run(*kubectl, "get", f"pod/{name}", "-o", "json"))
    if attachment:
        networks = json.loads(pod["metadata"]["annotations"]["k8s.v1.cni.cncf.io/network-status"])
        secondary = [entry for entry in networks if entry["name"] == "default/secondary"]
        if len(secondary) != 1 or secondary[0].get("default") or not secondary[0].get("ips"):
            raise AssertionError(f"{name} has no non-default Multus attachment")
        run(*kubectl, "exec", name, "--", "/usr/bin/python3", "-c",
            "import socket,sys; assert sys.argv[1] in dict(socket.if_nameindex()).values()",
            secondary[0]["interface"])
    return ipaddress.ip_address(pod["status"]["podIP"])


def probe(kubectl, source, address, port):
    run(*kubectl, "exec", source, "--", "/usr/bin/python3", "-c",
        "import sys,urllib.request; urllib.request.urlopen(sys.argv[1],timeout=8).read()",
        f"http://{address}:{port}/", timeout=30)


def steady_image(image, daemonset):
    repository = {"cilium": "cilium", "cilium-envoy": "cilium-envoy"}[daemonset]
    path = f"harbor.stinkyboi.com/mirror/quay.io/cilium/{repository}"
    return re.fullmatch(re.escape(path) + r":[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,127}@sha256:[0-9a-f]{64}", image) is not None


def verify_service_api(docs):
    """Cilium must be able to reach Kubernetes before Service translation works."""
    expected = {"cilium": {"cilium-agent", "config", "clean-cilium-state"},
                "cilium-envoy": {"cilium-envoy"}, "cilium-operator": {"cilium-operator"}}
    endpoint = {"KUBERNETES_SERVICE_HOST": "10.1.0.199", "KUBERNETES_SERVICE_PORT": "6443"}
    for doc in docs:
        if doc["kind"] not in ("DaemonSet", "Deployment"):
            continue
        name = doc["metadata"]["name"]
        required = expected.pop(name)
        spec = doc["spec"]["template"]["spec"]
        for container in spec.get("initContainers", []) + spec["containers"]:
            if container["name"] in required:
                actual = [v for v in container.get("env", []) if v["name"] in endpoint]
                if len(actual) != 2 or {v["name"]: v.get("value") for v in actual} != endpoint:
                    raise ValueError(f"{name} must use the direct Kubernetes endpoint")
                required.remove(container["name"])
        if required:
            raise ValueError(f"Missing API clients in {name}")
    if expected:
        raise ValueError("Missing Cilium workload")


def verify_steady_render(chart, *, replacement=False, audit=False, enforcement=False):
    """Check the real Talos overlay before applying any Kind-only overrides."""
    base = ROOT / "clusters/homelab/platform/cilium"
    overlay = ["-f", str(base / "values-kube-proxy-replacement.yaml")] if replacement else []
    if audit or enforcement:
        if not replacement:
            raise ValueError("Policy activation requires service replacement")
        overlay.extend(["-f", str(base / "values-policy-audit.yaml")])
    if enforcement:
        overlay.extend(["-f", str(base / "values-policy-enforcement.yaml")])
    rendered = run("helm", "template", "cilium", str(chart), "-n", "kube-system",
                   "--kube-version", "1.34.0", "-f", str(base / "values-migration.yaml"),
                   "-f", str(base / "values-homelab.yaml"), "-f", str(base / "values-steady.yaml"), *overlay)
    docs = json.loads(run("yq", "ea", "-o=json", "-I=0", "[.]", "-", input=rendered))
    configs = [doc["data"] for doc in docs if doc["kind"] == "ConfigMap"
               and doc["metadata"]["name"] == "cilium-config"]
    expected = {
        "custom-cni-conf": "false", "cni-exclusive": "false",
        "write-cni-conf-when-ready": "/host/etc/cni/net.d/05-cilium.conflist",
        "mtu": "1500", "enable-policy": "never", "kube-proxy-replacement": "false",
        "tunnel-protocol": "vxlan", "tunnel-port": "8473", "cluster-pool-ipv4-cidr": "10.245.0.0/16",
    }
    if replacement:
        expected.update({"kube-proxy-replacement": "true", "bpf-lb-sock": "true",
                         "bpf-lb-sock-hostns-only": "true", "devices": "enp2s0+"})
        verify_service_api(docs)
    if audit or enforcement:
        expected.update({"enable-policy": "default", "policy-audit-mode": "false" if enforcement else "true",
                     "enable-node-selector-labels": "true", "node-labels": "node:^node-role[.]kubernetes[.]io/control-plane$"})
    if enforcement:
        expected["enable-host-firewall"] = "false"
    if len(configs) != 1 or not expected.items() <= configs[0].items():
        raise ValueError("Steady Cilium render changed Multus delegation, MTU, routing or policy mode")
    agents = [doc for doc in docs if doc["kind"] == "DaemonSet"]
    if sorted(doc["metadata"]["name"] for doc in agents) != ["cilium", "cilium-envoy"]:
        raise ValueError("Expected exactly the Cilium and Envoy DaemonSets")
    for agent in agents:
        spec = agent["spec"]
        pod = spec["template"]["spec"]
        if spec["updateStrategy"] != {"type": "OnDelete"} or pod["nodeSelector"] != {"kubernetes.io/os": "linux"}:
            raise ValueError("Steady Cilium and Envoy must use explicit restarts on all Linux nodes")
        for container in pod.get("initContainers", []) + pod["containers"]:
            if not steady_image(container["image"], agent["metadata"]["name"]):
                raise ValueError("Steady Cilium images must use Harbor")
    return docs


def verify_policy_audit(chart):
    expected = verify_steady_render(chart, replacement=True)
    config, = [obj["data"] for obj in expected if obj["kind"] == "ConfigMap"
               and obj["metadata"]["name"] == "cilium-config"]
    if "policy-audit-mode" in config:
        raise ValueError("The replacement baseline must precede audit")
    config.update({"enable-policy": "default", "policy-audit-mode": "true",
                     "enable-node-selector-labels": "true", "node-labels": "node:^node-role[.]kubernetes[.]io/control-plane$"})
    if verify_steady_render(chart, replacement=True, audit=True) != expected:
        raise ValueError("Policy audit may change only policy mode and control-plane identity settings in cilium-config")


def verify_policy_enforcement(chart):
    expected = verify_steady_render(chart, replacement=True, audit=True)
    config, = [obj["data"] for obj in expected if obj["kind"] == "ConfigMap"
               and obj["metadata"]["name"] == "cilium-config"]
    config["policy-audit-mode"] = "false"
    if verify_steady_render(chart, replacement=True, enforcement=True) != expected:
        raise ValueError("Permanent enforcement may only disable policy-audit-mode in cilium-config")


def install_cilium(kubectl, chart, *settings, pilot=False, homelab=False):
    # Kind needs the mounting init containers that Talos supplies at boot.
    shared = [] if not homelab else [
        "-f", str(ROOT / "clusters/homelab/platform/cilium/values-homelab.yaml")]
    # Kind has no homelab registry credentials. Preserve the homelab settings
    # while fetching the chart's same upstream image versions directly.
    images = [] if not homelab else [
        "--set", "image.repository=quay.io/cilium/cilium",
        "--set", "envoy.image.repository=quay.io/cilium/cilium-envoy",
        "--set", "operator.image.repository=quay.io/cilium/operator"]
    coexistence = [] if pilot else [
        "-f", str(ROOT / "clusters/homelab/platform/cilium/values-coexistence.yaml")]
    rendered = run("helm", "template", "cilium", str(chart), "-n", "kube-system",
                   "--kube-version", "1.34.0", "-f",
                   str(ROOT / "clusters/homelab/platform/cilium/values-migration.yaml"),
                   *shared,
                   *coexistence,
                   "--set", "bpf.autoMount.enabled=true", "--set", "cgroup.autoMount.enabled=true",
                   *images,
                   *settings)
    run(*kubectl, "apply", "-f", "-", input=rendered)
    run(*kubectl, "-n", "kube-system", "rollout", "status", "ds/cilium", "--timeout=240s")


def install_flannel_plugins(directory):
    archive = directory / "cni-plugins.tgz"
    download(
        "https://github.com/containernetworking/plugins/releases/download/v1.8.0/cni-plugins-linux-amd64-v1.8.0.tgz",
        archive,
        "ab3bda535f9d90766cccc90d3dddb5482003dd744d7f22bcf98186bf8eea8be6",
    )
    with tarfile.open(archive) as plugins:
        for name in ("bridge", "host-local", "portmap"):
            path = directory / name
            with plugins.extractfile("./" + name) as source:
                path.write_bytes(source.read())
            path.chmod(0o755)
            for node in (CONTROL, WORKER):
                run("docker", "cp", str(path), f"{node}:/opt/cni/bin/{name}")


def install_multus(kubectl):
    manifest = ROOT / "clusters/homelab/platform/multus/multus.yaml"
    run(*kubectl, "apply", "-f", str(manifest))
    daemonset = json.loads(run(*kubectl, "-n", "kube-system", "get", "ds/kube-multus-ds", "-o", "json"))
    template = daemonset["spec"]["template"]["spec"]
    images = [container["image"] for container in template["initContainers"] + template["containers"]]
    if not all(re.fullmatch(r"ghcr\.io/k8snetworkplumbingwg/multus-cni:[^@]+@sha256:[0-9a-f]{64}", image)
               for image in images):
        raise ValueError("Multus bootstrap containers require digest-pinned upstream images")
    run(*kubectl, "wait", "--for=condition=Established",
        "crd/network-attachment-definitions.k8s.cni.cncf.io", "--timeout=60s")
    run(*kubectl, "-n", "kube-system", "rollout", "status", "ds/kube-multus-ds", "--timeout=180s")
    apply(kubectl, {
        "apiVersion": "k8s.cni.cncf.io/v1",
        "kind": "NetworkAttachmentDefinition",
        "metadata": {"name": "secondary", "namespace": "default"},
        "spec": {"config": json.dumps({
            "cniVersion": "0.3.1",
            "type": "bridge",
            "name": "secondary",
            "bridge": "fixture-net1",
            "ipam": {"type": "host-local", "subnet": "192.0.2.0/24"},
        })},
    })


def wait_for_multus_default(node):
    # Containerd reloads CNI independently of the DaemonSet readiness check.
    # The first fixture needs the Multus shim before its Pod starts.
    deadline = time.monotonic() + 45
    while True:
        runtime = json.loads(run("docker", "exec", node, "crictl", "info", timeout=5))
        networks = runtime.get("cniconfig", {}).get("Networks") or []
        for network in networks:
            if network["IFName"] == "eth0" and any(
                plugin["Network"]["type"] == "multus-shim" for plugin in network["Config"]["Plugins"]
            ):
                return
        if time.monotonic() >= deadline:
            raise RuntimeError(f"{node} did not load Multus as its default CNI")
        time.sleep(1)


def ambient_endpoint(kubectl, name, node):
    run(*kubectl, "create", "serviceaccount", name)
    address = endpoint(kubectl, name, node, attachment=node == WORKER, ambient=True)
    run(*kubectl, "wait", f"pod/{name}", "--timeout=60s",
        r"--for=jsonpath={.metadata.annotations.ambient\.istio\.io/redirection}=enabled")
    return address


def wait_trial_endpoint(kubectl, name):
    # The agent publishes this object asynchronously after CNI ADD. Pod
    # readiness alone does not guarantee API visibility of its endpoint.
    resource = "ciliumendpoint/" + name
    run(*kubectl, "wait", resource, "--for=create", "--timeout=60s")
    run(*kubectl, "get", resource)


def verify_ambient_worker(kubectl, stage, plain_ip, pool, *, managed=False):
    for resource in ("deploy/istiod", "ds/istio-cni-node", "ds/ztunnel"):
        run(*kubectl, "-n", "istio-system", "rollout", "status", resource, "--timeout=180s")
    wait_for_multus_default(WORKER)
    server = "mesh-" + stage
    address = ambient_endpoint(kubectl, server, WORKER)
    if address not in ipaddress.ip_network(pool):
        raise AssertionError(f"{server} outside expected overlay: {address}")
    if managed:
        wait_trial_endpoint(kubectl, server)

    def allow(client, destination=address, port=8080):
        deadline = time.monotonic() + 60
        while True:
            try:
                probe(kubectl, client, destination, port)
                return
            except RuntimeError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(1)

    tunnel = run(*kubectl, "-n", "istio-system", "get", "pods", "-l", "app=ztunnel",
                 "--field-selector", "spec.nodeName=" + WORKER, "-o", "name").strip()

    def inbound():
        logs = run(*kubectl, "-n", "istio-system", "logs", tunnel, "--since=90s")
        return [line for line in logs.splitlines() if f'dst.workload="{server}"' in line
                and 'direction="inbound"' in line]

    def deny(client, source):
        # Require a policy rejection for the same source seen by the destination.
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            try:
                require_blocked(kubectl, client, address, 8080)
            except RuntimeError as error:
                if not any(line.endswith("unexpected response from blocked destination")
                           for line in str(error).splitlines()):
                    raise
            else:
                if any(source in line and "policy rejection" in line for line in inbound()):
                    return
            time.sleep(1)
        raise AssertionError(f"No inbound policy rejection for {client} to {server}")

    # The Flannel client can be masqueraded at the overlay boundary. Establish
    # its observed address before sending any meshed requests to this fresh Pod.
    allow("legacy")
    deadline = time.monotonic() + 30
    while True:
        sources = {ipaddress.ip_address(match[1]) for line in inbound()
                   if f"dst.addr={address}:8080 " in line and "src.identity=" not in line
                   and "error=" not in line and re.search(r"bytes_recv=[1-9]", line)
                   and (match := re.search(r"src\.addr=([0-9.]+):", line))}
        if sources or time.monotonic() >= deadline:
            break
        time.sleep(1)
    if len(sources) != 1:
        raise AssertionError(f"Expected a unique plaintext control source, saw {sources}")
    observed = sources.pop()
    print(f"Plaintext control {plain_ip} arrived as {observed} at {server}", flush=True)
    for client in ("mesh-client", "mesh-other"):
        allow(client)
    selector = {"matchLabels": {"fixture": server}}
    apply(kubectl, {
        "apiVersion": "security.istio.io/v1", "kind": "PeerAuthentication",
        "metadata": {"name": server}, "spec": {"selector": selector, "mtls": {"mode": "STRICT"}},
    })
    deny("legacy", f"src.addr={observed}:")
    allow("mesh-other")
    apply(kubectl, {
        "apiVersion": "security.istio.io/v1", "kind": "AuthorizationPolicy",
        "metadata": {"name": server},
        "spec": {"selector": selector, "action": "ALLOW", "rules": [{
            "from": [{"source": {"principals": ["cluster.local/ns/default/sa/mesh-client"]}}],
            "to": [{"operation": {"ports": ["8080"]}}],
        }]},
    })
    deny("mesh-other", 'src.identity="spiffe://cluster.local/ns/default/sa/mesh-other"')
    allow("mesh-client")
    allow(server, "mesh-client.default.svc.cluster.local", 80)
    print(f"{stage}: ambient Multus, strict mTLS, identity allow and rejection, Service DNS passed", flush=True)
    run(*kubectl, "delete", "pod/" + server, "--wait=true", "--timeout=90s")


def require_trial_context(kubectl):
    try:
        context = kubectl[kubectl.index("--context") + 1]
        config = kubectl[kubectl.index("--kubeconfig") + 1]
    except (ValueError, IndexError):
        raise AssertionError("Delegate trial requires its disposable Kind context and kubeconfig") from None
    if context != "kind-" + CLUSTER or not Path(config).is_absolute():
        raise AssertionError("Delegate trial requires its disposable Kind context and kubeconfig")


def worker_daemon(kubectl, namespace, name, selector, *, restart=False):
    """Restart at most one owner-bound DaemonSet Pod in this disposable worker."""
    require_trial_context(kubectl)
    daemon = json.loads(run(*kubectl, "-n", namespace, "get", "ds/" + name, "-o", "json"))

    def current():
        pods = json.loads(run(*kubectl, "-n", namespace, "get", "pods", "-l", selector,
                              "--field-selector", "spec.nodeName=" + WORKER, "-o", "json"))["items"]
        active = [pod for pod in pods if not pod["metadata"].get("deletionTimestamp")]
        if (len(active) != 1 or active[0]["spec"].get("nodeName") != WORKER
                or not any(ref.get("kind") == "DaemonSet" and ref.get("controller") is True
                           and ref.get("uid") == daemon["metadata"]["uid"]
                           for ref in active[0]["metadata"].get("ownerReferences", []))
                or not any(row.get("type") == "Ready" and row.get("status") == "True"
                           for row in active[0].get("status", {}).get("conditions", []))):
            raise AssertionError(f"Expected one owner-bound {name} Pod on the trial worker")
        return active[0]

    pod = current()
    if restart:
        old_uid = pod["metadata"]["uid"]
        run(*kubectl, "-n", namespace, "delete", "pod/" + pod["metadata"]["name"],
            "--wait=true", "--timeout=90s")
        deadline = time.monotonic() + 180
        while True:
            try:
                pod = current()
                if pod["metadata"]["uid"] != old_uid:
                    break
            except AssertionError:
                if time.monotonic() >= deadline:
                    raise
            if time.monotonic() >= deadline:
                raise AssertionError(f"{name} did not replace its trial worker Pod")
            time.sleep(1)
        run(*kubectl, "-n", namespace, "rollout", "status", "ds/" + name, "--timeout=180s")
    return pod["metadata"]["name"]


def multus_delegate(node):
    paths = sorted(path for path in run("docker", "exec", node, "find", "/etc/cni/net.d",
                                       "-maxdepth", "1", "-type", "f").splitlines()
                   if path.endswith((".conf", ".conflist")))
    if not paths:
        raise AssertionError("The disposable node has no primary CNI configuration")
    primary = json.loads(run("docker", "exec", node, "cat", paths[0]))
    plugins = primary.get("plugins", [primary])
    if not plugins or plugins[0].get("type") != "multus-shim":
        raise AssertionError("The trial runtime's first configuration must remain Multus")
    delegate = plugins[0].get("clusterNetwork", "")
    if not delegate.startswith("/host/etc/cni/net.d/") or Path(delegate).name not in {Path(path).name for path in paths}:
        raise AssertionError("Multus does not reference a current host CNI delegate")
    return json.loads(run("docker", "exec", node, "cat", "/etc/cni/net.d/" + Path(delegate).name))


def wait_worker_delegate(expected):
    deadline = time.monotonic() + 60
    while True:
        try:
            delegate = multus_delegate(WORKER)
            if any(plugin.get("type") == expected for plugin in delegate.get("plugins", [delegate])):
                return delegate
            raise AssertionError(f"Multus did not select {expected} on the trial worker")
        except (AssertionError, json.JSONDecodeError, RuntimeError):
            # The shim can disappear or be partially written during regeneration.
            # Keep the final read error and never retry the traffic probes.
            if time.monotonic() >= deadline:
                raise
        time.sleep(1)


def retire_trial_cilium_config(kubectl, expected):
    """Retire only the exact captured Cilium file, inside the disposable Kind node."""
    require_trial_context(kubectl)
    payload = json.loads(expected)
    plugins = payload.get("plugins", [])
    if (payload.get("name") != "cilium" or len(plugins) != 1
            or plugins[0].get("type") != "cilium-cni"):
        raise AssertionError("Rollback refused an unexpected generated Cilium configuration")
    path = "/etc/cni/net.d/05-cilium.conflist"
    digest = hashlib.sha256(expected.encode()).hexdigest()
    # The writer has already returned to customConf=true. Test exact bytes again
    # inside the node immediately before retiring the one owned fixture file.
    run("docker", "exec", WORKER, "bash", "-euc",
        'test "$(sha256sum "$1" | cut -d " " -f 1)" = "$2"\n'
        'test ! -e "$3"\n'
        'mv -- "$1" "$3"', "trial-cni-retire", path, digest,
        "/var/tmp/05-cilium.no-reboot-trial-backup")


def wait_control_service(kubectl, worker_ip):
    # The Service is new. Wait for endpoints and kube-proxy before measuring
    # continuity. Once the monitor starts every single sample must pass.
    run(*kubectl, "wait", "endpoints/hot-control", "--for=create",
        "--for=jsonpath={.subsets[0].addresses[0].ip}=" + str(worker_ip), "--timeout=30s")
    deadline = time.monotonic() + 30
    while True:
        try:
            probe(kubectl, "legacy", "hot-control.default.svc.cluster.local", 443)
            return
        except RuntimeError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(1)


def qualify_no_reboot_delegate(kubectl, flannel_ip, worker_ip):
    """Exercise live delegate re-selection and rollback only inside Kind."""
    require_trial_context(kubectl)
    before_node = run("docker", "inspect", "--format", "{{.Id}} {{.State.StartedAt}}", WORKER)
    run("docker", "exec", WORKER, "test", "!", "-e", "/etc/cni/net.d/05-cilium.conflist")
    original_delegate = wait_worker_delegate("flannel")
    source_name = original_delegate["name"]
    disposable_ip = endpoint(kubectl, "hot-delete", WORKER, attachment=True)
    lease = f"/var/lib/cni/networks/{source_name}/{disposable_ip}"
    run("docker", "exec", WORKER, "test", "-f", lease)
    ambient_endpoint(kubectl, "hot-steady", WORKER)

    def identities():
        state = {}
        for name in ("legacy", "worker", "hot-steady"):
            pod = json.loads(run(*kubectl, "get", "pod/" + name, "-o", "json"))
            if (pod["metadata"].get("deletionTimestamp") or not any(
                    row.get("type") == "Ready" and row.get("status") == "True"
                    for row in pod["status"].get("conditions", []))):
                raise AssertionError(f"Existing Flannel control {name} is not Ready")
            state[name] = (pod["metadata"]["uid"], pod["status"]["podIP"], [
                (row["name"], row["containerID"], row["restartCount"])
                for row in pod["status"]["containerStatuses"]])
        return state

    before_pods = identities()
    run(*kubectl, "expose", "pod/worker", "--name=hot-control", "--port=443", "--target-port=8080")
    wait_control_service(kubectl, worker_ip)
    with continuous_controls(kubectl, flannel_ip, worker_ip, names=("legacy", "worker"),
                             service="hot-control.default.svc.cluster.local"):
        run(*kubectl, "label", "node", WORKER, SELECTOR + "=true")
        worker_daemon(kubectl, "kube-system", "cilium", "k8s-app=cilium", restart=True)
        path = "/etc/cni/net.d/05-cilium.conflist"
        deadline = time.monotonic() + 60
        while True:
            try:
                generated = run("docker", "exec", WORKER, "cat", path)
                break
            except RuntimeError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(1)
        # Discovery is performed at daemon start, not when a new filename appears.
        wait_worker_delegate("flannel")
        worker_daemon(kubectl, "kube-system", "kube-multus-ds", "app=multus", restart=True)
        wait_worker_delegate("cilium-cni")
        worker_daemon(kubectl, "istio-system", "istio-cni-node", "k8s-app=istio-cni-node", restart=True)
        check_primary_chain(["multus-shim", "istio-cni"], node=WORKER)
        migrated = endpoint(kubectl, "hot-migrated", WORKER, attachment=True)
        if migrated not in ipaddress.ip_network("10.245.0.0/16"):
            raise AssertionError("Hot delegate transition did not allocate from Cilium")
        wait_trial_endpoint(kubectl, "hot-migrated")
        # Exercise the real default route on a fresh sandbox. HTTP alone can
        # succeed when a smaller stale tunnel has silently capped UDP payloads.
        run(*kubectl, "exec", "hot-migrated", "--", "/usr/bin/python3", "-c", """
import socket
import sys

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
    sock.setsockopt(socket.IPPROTO_IP, 10, 2)  # Linux IP_MTU_DISCOVER, IP_PMTUDISC_DO
    sock.connect((sys.argv[1], 19089))
    mtu = sock.getsockopt(socket.IPPROTO_IP, 14)  # Linux IP_MTU
    if mtu != 1450 or sock.send(bytes(1350)) != 1350:
        raise RuntimeError(f"Unexpected Cilium IPv4 route MTU {mtu}")
""", str(flannel_ip))
        for source, destination in (("worker", migrated), ("hot-migrated", worker_ip),
                                    ("legacy", migrated), ("hot-migrated", flannel_ip)):
            probe(kubectl, source, destination, 8080)
        probe(kubectl, "hot-migrated", "hot-control.default.svc.cluster.local", 443)
        verify_ambient_worker(kubectl, "hot-migrated", flannel_ip, "10.245.0.0/16", managed=True)
        run(*kubectl, "wait", "ciliumendpoint/mesh-hot-migrated", "--for=delete", "--timeout=60s")
        if identities() != before_pods:
            raise AssertionError("Hot transition replaced or restarted an existing Flannel control")
        # DEL must use the old cached Flannel delegate after the new default wins.
        run(*kubectl, "delete", "pod/hot-delete", "--wait=true", "--timeout=90s")
        deadline = time.monotonic() + 60
        while True:
            try:
                run("docker", "exec", WORKER, "test", "!", "-e", lease)
                break
            except RuntimeError:
                if time.monotonic() >= deadline:
                    raise AssertionError("Old Flannel lease survived deletion after the delegate switch") from None
                time.sleep(1)
        run(*kubectl, "delete", "pod/hot-migrated", "--wait=true", "--timeout=90s")
        run(*kubectl, "wait", "ciliumendpoint/hot-migrated", "--for=delete", "--timeout=60s")
        run(*kubectl, "label", "node", WORKER, SELECTOR + "-")
        agent = worker_daemon(kubectl, "kube-system", "cilium", "k8s-app=cilium", restart=True)
        if run(*kubectl, "-n", "kube-system", "exec", agent, "-c", "cilium-agent", "--",
               "cat", "/tmp/cilium/config-map/custom-cni-conf").strip() != "true":
            raise AssertionError("Cilium primary writer did not return to secondary mode")
        retire_trial_cilium_config(kubectl, generated)
        worker_daemon(kubectl, "kube-system", "kube-multus-ds", "app=multus", restart=True)
        if wait_worker_delegate("flannel") != original_delegate:
            raise AssertionError("Rollback changed the original Flannel delegate")
        worker_daemon(kubectl, "istio-system", "istio-cni-node", "k8s-app=istio-cni-node", restart=True)
        check_primary_chain(["multus-shim", "istio-cni"], node=WORKER)
        restored = endpoint(kubectl, "hot-restored", WORKER, attachment=True)
        if restored not in ipaddress.ip_network("10.244.0.0/16"):
            raise AssertionError("Hot rollback did not restore Flannel allocation")
        probe(kubectl, "legacy", restored, 8080)
        probe(kubectl, "hot-restored", "hot-control.default.svc.cluster.local", 443)
        verify_ambient_worker(kubectl, "hot-restored", flannel_ip, "10.244.0.0/16")
        if identities() != before_pods or run(
                "docker", "inspect", "--format", "{{.Id}} {{.State.StartedAt}}", WORKER) != before_node:
            raise AssertionError("No-reboot round trip changed the worker start or existing Flannel controls")
        run("docker", "exec", WORKER, "test", "!", "-e", path)
    run(*kubectl, "delete", "pod/hot-restored", "pod/hot-steady", "service/hot-control", "--wait=true", "--timeout=90s")
    print("Passed no-reboot primary delegate round trip, old Flannel identities, lease cleanup, Multus and ambient policy", flush=True)


def qualify(kubectl, chart, flannel):
    run(*kubectl, "apply", "-f", str(flannel))
    run(*kubectl, "-n", "kube-flannel", "rollout", "status", "ds/kube-flannel-ds", "--timeout=180s")
    run(*kubectl, "wait", "--for=condition=Ready", "nodes", "--all", "--timeout=180s")
    flannel_ip = endpoint(kubectl, "legacy", CONTROL)
    install_multus(kubectl)
    wait_for_multus_default(WORKER)
    worker_ip = endpoint(kubectl, "worker", WORKER, attachment=True)
    probe(kubectl, "legacy", worker_ip, 8080)

    install_ambient(kubectl, chart.parent)
    check_primary_chain(["multus-shim", "istio-cni"])
    for client in ("mesh-client", "mesh-other"):
        ambient_endpoint(kubectl, client, CONTROL)
    run(*kubectl, "expose", "pod/mesh-client", "--port=80", "--target-port=8080")
    run(*kubectl, "label", "nodes", CONTROL, WORKER, COEXISTENCE_SELECTOR + "=enabled")
    install_cilium(kubectl, chart)
    run(*kubectl, "wait", "--for=condition=Established", "crd/ciliumnodeconfigs.cilium.io", "--timeout=30s")
    migration = ROOT / "clusters/homelab/platform/cilium/node-migration.yaml"
    config = json.loads(run("yq", "-o=json", ".", str(migration)))
    if config["spec"]["nodeSelector"] != {"matchLabels": {SELECTOR: "true"}}:
        raise AssertionError("Unexpected primary network node selector")
    apply(kubectl, config)
    qualify_no_reboot_delegate(kubectl, flannel_ip, worker_ip)
    run(*kubectl, "delete", "pod/worker", "--wait=true", "--timeout=90s")
    run(*kubectl, "label", "node", WORKER, SELECTOR + "=true")
    run(*kubectl, "-n", "kube-system", "delete", "pod", "-l", "k8s-app=cilium",
        "--field-selector", "spec.nodeName=" + WORKER, "--wait=true", "--timeout=90s")
    deadline = time.monotonic() + 180
    while subprocess.run(("docker", "exec", WORKER, "test", "-s", "/etc/cni/net.d/05-cilium.conflist"),
                         timeout=10).returncode != 0:
        if time.monotonic() >= deadline:
            raise RuntimeError("Cilium never installed the worker CNI configuration")
        time.sleep(2)
    run("docker", "restart", WORKER, timeout=120)
    run(*kubectl, "wait", "--for=condition=Ready", "node/" + WORKER, "--timeout=180s")
    run(*kubectl, "-n", "kube-system", "rollout", "status", "ds/cilium", "--timeout=240s")
    cilium_ip = endpoint(kubectl, "migrated", WORKER, attachment=True)
    if flannel_ip not in ipaddress.ip_network("10.244.0.0/16") or cilium_ip not in ipaddress.ip_network("10.245.0.0/16"):
        raise AssertionError(f"Expected one pod on each overlay, found {flannel_ip} and {cilium_ip}")
    wait_trial_endpoint(kubectl, "migrated")
    run(*kubectl, "expose", "pod/legacy", "--port=80", "--target-port=8080")
    probe(kubectl, "legacy", cilium_ip, 8080)
    probe(kubectl, "migrated", flannel_ip, 8080)
    probe(kubectl, "migrated", "legacy.default.svc.cluster.local", 80)
    print("Passed mixed-overlay pod traffic, DNS-backed Service access and Multus attachments", flush=True)

    verify_ambient_worker(kubectl, "migrated", flannel_ip, "10.245.0.0/16", managed=True)
    run(*kubectl, "delete", "pod/migrated", "--wait=true", "--timeout=90s")
    run(*kubectl, "label", "node", WORKER, SELECTOR + "-")
    primary_config = "/etc/cni/net.d/05-cilium.conflist"
    payload = json.loads(run("docker", "exec", WORKER, "cat", primary_config))
    if not any(plugin.get("type") == "cilium-cni" for plugin in payload.get("plugins", [])):
        raise AssertionError("Rollback refused to move an unexpected CNI file")
    run("docker", "exec", WORKER, "mv", primary_config, "/var/tmp/05-cilium.cutover-backup")
    run("docker", "restart", WORKER, timeout=120)
    run(*kubectl, "wait", "--for=condition=Ready", "node/" + WORKER, "--timeout=180s")
    run(*kubectl, "-n", "kube-system", "rollout", "status", "ds/kube-multus-ds", "--timeout=180s")
    run(*kubectl, "-n", "kube-flannel", "rollout", "status", "ds/kube-flannel-ds", "--timeout=180s")
    # CoreDNS may have been recreated on the trial overlay during the worker
    # restart. Reattach those DNS endpoints to the restored primary network.
    run(*kubectl, "-n", "kube-system", "rollout", "restart", "deployment/coredns")
    run(*kubectl, "-n", "kube-system", "rollout", "status", "deployment/coredns", "--timeout=180s")
    dns = json.loads(run(*kubectl, "-n", "kube-system", "get", "pods", "-l", "k8s-app=kube-dns", "-o", "json"))
    addresses = [pod["status"]["podIP"] for pod in dns["items"] if not pod["metadata"].get("deletionTimestamp")]
    flannel_pool = ipaddress.ip_network("10.244.0.0/16")
    if not addresses or any(ipaddress.ip_address(address) not in flannel_pool for address in addresses):
        raise AssertionError("CoreDNS endpoints did not return to Flannel after rollback")
    restored = endpoint(kubectl, "restored", WORKER, attachment=True)
    if restored not in flannel_pool:
        raise AssertionError(f"Restored Pod did not receive a Flannel address: {restored}")
    probe(kubectl, "legacy", restored, 8080)
    probe(kubectl, "restored", flannel_ip, 8080)
    probe(kubectl, "restored", "legacy.default.svc.cluster.local", 80)
    verify_ambient_worker(kubectl, "restored", flannel_ip, flannel_pool)
    print("Passed rollback to Flannel with Multus and restored connectivity", flush=True)


def verify_remote_node_roles(kubectl):
    """Check the identity of each tunnel peer, not just its Kubernetes labels."""
    for local, remote in ((WORKER, CONTROL), (CONTROL, WORKER)):
        pods = json.loads(run(*kubectl, "-n", "kube-system", "get", "pods", "-l", "k8s-app=cilium",
                              "--field-selector", f"spec.nodeName={local}", "-o", "json"))
        pod, = pods["items"]
        agent = (*kubectl, "-n", "kube-system", "exec", pod["metadata"]["name"], "-c", "cilium-agent",
                 "--", "cilium-dbg")
        node = json.loads(run(*kubectl, "get", "ciliumnode", remote, "-o", "json"))
        address, = [a["ip"] for a in node["spec"]["addresses"] if a["type"] == "CiliumInternalIP"]
        end = time.monotonic() + 90
        while time.monotonic() < end:
            entries = run(*agent, "bpf", "ipcache", "list").splitlines()
            rows = [row for row in entries if row.startswith(f"{address}/32 ")]
            if len(rows) == 1 and (match := re.search(r"\bidentity=(\d+)\b", rows[0])):
                labels = run(*agent, "identity", "get", match[1]).split()
                has_role = any(label.rstrip("=") == "node:node-role.kubernetes.io/control-plane" for label in labels)
                if "reserved:remote-node" in labels and has_role == (remote == CONTROL):
                    break
            time.sleep(2)
        else:
            raise AssertionError(f"Incorrect Cilium tunnel identity for {remote} on {local}")


def workload_default_deny_policy():
    policy = json.loads(run("yq", "-o=json", ".", str(CILIUM_DIR / "workload-policy" / "workload-default-deny.yaml")))
    if policy != {
        "apiVersion": "cilium.io/v2", "kind": "CiliumClusterwideNetworkPolicy",
        "metadata": {"name": "workload-default-deny"},
        "spec": {
            "endpointSelector": {"matchExpressions": [
                {"key": "k8s:io.kubernetes.pod.namespace", "operator": "Exists"},
            ]},
            "enableDefaultDeny": {"ingress": True, "egress": True},
            "ingress": [{"fromEntities": ["none"]}],
            "egress": [{"toEntities": ["none"]}],
        },
    }:
        raise ValueError("Expected an additive default-deny boundary only for Kubernetes Pod identities")
    return policy


def wait_for_fixture_denial(kubectl, source, address, port):
    deadline = time.monotonic() + 60
    while True:
        result = subprocess.run((*kubectl, "exec", source, "--", "/usr/bin/python3", "-c",
                                 "import socket,sys\n"
                                 "try: socket.create_connection((sys.argv[1],int(sys.argv[2])),timeout=2).close()\n"
                                 "except TimeoutError: sys.exit(7)",
                                 str(address), str(port)), capture_output=True, text=True, timeout=15)
        if result.returncode == 7:
            return
        if result.returncode or time.monotonic() >= deadline:
            raise RuntimeError(f"Policy denial not observed for {source} -> {address}:{port}: {result.stderr}")
        time.sleep(1)


def wait_for_fixture_response(kubectl, source, address, port):
    deadline = time.monotonic() + 60
    while True:
        try:
            probe(kubectl, source, address, port)
            return
        except RuntimeError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(1)


def qualify_egress(kubectl, chart):
    baseline = workload_default_deny_policy()
    run(*kubectl, "label", "nodes", CONTROL, WORKER, COEXISTENCE_SELECTOR + "=enabled")
    # Exercise the reviewed role filter with real enforcement on the disposable cluster.
    install_cilium(kubectl, chart, "-f", str(CILIUM_DIR / "values-policy-audit.yaml"),
                   "-f", str(CILIUM_DIR / "values-policy-enforcement.yaml"),
                   "--set", "cni.customConf=false")
    run(*kubectl, "wait", "--for=condition=Ready", "nodes", "--all", "--timeout=180s")
    verify_remote_node_roles(kubectl)
    endpoint(kubectl, "source", WORKER)
    allowed = endpoint(kubectl, "allowed", CONTROL, ports=(8080, 8081))
    blocked = endpoint(kubectl, "blocked", CONTROL)
    for target in (allowed, blocked):
        probe(kubectl, "source", target, 8080)
    probe(kubectl, "source", allowed, 8081)

    # Apply the complete staged manifest, with its production selector unchanged.
    apply(kubectl, baseline)
    for target in (allowed, blocked):
        wait_for_fixture_denial(kubectl, "source", target, 8080)

    def tcp(port):
        return {"ports": [{"port": str(port), "protocol": "TCP"}]}

    apply(kubectl, {
        "apiVersion": "cilium.io/v2", "kind": "CiliumNetworkPolicy",
        "metadata": {"name": "fixture-egress"},
        "spec": {
            "endpointSelector": {"matchLabels": {"fixture": "source"}},
            "egress": [
                {"toEndpoints": [{"matchLabels": {"fixture": "allowed"}}], "toPorts": [tcp(8080), tcp(8081)]},
                {"toEndpoints": [{"matchLabels": {"fixture": "late-job"}}], "toPorts": [tcp(8080)]},
            ],
        },
    })
    for target in ("allowed", "blocked"):
        apply(kubectl, {
            "apiVersion": "cilium.io/v2", "kind": "CiliumNetworkPolicy",
            "metadata": {"name": f"fixture-ingress-{target}"},
            "spec": {
                "endpointSelector": {"matchLabels": {"fixture": target}},
                "ingress": [{"fromEndpoints": [{"matchLabels": {"fixture": peer}}
                                               for peer in (("source", "late-job") if target == "allowed"
                                                            else ("source",))],
                             "toPorts": [tcp(8080)]}],
            },
        })
    wait_for_fixture_response(kubectl, "source", allowed, 8080)
    # The source has egress permission to 8081. The destination lacks ingress permission.
    wait_for_fixture_denial(kubectl, "source", allowed, 8081)
    # The blocked peer has ingress permission. The source lacks egress permission to that peer.
    wait_for_fixture_denial(kubectl, "source", blocked, 8080)

    apply(kubectl, {
        "apiVersion": "batch/v1", "kind": "Job",
        "metadata": {"name": "late-job"},
        "spec": {"activeDeadlineSeconds": 240, "backoffLimit": 0, "template": {
            "metadata": {"labels": {"fixture": "late-job"}},
            "spec": {
                "nodeName": CONTROL, "restartPolicy": "Never", "automountServiceAccountToken": False,
                "containers": [{
                    "name": "http", "image": PYTHON, "command": ["/usr/bin/python3", "-m", "http.server", "8080"],
                    "readinessProbe": {"httpGet": {"port": 8080, "path": "/"}},
                }],
            },
        }},
    })
    run(*kubectl, "wait", "job/late-job", "--for=jsonpath={.status.active}=1", "--timeout=180s")
    pods = json.loads(run(*kubectl, "get", "pods", "-l", "batch.kubernetes.io/job-name=late-job", "-o", "json"))
    job_pod, = pods["items"]
    job_name = job_pod["metadata"]["name"]
    run(*kubectl, "wait", f"pod/{job_name}", "--for=condition=Ready", "--timeout=180s")
    job_ip = run(*kubectl, "get", f"pod/{job_name}", "-o", "jsonpath={.status.podIP}").strip()
    wait_for_fixture_denial(kubectl, "source", job_ip, 8080)
    wait_for_fixture_denial(kubectl, job_name, allowed, 8080)
    run(*kubectl, "get", "--raw=/readyz", timeout=15)
    verify_remote_node_roles(kubectl)

    # Remove only the cluster-wide policy. The Job still has no workload-specific allowlist.
    run(*kubectl, "delete", "ciliumclusterwidenetworkpolicy/workload-default-deny", "--timeout=60s")
    wait_for_fixture_response(kubectl, "source", job_ip, 8080)
    wait_for_fixture_response(kubectl, job_name, allowed, 8080)
    print("Passed Cilium workload default deny, additive ingress and egress grants, and Job rollback", flush=True)
    qualify_steady_agentbox(kubectl)


def qualify_steady_agentbox(kubectl):
    """Test the operator policy with managed DNS after the mixed-overlay trial."""
    pilot = (*kubectl, "-n", PILOT)
    run(*kubectl, "create", "namespace", PILOT)
    run(*pilot, "create", "serviceaccount", "agentbox-runtime")
    target = endpoint(kubectl, "unlisted-peer", WORKER)
    dns = run(*kubectl, "-n", "kube-system", "get", "service/kube-dns",
              "-o", "jsonpath={.spec.clusterIP}").strip()
    api = run(*kubectl, "-n", "default", "get", "service/kubernetes",
              "-o", "jsonpath={.spec.clusterIP}").strip()

    def wait_for_dns(name):
        deadline = time.monotonic() + 60
        while True:
            try:
                run(*pilot, "exec", name, "--", "/usr/bin/python3", "-c",
                    "import socket,sys; "
                    "assert socket.gethostbyname('kubernetes.default.svc.cluster.local.') == sys.argv[1]; "
                    "socket.create_connection((sys.argv[2],53),timeout=3).close()", api, dns, timeout=15)
                return
            except RuntimeError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(1)

    for name in ("runtime", "other"):
        pod = pilot_probe(name, PILOT)
        del pod["metadata"]["annotations"]
        pod["metadata"]["labels"] = {
            "app.kubernetes.io/managed-by": "agentbox-provider-k8s",
            "agentbox.dev/instance": ("653a2b45-8c26-4c73-a1d9-4360afff5b86" if name == "runtime" else "other"),
        }
        apply(pilot, pod)
        run(*pilot, "wait", f"pod/{name}", "--for=condition=Ready", "--timeout=150s")
        wait_for_fixture_response(pilot, name, target, 8080)
    run(*kubectl, "-n", "kube-system", "rollout", "status", "deployment/coredns", "--timeout=150s")
    for name in ("runtime", "other"):
        wait_for_dns(name)
    policies = json.loads(run("yq", "eval-all", "-o=json",
                              '. as $doc ireduce ([]; . + [$doc]) | map(select(.kind == "CiliumNetworkPolicy"))',
                              str(CILIUM_DIR / "agentbox-isolation.yaml")))
    if {item["metadata"]["name"] for item in policies} != {"agentbox-isolation", "agentbox-runtime-egress"}:
        raise AssertionError("Missing operator AgentBox isolation or runtime policy")
    for policy in policies:
        apply(pilot, policy)
    for name in ("runtime", "other"):
        wait_for_fixture_denial(pilot, name, target, 8080)
    wait_for_dns("runtime")
    wait_for_fixture_denial(pilot, "other", dns, 53)
    require_dns_blocked(pilot, "other")
    wait_for_dns("runtime")
    print("Passed operator AgentBox DNS identity and unlisted peer denials", flush=True)


def report_cilium_working_set():
    required = {(node, name) for node in (CONTROL, WORKER)
                for name in ("cilium-agent", "cilium-envoy")}
    recorded = set()
    deadline = time.monotonic() + 30
    while required - recorded and time.monotonic() < deadline:
        for node in (CONTROL, WORKER):
            sample = json.loads(run("docker", "exec", node, "crictl", "stats", "-o", "json"))
            for entry in sample["stats"]:
                attributes = entry["attributes"]
                name = attributes["metadata"]["name"]
                pod = attributes.get("labels", {}).get("io.kubernetes.pod.name", "")
                key = node, name
                if not pod.startswith("cilium-") or key not in required or key in recorded:
                    continue
                memory = entry.get("memory") or {}
                size = (memory.get("workingSetBytes") or {}).get("value")
                if size is not None:
                    print(f"{node} {pod} {name}: {int(size) // (1024 * 1024)} MiB working set",
                          flush=True)
                    recorded.add(key)
        if required - recorded:
            time.sleep(2)
    for node, name in sorted(required - recorded):
        print(f"{node} {name}: working-set sample unavailable", flush=True)


PILOT = "agentbox-pilot-a"
PILOT_B = "agentbox-pilot-b"
POLICY_TRIAL = "agentbox-policy-trial"
CILIUM_DIR = ROOT / "clusters/homelab/platform/cilium"
AGENTBOX_FIXTURES = ROOT / "clusters/homelab/platform/cilium/fixtures/agentbox"


def verify_agentbox_policy_fixture():
    def policy_specs(path):
        documents = json.loads(run("yq", "eval-all", "-o=json",
                                   ". as $doc ireduce ([]; . + [$doc])", str(path)))
        return {item["metadata"]["name"]: item["spec"] for item in documents
                if item.get("kind") == "CiliumNetworkPolicy"}

    pilot = policy_specs(AGENTBOX_FIXTURES / "agentbox-isolation.yaml")
    trial = policy_specs(AGENTBOX_FIXTURES / "agentbox-policy-trial.yaml")
    if pilot.get("agentbox-isolation") != trial.get("agentbox-policy-trial-default-deny"):
        raise AssertionError("policy trial default deny differs from the historical pilot fixture")
    if pilot.get("agentbox-runtime-egress") != trial.get("agentbox-policy-trial-runtime-egress"):
        raise AssertionError("policy trial runtime allowlist differs from the historical pilot fixture")
    client = trial.get("agentbox-policy-trial-client-dns", {})
    if (client.get("endpointSelector") != {"matchLabels": {
            "io.cilium.k8s.policy.serviceaccount": "agentbox-client"}}
            or client.get("egress") != pilot["agentbox-runtime-egress"]["egress"][:1]):
        raise AssertionError("DNS-only identity fixture differs from the runtime DNS grant")


ISTIO_CHARTS = {
    "base": "4b3069a8f68224a385725fb9c64b47282ff62eefdd306229258000f6f04fceb6",
    "istiod": "560adf601edaf0682a8126a6c54eafc2636878bf452a113d83f50b78230a1174",
    "cni": "fa60f8b5e80ee72c48ea72f2a0b63f9ed1b82fdffc57d1c59241bbbcba2b9f0a",
    "ztunnel": "6573f2645e87d5161ea5bc143c3ff9782dd392fd74b5f5e39326a05d81f174d1",
}


def install_ambient(kubectl, directory):
    run(*kubectl, "create", "namespace", "istio-system")
    stack = (ROOT / "IaC/homelab/us-west-2/apps/istio/stack.hcl").read_text()
    for name, digest in ISTIO_CHARTS.items():
        archive = directory / f"{name}.tgz"
        url = f"https://blob.istio.io/istio-release/charts/{name}-1.27.3.tgz"
        run("curl", "-fsSL", "--retry", "2", url, "-o", str(archive))
        if hashlib.sha256(archive.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Unexpected {name} chart hash")
        settings = []
        if name != "base":
            component = {"istiod": "pilot", "cni": "install-cni", "ztunnel": "ztunnel"}[name]
            image = re.search(rf'docker.io/istio/{component}:1\.27\.3-distroless@sha256:[0-9a-f]{{64}}', stack)
            if not image:
                raise ValueError(f"Missing reviewed {component} image")
            key = "pilot.image" if name == "istiod" else "image"
            settings.extend(["--set-string", f"{key}={image.group()}"])
        if name == "ztunnel":
            settings.extend(["--set-string", "env.IPV6_ENABLED=false"])
        render = run("helm", "template", name, str(archive), "-n", "istio-system",
                     "--skip-schema-validation", "-f", str(ROOT / "clusters/homelab/apps/istio/values.yaml"),
                     *settings)
        run(*kubectl, "-n", "istio-system", "apply", "--server-side", "-f", "-", input=render)
        if name == "base":
            run(*kubectl, "wait", "crd/authorizationpolicies.security.istio.io",
                "--for=condition=Established", "--timeout=60s")
        else:
            resource = {"istiod": "deploy/istiod", "cni": "ds/istio-cni-node", "ztunnel": "ds/ztunnel"}[name]
            run(*kubectl, "-n", "istio-system", "rollout", "status", resource, "--timeout=180s")


def check_primary_chain(expected, *, node=CONTROL):
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        runtime = json.loads(run("docker", "exec", node, "crictl", "info", timeout=10))
        for network in runtime.get("cniconfig", {}).get("Networks") or []:
            if network["IFName"] == "eth0":
                types = [plugin["Network"]["type"] for plugin in network["Config"]["Plugins"]]
                if types == expected:
                    print(f"Loaded primary CNI plugins: {types}", flush=True)
                    return
        time.sleep(1)
    raise RuntimeError(f"containerd did not load {expected}")


def pilot_probe(name, namespace, service_account="agentbox-runtime"):
    return {
        "apiVersion": "v1", "kind": "Pod",
        "metadata": {"namespace": namespace, "name": name,
                     "annotations": {"v1.multus-cni.io/default-network": "agentbox-primary"}},
        "spec": {
            "nodeName": CONTROL, "serviceAccountName": service_account,
            "automountServiceAccountToken": False,
            "dnsConfig": {"options": [
                {"name": "ndots", "value": "1"},
                {"name": "attempts", "value": "1"},
                {"name": "timeout", "value": "1"},
            ]},
            "containers": [{
                "name": "client", "image": PYTHON,
                "command": ["/usr/bin/python3", "-m", "http.server", "8080"],
                "securityContext": {"allowPrivilegeEscalation": False, "capabilities": {"drop": ["ALL"]}},
            }],
        },
    }


def start_pilot_probe(kubectl, name, service_account="agentbox-runtime", namespace=PILOT,
                      require_ambient=True, runtime_class=None):
    pod = pilot_probe(name, namespace, service_account)
    if runtime_class:
        pod["spec"]["runtimeClassName"] = runtime_class
    apply(kubectl, pod)
    pilot = (*kubectl, "-n", namespace)
    run(*pilot, "wait", f"pod/{name}", "--for=condition=Ready", "--timeout=150s")
    pod = json.loads(run(*pilot, "get", f"pod/{name}", "-o", "json"))
    if require_ambient and pod["metadata"]["annotations"].get("ambient.istio.io/redirection") != "enabled":
        raise AssertionError("pilot lacks ambient redirection")
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        endpoints = json.loads(run(*kubectl, "get", "ciliumendpoints", "-A", "-o", "json"))["items"]
        if any(item["metadata"]["namespace"] not in {PILOT, POLICY_TRIAL} for item in endpoints):
            raise AssertionError("Cilium attached to a non-pilot pod")
        matching = [item for item in endpoints if item["metadata"]["namespace"] == namespace and any(
            owner["uid"] == pod["metadata"]["uid"] for owner in item["metadata"].get("ownerReferences", []))]
        if len(matching) == 1 and matching[0].get("status", {}).get("state") == "ready":
            identity_labels = matching[0].get("status", {}).get("identity", {}).get("labels", [])
            expected_identity = f"k8s:io.cilium.k8s.policy.serviceaccount={service_account}"
            if expected_identity not in identity_labels:
                raise AssertionError(f"Cilium endpoint identity lacks {expected_identity}: {identity_labels}")
            break
        time.sleep(1)
    else:
        raise AssertionError("missing Ready Cilium endpoint for the pilot Pod UID")
    return pod["status"]["podIP"]


def denied_packets(kubectl, direction):
    # This trial has exactly one managed workload. Require an actual datapath
    # drop in addition to a failed exchange through the ambient proxy.
    metrics = run(*kubectl, "-n", "kube-system", "exec", "ds/cilium", "-c", "cilium-agent", "--",
                  "cilium-dbg", "bpf", "metrics", "list", "-o", "json")
    return sum(row["packets"] for row in json.loads(metrics)
               if row["direction"] == direction and row["reason"] == "Policy denied")


def require_blocked(kubectl, pod, address, port):
    run(*kubectl, "exec", pod, "--", "/usr/bin/python3", "-c",
        "import socket,sys\n"
        "try:\n"
        " with socket.create_connection((sys.argv[1],int(sys.argv[2])),timeout=3) as conn:\n"
        "  conn.sendall(b'GET / HTTP/1.0\\r\\nHost: fixture\\r\\n\\r\\n')\n"
        "  if conn.recv(1): sys.exit('unexpected response from blocked destination')\n"
        "except (TimeoutError, ConnectionResetError, BrokenPipeError): pass", str(address), str(port), timeout=20)


def require_dns_blocked(kubectl, pod):
    run(*kubectl, "exec", pod, "--", "/usr/bin/python3", "-c",
        "import socket,sys\n"
        "try:\n"
        " socket.gethostbyname('kubernetes.default.svc.cluster.local.')\n"
        " sys.exit('unexpected DNS response for the default ServiceAccount')\n"
        "except (socket.gaierror, TimeoutError): pass", timeout=20)


def public_tls_address(kubectl, pod):
    return run(*kubectl, "exec", pod, "--", "/usr/bin/python3", "-c",
               "import socket; print(socket.gethostbyname('example.com.'))", timeout=20).strip()


def require_public_tls(kubectl, pod):
    address = run(*kubectl, "exec", pod, "--", "/usr/bin/python3", "-c",
                  "import socket,ssl,sys\n"
                  "host='example.com'\n"
                  "address=socket.getaddrinfo(host+'.',443,family=socket.AF_INET,type=socket.SOCK_STREAM)[0][4][0]\n"
                  "context=ssl.create_default_context()\n"
                  "with socket.create_connection((address,443),timeout=8) as raw:\n"
                  " with context.wrap_socket(raw,server_hostname=host) as tls:\n"
                  "  tls.sendall(b'GET / HTTP/1.1\\r\\nHost: example.com\\r\\nConnection: close\\r\\n\\r\\n')\n"
                  "  status=tls.recv(512).split(b'\\r\\n',1)[0]\n"
                  "  if not status.startswith(b'HTTP/1.') or b' 200 ' not in status: sys.exit('unexpected HTTPS response')\n"
                  "print(address)", timeout=25).strip()
    if not ipaddress.ip_address(address).is_global:
        raise AssertionError(f"example.com resolved to a non-public address: {address}")
    return address


def require_policy_drop(kubectl, direction, request):
    before = denied_packets(kubectl, direction)
    request()
    if denied_packets(kubectl, direction) <= before:
        raise AssertionError(f"denied {direction} traffic did not produce a Cilium policy drop")


def read_maintenance_quota(kubectl, namespace):
    return json.loads(run(*kubectl, "-n", namespace, "get", "resourcequota/cilium-maintenance", "-o", "json",
                          timeout=15))


def verify_maintenance_holds(kubectl, quota_uids, *, running):
    for namespace, uid in quota_uids.items():
        client = (*kubectl, "-n", namespace)
        expected = "1" if running and namespace == PILOT else "0"
        run(*client, "wait", "resourcequota/cilium-maintenance", "--timeout=60s",
            "--for=jsonpath={.status.hard.pods}=0", "--for=jsonpath={.status.used.pods}=" + expected)
        quota = read_maintenance_quota(kubectl, namespace)
        if quota["metadata"]["uid"] != uid or quota["spec"]["hard"] != {"pods": "0"}:
            raise AssertionError(f"maintenance quota changed in {namespace}")
        if expected == "0":
            for resource in ("pods", "ciliumendpoints"):
                if run(*client, "get", resource, "-o", "name", timeout=15).strip():
                    run(*client, "wait", resource, "--all", "--for=delete", "--timeout=60s")
                if run(*client, "get", resource, "-o", "name", timeout=15).strip():
                    raise AssertionError(f"{resource} remain in {namespace}")
        # Exercise ResourceQuota independently of the pilot network admission hold.
        candidate = pilot_probe("quota-blocked", namespace, "default")
        del candidate["metadata"]["annotations"]
        result = subprocess.run((*kubectl, "create", "--dry-run=server", "-f", "-", "-o", "json"),
                                input=json.dumps(candidate), capture_output=True, text=True, timeout=30)
        diagnostic = result.stderr + result.stdout
        if result.returncode == 0 or "exceeded quota: cilium-maintenance" not in diagnostic:
            raise AssertionError(f"new Pod was not denied by cilium-maintenance in {namespace}: {diagnostic}")
        existing = run(*kubectl, "-n", namespace, "get", "pod/quota-blocked", "--ignore-not-found", "-o", "name",
                       timeout=15)
        if existing:
            raise AssertionError(f"server dry-run unexpectedly persisted a Pod in {namespace}")
        if read_maintenance_quota(kubectl, namespace)["status"]["used"]["pods"] != expected:
            raise AssertionError(f"dry run changed Pod usage in {namespace}")


def create_maintenance_holds(kubectl, pod_name="pilot"):
    original = json.loads(run(*kubectl, "-n", PILOT, "get", "pod/" + pod_name, "-o", "json", timeout=15))
    quota_uids = {}
    for namespace in (PILOT, PILOT_B):
        run(*kubectl, "-n", namespace, "create", "quota", "cilium-maintenance", "--hard=pods=0")
        quota = read_maintenance_quota(kubectl, namespace)
        if quota.get("spec", {}).get("hard", {}).get("pods") != "0":
            raise AssertionError(f"cilium-maintenance does not set pods=0 in {namespace}")
        quota_uids[namespace] = quota["metadata"]["uid"]

    pilot = json.loads(run(*kubectl, "-n", PILOT, "get", "pod/" + pod_name, "-o", "json", timeout=15))
    if (pilot["metadata"].get("uid") != original["metadata"].get("uid")
            or pilot["metadata"].get("deletionTimestamp")
            or not any(condition.get("type") == "Ready" and condition.get("status") == "True"
                       for condition in pilot.get("status", {}).get("conditions", []))):
        raise AssertionError("cilium-maintenance disrupted the already-running pilot Pod")
    verify_maintenance_holds(kubectl, quota_uids, running=True)
    return quota_uids


def release_maintenance_holds(kubectl, quota_uids):
    for namespace, uid in quota_uids.items():
        quota = read_maintenance_quota(kubectl, namespace)
        if quota["metadata"].get("uid") != uid:
            raise AssertionError(f"refusing to remove a different cilium-maintenance quota in {namespace}")
        run(*kubectl, "-n", namespace, "delete", "resourcequota/cilium-maintenance", "--wait=true",
            "--timeout=30s")
        existing = run(*kubectl, "-n", namespace, "get", "resourcequota/cilium-maintenance",
                       "--ignore-not-found", "-o", "name", timeout=15)
        if existing:
            raise AssertionError(f"cilium-maintenance quota remains in {namespace} after release")


def underlay_snapshot(kubectl):
    """Record CNI ownership and resources the secondary overlay must not replace."""
    state = {}
    for node in (CONTROL, WORKER):
        files = run("docker", "exec", node, "find", "/etc/cni/net.d", "-maxdepth", "1",
                    "-type", "f").splitlines()
        state[node] = {path: run("docker", "exec", node, "cat", path)
                       for path in sorted(files) if path.endswith((".conf", ".conflist"))}
        if not state[node] or any("cilium" in Path(path).name for path in state[node]):
            raise AssertionError(f"unexpected primary CNI files on {node}")
    for namespace, resource in (("kube-flannel", "ds/kube-flannel-ds"),
                                ("kube-system", "ds/kube-proxy"),
                                ("kube-system", "ds/kube-multus-ds")):
        obj = json.loads(run(*kubectl, "-n", namespace, "get", resource, "-o", "json"))
        state[resource] = {"uid": obj["metadata"]["uid"], "spec": obj["spec"]}
        status = obj.get("status", {})
        if status.get("desiredNumberScheduled") != 2 or status.get("numberReady") != 2:
            raise AssertionError(f"{resource} is not ready on both trial nodes")
    for name in ("local-control", "remote-control"):
        pod = json.loads(run(*kubectl, "get", "pod/" + name, "-o", "json"))
        state[name] = {"uid": pod["metadata"]["uid"], "ip": pod["status"]["podIP"]}
        if not any(item.get("type") == "Ready" and item.get("status") == "True"
                   for item in pod["status"].get("conditions", [])):
            raise AssertionError(f"{name} is not Ready")
    return state


@contextmanager
def continuous_controls(kubectl, local, remote, *, names=("local-control", "remote-control"),
                        service="remote-control.default.svc.cluster.local"):
    """Fail on any sampled loss of existing cross-node, Service or DNS traffic."""
    stop, started = threading.Event(), threading.Event()
    failures = []

    def monitor():
        try:
            while not stop.is_set():
                for source, address, port in ((names[0], remote, 8080),
                                              (names[1], local, 8080),
                                              (names[0], service, 443)):
                    if stop.is_set():
                        return
                    probe(kubectl, source, address, port)
                started.set()
                stop.wait(2)
        except Exception as error:
            failures.append(error)
            started.set()

    thread = threading.Thread(target=monitor, daemon=True)
    thread.start()
    try:
        if not started.wait(100) or failures:
            raise AssertionError(f"control monitor failed to start: {failures}")
        yield
    finally:
        stop.set()
        thread.join(35)
    if thread.is_alive() or failures:
        raise AssertionError(f"traffic interrupted during held transition: {failures}")


def inference_admission_probe():
    candidate = pilot_probe("admission-blocked", "ai", "agentbox-inference")
    candidate["metadata"]["labels"] = {"app.kubernetes.io/name": "agentbox-inference"}
    candidate["metadata"]["annotations"] = {"ambient.istio.io/dns-capture": "true"}
    candidate["spec"].pop("nodeName")
    candidate["spec"]["nodeSelector"] = {"kubernetes.io/hostname": "acer"}
    return candidate


def verify_inference_network(kubectl):
    candidate = inference_admission_probe()
    command = (*kubectl, "create", "--dry-run=server", "-f", "-")
    deadline = time.monotonic() + 45
    while True:
        result = subprocess.run(command, input=json.dumps(candidate), capture_output=True, text=True, timeout=30)
        if not result.returncode:
            break
        if time.monotonic() >= deadline:
            raise AssertionError("default-network inference remains blocked after release")
        time.sleep(1)
    for key in ("v1.multus-cni.io/default-network", "k8s.v1.cni.cncf.io/networks"):
        candidate = inference_admission_probe()
        candidate["metadata"]["annotations"][key] = "agentbox-primary"
        result = subprocess.run(command, input=json.dumps(candidate), capture_output=True, text=True, timeout=30)
        if not result.returncode or "agentbox-network-owner" not in result.stderr:
            raise AssertionError(f"network owner did not reject inference override {key}")


def verify_empty_hold(kubectl, quota_uids, admission_uid):
    verify_maintenance_holds(kubectl, quota_uids, running=False)
    endpoints = json.loads(run(*kubectl, "get", "ciliumendpoints", "-A", "-o", "json"))["items"]
    if endpoints:
        raise AssertionError("held transition requires zero CiliumEndpoints cluster-wide")
    policy = json.loads(run(*kubectl, "get", "validatingadmissionpolicy/agentbox-network-owner", "-o", "json"))
    if (policy["metadata"]["uid"] != admission_uid
            or policy["spec"]["validations"][-1] != {
                "expression": "false", "message": "AgentBox overlay maintenance hold"}):
        raise AssertionError("AgentBox admission hold changed")
    # Outside the quota namespaces, require the admission hold itself to reject
    # the default-network inference Pod. This catches an inert or missing policy binding.
    # Use a real ServiceAccount and satisfy the permanent owner rule. An
    # unrelated account or quota rejection cannot prove the temporary hold.
    candidate = inference_admission_probe()
    deadline = time.monotonic() + 45
    while True:
        result = subprocess.run((*kubectl, "create", "--dry-run=server", "-f", "-"),
                                input=json.dumps(candidate), capture_output=True, text=True, timeout=30)
        diagnostic = result.stderr + result.stdout
        if (result.returncode and "agentbox-network-owner" in diagnostic
                and "AgentBox overlay maintenance hold" in diagnostic):
            break
        if time.monotonic() >= deadline:
            raise AssertionError(f"AgentBox admission hold did not deny a new Pod: {diagnostic}")
        time.sleep(1)


def verify_transition_agents(kubectl, *, pilot, nodes=None):
    pods = json.loads(run(*kubectl, "-n", "kube-system", "get", "pods", "-l", "k8s-app=cilium",
                          "-o", "json"))["items"]
    active = [pod for pod in pods if not pod["metadata"].get("deletionTimestamp")]
    expected = set(nodes) if nodes is not None else ({CONTROL} if pilot else {CONTROL, WORKER})
    if {pod["spec"]["nodeName"] for pod in active} != expected or len(active) != len(expected):
        raise AssertionError("Cilium did not converge to the intended node scope")
    for pod in active:
        command = (*kubectl, "-n", "kube-system", "exec", pod["metadata"]["name"],
                   "-c", "cilium-agent", "--", "cilium-dbg")
        config = json.loads(run(*command, "config", "--all", "-o", "json"))
        if (config.get("policy-enforcement") != ("always" if pilot else "never")
                or config.get("RoutingMode") != ("native" if pilot else "tunnel")):
            raise AssertionError(f"agent did not load the intended transition config: {pod['metadata']['name']}")
        status = json.loads(run(*command, "status", "-o", "json"))
        if status.get("kube-proxy-replacement", {}).get("mode") != "False":
            raise AssertionError("Cilium unexpectedly replaced kube-proxy")
        chaining = status.get("cni-chaining", {}).get("mode", "none")
        if chaining != ("generic-veth" if pilot else "none"):
            raise AssertionError(f"unexpected effective CNI chaining mode: {chaining}")


def verify_envoy_scope(kubectl, nodes):
    pods = json.loads(run(*kubectl, "-n", "kube-system", "get", "pods", "-l", "k8s-app=cilium-envoy",
                          "-o", "json"))["items"]
    # Even terminating Pods must disappear before moving to the next node.
    if (len(pods) != len(nodes) or {pod["spec"]["nodeName"] for pod in pods} != set(nodes)
            or any(pod["metadata"].get("deletionTimestamp") for pod in pods)):
        raise AssertionError("Envoy did not converge to the intended node scope")


def wait_for_removed_node(kubectl, node):
    for label in ("k8s-app=cilium", "k8s-app=cilium-envoy"):
        names = run(*kubectl, "-n", "kube-system", "get", "pods", "-l", label,
                    "--field-selector", "spec.nodeName=" + node, "-o", "name").splitlines()
        if names:
            run(*kubectl, "-n", "kube-system", "wait", *names, "--for=delete", "--timeout=90s")


def qualify_held_transition(kubectl, chart, quota_uids, local, remote):
    """Upgrade the actual empty chained installation; never switch primary CNI.

    Upstream lists migration from chained Cilium as untested. This isolated
    exercise is a qualification gate, not evidence that a live chain is safe.
    Use the same render/apply path as Argo, including non-pruned resources.
    """
    run(*kubectl, "create", "namespace", "ai")
    run(*kubectl, "label", "namespace", "ai", "istio.io/dataplane-mode=ambient")
    run(*kubectl, "-n", "ai", "create", "serviceaccount", "agentbox-inference")
    documents = json.loads(run("yq", "eval-all", "-o=json", ". as $doc ireduce ([]; . + [$doc])",
                               str(CILIUM_DIR / "agentbox-network-owner.yaml")))
    policy = next(obj for obj in documents if obj.get("kind") == "ValidatingAdmissionPolicy")
    policy["spec"]["validations"].append({
        "expression": "false", "message": "AgentBox overlay maintenance hold"})
    for obj in documents:
        if obj:
            apply(kubectl, obj)
    admission_uid = json.loads(run(*kubectl, "get", "validatingadmissionpolicy/agentbox-network-owner",
                                   "-o", "json"))["metadata"]["uid"]
    verify_empty_hold(kubectl, quota_uids, admission_uid)
    verify_transition_agents(kubectl, pilot=True)
    original = underlay_snapshot(kubectl)
    with continuous_controls(kubectl, local, remote):
        run(*kubectl, "label", "node", CONTROL, COEXISTENCE_SELECTOR + "=enabled")
        install_cilium(kubectl, chart, homelab=True)
        run(*kubectl, "-n", "kube-system", "rollout", "status", "ds/cilium-envoy", "--timeout=180s")
        run(*kubectl, "-n", "kube-system", "rollout", "status", "deploy/cilium-operator", "--timeout=180s")
        verify_transition_agents(kubectl, pilot=False, nodes=(CONTROL,))
        verify_envoy_scope(kubectl, (CONTROL,))
        verify_empty_hold(kubectl, quota_uids, admission_uid)
        if underlay_snapshot(kubectl) != original:
            raise AssertionError("first staged node changed the existing underlay or controls")
        run(*kubectl, "label", "node", WORKER, COEXISTENCE_SELECTOR + "=enabled")
        for resource in ("ds/cilium", "ds/cilium-envoy"):
            run(*kubectl, "-n", "kube-system", "wait", resource,
                "--for=jsonpath={.status.desiredNumberScheduled}=2", "--timeout=90s")
            run(*kubectl, "-n", "kube-system", "rollout", "status", resource, "--timeout=180s")
        verify_transition_agents(kubectl, pilot=False)
        verify_envoy_scope(kubectl, (CONTROL, WORKER))
        verify_empty_hold(kubectl, quota_uids, admission_uid)
        if underlay_snapshot(kubectl) != original:
            raise AssertionError("held coexistence upgrade changed the existing underlay or controls")
        for node, name in ((CONTROL, "coexistence-local"), (WORKER, "coexistence-remote")):
            address = endpoint(kubectl, name, node, attachment=True)
            if address not in ipaddress.ip_network("10.244.0.0/16"):
                raise AssertionError(f"secondary-mode Cilium took over a new Pod: {address}")
            probe(kubectl, name, remote if node == CONTROL else local, 8080)
            probe(kubectl, "local-control", address, 8080)
            probe(kubectl, name, "remote-control.default.svc.cluster.local", 443)
            run(*kubectl, "delete", "pod/" + name, "--wait=true", "--timeout=60s")
        verify_empty_hold(kubectl, quota_uids, admission_uid)
        envoy = json.loads(run(*kubectl, "-n", "kube-system", "get", "ds/cilium-envoy", "-o", "json"))
        # Argo has prune=false. Withdraw labels one node at a time so the
        # retained Envoy DaemonSet schedules no Pods after pilot rollback.
        run(*kubectl, "label", "node", WORKER, COEXISTENCE_SELECTOR + "-")
        wait_for_removed_node(kubectl, WORKER)
        verify_transition_agents(kubectl, pilot=False, nodes=(CONTROL,))
        verify_envoy_scope(kubectl, (CONTROL,))
        verify_empty_hold(kubectl, quota_uids, admission_uid)
        install_cilium(kubectl, chart, "-f", str(CILIUM_DIR / "values-agentbox.yaml"),
                       "--set-string", f"nodeSelector.kubernetes\\.io/hostname={CONTROL}",
                       "--set-string", f"operator.nodeSelector.kubernetes\\.io/hostname={CONTROL}",
                       pilot=True, homelab=True)
        run(*kubectl, "-n", "kube-system", "rollout", "status", "deploy/cilium-operator", "--timeout=180s")
        run(*kubectl, "label", "node", CONTROL, COEXISTENCE_SELECTOR + "-")
        # The restored pilot agent is selected by hostname, so only Envoy is
        # withdrawn from CONTROL here.
        names = run(*kubectl, "-n", "kube-system", "get", "pods", "-l", "k8s-app=cilium-envoy",
                    "-o", "name").splitlines()
        if names:
            run(*kubectl, "-n", "kube-system", "wait", *names, "--for=delete", "--timeout=90s")
        verify_envoy_scope(kubectl, ())
        retained = json.loads(run(*kubectl, "-n", "kube-system", "get", "ds/cilium-envoy", "-o", "json"))
        if retained["metadata"]["uid"] != envoy["metadata"]["uid"] or retained["spec"] != envoy["spec"]:
            raise AssertionError("rollback changed the retained Envoy DaemonSet")
        verify_transition_agents(kubectl, pilot=True)
        verify_empty_hold(kubectl, quota_uids, admission_uid)
        if underlay_snapshot(kubectl) != original:
            raise AssertionError("pilot rollback changed the existing underlay or controls")
    # Release holds only after effective always-policy and chained scope return;
    # the caller then recreates and requalifies a real pilot on the same cluster.
    run(*kubectl, "patch", "validatingadmissionpolicy/agentbox-network-owner", "--type=json", "-p",
        json.dumps([
            {"op": "test", "path": "/metadata/uid", "value": admission_uid},
            {"op": "test", "path": "/spec/validations", "value": policy["spec"]["validations"]},
            {"op": "remove", "path": f"/spec/validations/{len(policy['spec']['validations']) - 1}"},
        ]))
    verify_inference_network(kubectl)
    release_maintenance_holds(kubectl, quota_uids)
    print("Passed empty held chained-pilot upgrade and rollback with unchanged Flannel, kube-proxy, Multus and controls",
          flush=True)


def qualify_agentbox(kubectl, chart, flannel):
    run(*kubectl, "apply", "-f", str(flannel))
    run(*kubectl, "-n", "kube-flannel", "rollout", "status", "ds/kube-flannel-ds", "--timeout=180s")
    run(*kubectl, "wait", "--for=condition=Ready", "nodes", "--all", "--timeout=180s")
    install_multus(kubectl)
    wait_for_multus_default(CONTROL)
    wait_for_multus_default(WORKER)
    same_node = endpoint(kubectl, "local-control", CONTROL)
    remote = endpoint(kubectl, "remote-control", WORKER, attachment=True)
    probe(kubectl, "local-control", remote, 8080)
    probe(kubectl, "remote-control", same_node, 8080)
    install_ambient(kubectl, chart.parent)
    # Exercise both primary configurations observed on Talos, without relying on
    # an admin copying or renaming host CNI files to enroll a pilot.
    check_primary_chain(["multus-shim", "istio-cni"])
    install_cilium(kubectl, chart, "-f", str(CILIUM_DIR / "values-agentbox.yaml"),
                   "--set-string", f"nodeSelector.kubernetes\\.io/hostname={CONTROL}",
                   "--set-string", f"operator.nodeSelector.kubernetes\\.io/hostname={CONTROL}",
                   pilot=True, homelab=True)
    run(*kubectl, "wait", "crd/ciliumnetworkpolicies.cilium.io", "--for=condition=Established", "--timeout=60s")
    run(*kubectl, "apply", "-f", str(CILIUM_DIR / "agentbox-primary.yaml"))
    run(*kubectl, "create", "namespace", PILOT)
    run(*kubectl, "label", "namespace", PILOT, "istio.io/dataplane-mode=ambient")
    run(*kubectl, "-n", PILOT, "create", "serviceaccount", "agentbox-runtime")
    run(*kubectl, "apply", "-f", str(AGENTBOX_FIXTURES / "agentbox-isolation.yaml"))
    run(*kubectl, "create", "namespace", PILOT_B)
    run(*kubectl, "-n", PILOT_B, "create", "serviceaccount", "agentbox-runtime")
    run(*kubectl, "expose", "pod/remote-control", "--port=443", "--target-port=8080")
    run(*kubectl, "wait", "endpoints/remote-control", "--for=create",
        "--for=jsonpath={.subsets[0].addresses[0].ip}", "--timeout=30s")
    service = run(*kubectl, "get", "svc/remote-control", "-o", "jsonpath={.spec.clusterIP}")
    pilot = (*kubectl, "-n", PILOT)
    # Exercise the strict identity policy in its own namespace so it cannot
    # alter the DNS and public-TLS policy in the ambient CI fixture.
    run(*kubectl, "create", "namespace", POLICY_TRIAL)
    run(*kubectl, "-n", POLICY_TRIAL, "create", "serviceaccount", "agentbox-client")
    run(*kubectl, "-n", POLICY_TRIAL, "create", "serviceaccount", "agentbox-runtime")
    run(*kubectl, "apply", "-f", str(AGENTBOX_FIXTURES / "agentbox-policy-trial.yaml"))
    policy_pilot = (*kubectl, "-n", POLICY_TRIAL)
    default_address = start_pilot_probe(kubectl, "default-identity", "default", namespace=POLICY_TRIAL,
                                        require_ambient=False)
    require_policy_drop(kubectl, "egress", lambda: require_dns_blocked(policy_pilot, "default-identity"))
    require_policy_drop(kubectl, "ingress", lambda: require_blocked(
        kubectl, "remote-control", default_address, 8080))
    run(*policy_pilot, "delete", "pod/default-identity", "--wait=true", "--timeout=90s")
    client_address = start_pilot_probe(kubectl, "client-identity", "agentbox-client", namespace=POLICY_TRIAL,
                                       require_ambient=False)
    run(*policy_pilot, "exec", "client-identity", "--", "/usr/bin/python3", "-c",
        "import socket; assert socket.gethostbyname('kubernetes.default.svc.cluster.local.') == '10.96.0.1'")
    require_policy_drop(kubectl, "egress", lambda: require_blocked(
        policy_pilot, "client-identity", public_tls_address(policy_pilot, "client-identity"), 443))
    require_policy_drop(kubectl, "ingress", lambda: require_blocked(
        kubectl, "remote-control", client_address, 8080))
    run(*policy_pilot, "delete", "pod/client-identity", "--wait=true", "--timeout=90s")
    runtime_address = start_pilot_probe(kubectl, "runtime-identity", "agentbox-runtime", namespace=POLICY_TRIAL,
                                        require_ambient=False)
    run(*policy_pilot, "exec", "runtime-identity", "--", "/usr/bin/python3", "-c",
        "import socket; assert socket.gethostbyname('kubernetes.default.svc.cluster.local.') == '10.96.0.1'")
    public_address = require_public_tls(policy_pilot, "runtime-identity")
    require_policy_drop(kubectl, "egress", lambda: require_blocked(
        policy_pilot, "runtime-identity", public_address, 80))
    require_policy_drop(kubectl, "ingress", lambda: require_blocked(
        kubectl, "remote-control", runtime_address, 8080))
    run(*policy_pilot, "delete", "pod/runtime-identity", "--wait=true", "--timeout=90s")
    default_address = start_pilot_probe(kubectl, "default-identity", "default", namespace=POLICY_TRIAL,
                                        require_ambient=False)
    require_policy_drop(kubectl, "egress", lambda: require_blocked(
        policy_pilot, "default-identity", public_address, 443))
    require_policy_drop(kubectl, "ingress", lambda: require_blocked(
        kubectl, "remote-control", default_address, 8080))
    run(*policy_pilot, "delete", "pod/default-identity", "--wait=true", "--timeout=90s")
    run(*kubectl, "delete", "namespace", POLICY_TRIAL, "--wait=true", "--timeout=90s")
    quota_uids = None
    for name in ("pilot", "replacement", "after-istio"):
        address = start_pilot_probe(kubectl, name)
        if name == "pilot":
            quota_uids = create_maintenance_holds(kubectl)
        run(*pilot, "exec", name, "--", "/usr/bin/python3", "-c",
            "import socket; assert socket.gethostbyname('kubernetes.default.svc.cluster.local.') == '10.96.0.1'")
        require_public_tls(pilot, name)
        probe(kubectl, "local-control", service, 443)
        probe(kubectl, "remote-control", same_node, 8080)
        for target, port in ((same_node, 8080), (remote, 8080), (service, 443)):
            before = denied_packets(kubectl, "egress")
            require_blocked(pilot, name, target, port)
            if denied_packets(kubectl, "egress") <= before:
                raise AssertionError(f"no Cilium egress policy drop for {target}:{port}")
        before = denied_packets(kubectl, "ingress")
        require_blocked(kubectl, "remote-control", address, 8080)
        if denied_packets(kubectl, "ingress") <= before:
            raise AssertionError("no Cilium ingress policy drop for pilot")
        print(f"{name}: verified DNS, public TLS, allowed controls and Cilium ingress and egress drops",
              flush=True)
        if name == "after-istio":
            quota_uids = create_maintenance_holds(kubectl, pod_name=name)
        run(*pilot, "delete", f"pod/{name}", "--wait=true", "--timeout=90s")
        if name == "pilot":
            verify_maintenance_holds(kubectl, quota_uids, running=False)
            release_maintenance_holds(kubectl, quota_uids)
            run(*kubectl, "-n", "kube-system", "rollout", "restart", "ds/kube-multus-ds")
            run(*kubectl, "-n", "kube-system", "rollout", "status", "ds/kube-multus-ds", "--timeout=180s")
            check_primary_chain(["multus-shim"])
        elif name == "replacement":
            for resource in ("ds/istio-cni-node", "ds/ztunnel"):
                run(*kubectl, "-n", "istio-system", "rollout", "restart", resource)
                run(*kubectl, "-n", "istio-system", "rollout", "status", resource, "--timeout=180s")
            wait_for_multus_default(CONTROL)
    qualify_held_transition(kubectl, chart, quota_uids, same_node, remote)
    apply(kubectl, {"apiVersion": "node.k8s.io/v1", "kind": "RuntimeClass",
                    "metadata": {"name": "agentbox-runc"}, "handler": "runc"})
    candidate = pilot_probe("after-rollback", PILOT)
    candidate["spec"]["runtimeClassName"] = "agentbox-runc"
    deadline = time.monotonic() + 45
    while True:
        result = subprocess.run((*kubectl, "create", "--dry-run=server", "-f", "-"),
                                input=json.dumps(candidate), capture_output=True, text=True, timeout=30)
        if result.returncode == 0:
            break
        diagnostic = result.stdout + result.stderr
        if (time.monotonic() >= deadline or not any(message in diagnostic for message in (
                "AgentBox overlay maintenance hold", "exceeded quota: cilium-maintenance"))):
            raise AssertionError(f"original pilot admission was not restored: {diagnostic}")
        time.sleep(1)
    address = start_pilot_probe(kubectl, "after-rollback", runtime_class="agentbox-runc")
    require_public_tls(pilot, "after-rollback")
    require_policy_drop(kubectl, "egress", lambda: require_blocked(pilot, "after-rollback", remote, 8080))
    require_policy_drop(kubectl, "ingress", lambda: require_blocked(kubectl, "remote-control", address, 8080))
    run(*pilot, "delete", "pod/after-rollback", "--wait=true", "--timeout=90s")
    run(*kubectl, "delete", "-f", str(CILIUM_DIR / "agentbox-primary.yaml"))
    endpoint(kubectl, "fresh-control", CONTROL, attachment=True)
    probe(kubectl, "fresh-control", remote, 8080)
    print("AgentBox trial passed scoped attachment, ambient enrollment, DNS and traffic controls", flush=True)


def run_trial(trial):
    if trial == "agentbox":
        verify_agentbox_policy_fixture()
    if CLUSTER in run("kind", "get", "clusters").splitlines():
        raise RuntimeError("Refusing to reuse an existing Kind cluster")
    with tempfile.TemporaryDirectory(prefix=CLUSTER + "-") as directory:
        path = Path(directory)
        config, kubeconfig = path / "kind.json", path / "kubeconfig"
        flannel, chart = path / "flannel.yaml", path / "cilium.tgz"
        if trial != "egress":
            download(FLANNEL, flannel, "2242ee218f3c3e724e4efe5f31826a3e38cfdabf334de41aee2b12b48fd4818d")
        download(CHART, chart, "0c7592eb75179ecf46dd3ec22145916f0164c4401214ea15afb5b230b1d11a21")
        verify_steady_render(chart)
        verify_policy_audit(chart)
        verify_policy_enforcement(chart)
        config.write_text(json.dumps({
            "kind": "Cluster",
            "apiVersion": "kind.x-k8s.io/v1alpha4",
            "networking": {"disableDefaultCNI": True, "podSubnet": "10.244.0.0/16"},
            "nodes": [{"role": "control-plane"}, {"role": "worker"}],
        }))
        kubectl = ("kubectl", "--kubeconfig", str(kubeconfig), "--context", "kind-" + CLUSTER,
                   "--request-timeout=300s")
        try:
            run("kind", "create", "cluster", "--name", CLUSTER, "--config", str(config),
                "--image", NODE, "--kubeconfig", str(kubeconfig), timeout=420)
            if trial == "egress":
                qualify_egress(kubectl, chart)
            else:
                install_flannel_plugins(path)
                if trial == "agentbox":
                    qualify_agentbox(kubectl, chart, flannel)
                else:
                    qualify(kubectl, chart, flannel)
            if trial != "agentbox":
                report_cilium_working_set()
        except Exception:
            if kubeconfig.exists():
                for args in (
                    ("get", "pods", "-A", "-o", "wide"),
                    ("get", "events", "-A"),
                    ("-n", "kube-flannel", "logs", "-l", "app=flannel",
                     "-c", "kube-flannel", "--prefix", "--tail=80"),
                    ("-n", "kube-system", "logs", "-l", "name=multus",
                     "-c", "kube-multus", "--prefix", "--tail=80"),
                    ("-n", "istio-system", "logs", "-l", "app=ztunnel", "--prefix", "--tail=40"),
                    ("-n", "istio-system", "logs", "-l", "k8s-app=istio-cni-node",
                     "--prefix", "--tail=20"),
                    ("-n", "kube-system", "logs", "-l", "k8s-app=cilium",
                     "-c", "cilium-agent", "--prefix", "--tail=80"),
                ):
                    result = subprocess.run((*kubectl, *args), capture_output=True, text=True, timeout=30)
                    print(result.stdout or result.stderr, flush=True)
            raise
        finally:
            run("kind", "delete", "cluster", "--name", CLUSTER, "--kubeconfig", str(kubeconfig))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--egress", action="store_true", help="test native Cilium default-deny policy")
    args = parser.parse_args()
    if args.egress:
        run_trial("egress")
    else:
        run_trial("agentbox")
        run_trial("coexistence")


if __name__ == "__main__":
    main()

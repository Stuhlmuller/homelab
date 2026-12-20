"""Exercise the pinned XERJ release against structured Kubernetes YAML."""

import json
import os
import signal
import socket
import time
from pathlib import Path
from subprocess import DEVNULL, Popen, run
from tempfile import TemporaryDirectory
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener


loopback = build_opener(ProxyHandler({}))


def search(url, key, index, query):
    request = Request(
        f"{url}/{index}/_search",
        data=json.dumps(query).encode(),
        headers={"Authorization": f"ApiKey {key}", "Content-Type": "application/json"},
    )
    with loopback.open(request, timeout=3) as response:
        return json.load(response)["hits"]["hits"]


def mcp_search(workspace, environment, url, index, field):
    requests = [
        {"id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-03-26", "capabilities": {},
            "clientInfo": {"name": "homelab-check", "version": "1"},
        }},
        {"method": "notifications/initialized"},
        {"id": 2, "method": "tools/call", "params": {
            "name": "xerj_search",
            "arguments": {"index": index, "query_dsl": {"exists": {"field": field}}},
        }},
    ]
    result = run(
        ["xerj", "mcp", "--disable-feedback", "--url", url],
        input="".join(json.dumps({"jsonrpc": "2.0", **request}) + "\n" for request in requests),
        capture_output=True,
        text=True,
        cwd=workspace,
        env=environment,
        timeout=20,
        check=True,
    )
    replies = {entry["id"]: entry["result"] for entry in map(json.loads, result.stdout.splitlines())}
    assert replies[1]["serverInfo"]["name"] == "xerj-mcp", "expected an MCP handshake"
    return replies[2]


def check(workspace):
    fixture = workspace / "source/clusters/homelab/apps/fixture/resources.yaml"
    fixture.parent.mkdir(parents=True)
    manifest = """apiVersion: v1
kind: ConfigMap
metadata:
  annotations:
    argocd.argoproj.io/sync-wave: "{index}"
  name: fixture-{index}
  namespace: ci
data:
  description: {description}
"""
    # Keep the input large enough for autoindex to sample structured YAML records.
    fixture.write_text("---\n".join(
        manifest.format(index=index, description="example " * 230)
        for index in range(1, 35)
    ))

    # XERJ binds three consecutive ports. Check all three, including the
    # transport and HTTP listeners, before releasing them to the child.
    for _ in range(32):
        with socket.socket() as listener, socket.socket() as second, socket.socket() as third:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
            if port > 65533:
                continue
            try:
                second.bind(("127.0.0.1", port + 1))
                third.bind(("127.0.0.1", port + 2))
            except OSError:
                continue
            break
    else:
        raise RuntimeError("No three adjacent loopback ports available for the XERJ fixture")
    url = f"http://127.0.0.1:{port}"
    storage = workspace / "node-data"
    temporary = workspace / "temp"
    temporary.mkdir()
    # Use XERJ's home resolution with only the disposable fixture's data.
    # Keep the recorded node outside TMPDIR so the stock MCP would restart it.
    environment = {
        "PATH": os.environ["PATH"], "HOME": str(workspace), "TMPDIR": str(temporary),
        "XERJ_AUTOSTART_TIMEOUT_SECS": "10",
    }
    with Popen(
        ["xerj", "--disable-feedback", "--bind", "127.0.0.1", "--port", str(port),
         "--data-dir", str(storage)],
        cwd=workspace,
        env=environment,
        stdout=DEVNULL,
        # The first-launch banner contains an ephemeral owner-claim token.
        stderr=DEVNULL,
    ) as node:
        try:
            key_path = storage / "admin.key"
            deadline = time.monotonic() + 10
            last_probe = "not attempted"
            while (remaining := deadline - time.monotonic()) > 0:
                if node.poll() is not None:
                    raise RuntimeError(
                        f"XERJ exited during startup with status {node.returncode}; "
                        f"last probe: {last_probe}"
                    )
                try:
                    key = key_path.read_text().strip()
                    if key:
                        request = Request(f"{url}/_cluster/health", headers={"Authorization": f"ApiKey {key}"})
                        with loopback.open(request, timeout=min(1, remaining)):
                            break
                    last_probe = "empty fixture admin key"
                except FileNotFoundError:
                    last_probe = "fixture admin key absent"
                except HTTPError as error:
                    last_probe = f"health HTTP {error.code}"
                    error.close()
                except URLError as error:
                    last_probe = f"health transport {type(error.reason).__name__}"
                except (ConnectionResetError, TimeoutError) as error:
                    last_probe = f"health transport {type(error).__name__}"
                time.sleep(min(0.1, max(0, deadline - time.monotonic())))
            else:
                launch_record = "present" if (storage / "node.launch.json").is_file() else "absent"
                raise RuntimeError(
                    "XERJ did not accept authenticated loopback requests within 10 seconds; "
                    f"launch record: {launch_record}; last probe: {last_probe}"
                )

            prefix = "homelab-yaml"
            run(
                ["xerj", "autoindex", str(workspace / "source"), "--disable-feedback",
                 "--url", url, "--prefix", prefix, "--state-dir", str(workspace / "state"),
                 "--no-graph", "--workers", "4"],
                cwd=workspace,
                env=environment,
                timeout=60,
                check=True,
            )
            assert search(url, key, "autoindex-catalog", {"size": 1}), "missing committed catalog"
            field = "metadata_annotations_argocd.argoproj.io/sync-wave"
            index = f"{prefix}-clusters-homelab"
            hits = search(
                url, key, index,
                {"size": 1, "query": {"exists": {"field": field}}, "sort": [{field: "asc"}]},
            )
            assert hits and hits[0]["_source"][field] and hits[0]["sort"][0] is not None, (
                "missing searchable YAML annotation with a sort value"
            )
            print(f"XERJ committed the catalog and found the sorted {field} field")
            result = mcp_search(workspace, environment, url, index, field)
            assert not result.get("isError") and field in json.dumps(result), result
        finally:
            node.kill()

    try:
        with socket.socket() as probe:
            assert probe.connect_ex(("127.0.0.1", port)) != 0, "fixture node is still listening"
        result = mcp_search(workspace, environment, url, index, field)
        assert result.get("isError"), "MCP should report the stopped node"
        with socket.socket() as probe:
            assert probe.connect_ex(("127.0.0.1", port)) != 0, "MCP started a stopped node"
    finally:
        launched = json.loads((storage / "node.launch.json").read_text())["pid"]
        if launched != node.pid:
            try:
                os.kill(launched, signal.SIGTERM)
            except ProcessLookupError:
                # The unexpected process exited before cleanup could signal it.
                pass
            raise AssertionError("MCP restarted the node recorded by this fixture")
    print("XERJ MCP authenticated against the running node and left it stopped after shutdown")


with TemporaryDirectory(prefix="xerj-autoindex-") as directory:
    check(Path(directory))

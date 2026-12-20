"""Reconcile Deluge's listen and outgoing-port preferences through local RPC."""

from contextlib import suppress
import os
from pathlib import Path
import sys

from sidecar import handle_stop_signals, run_child, STOP


MARKER = Path("/tmp/deluge-port-configured")


def clear_marker():
    with suppress(FileNotFoundError):
        MARKER.unlink()


def check_configuration(port):
    from deluge.config import Config

    config = Config("core.conf", config_dir="/config")
    return (
        tuple(config.get("listen_ports", ())) == (port, port)
        and config.get("random_outgoing_ports") is True
        and config.get("random_port") is False
    )


def configured():
    result = run_child([sys.executable, __file__, "--check"], timeout=20)
    return result is not None and result.returncode == 0


def reconcile(port):
    if configured():
        return True
    commands = (
        "config --set random_port false; "
        f"config --set listen_ports ({port}, {port}); "
        "config --set random_outgoing_ports true"
    )
    result = run_child(["deluge-console", "-c", "/config", commands], timeout=30)
    return result is not None and result.returncode == 0 and not STOP.wait(2) and configured()


def main():
    port = int(os.environ["DELUGE_INCOMING_PORT"])
    if sys.argv[1:] == ["--check"]:
        return 0 if check_configuration(port) else 1

    handle_stop_signals()
    clear_marker()
    try:
        while not STOP.is_set():
            if reconcile(port):
                MARKER.touch()
                break
            if not STOP.is_set():
                print("Deluge is not ready for port reconciliation; retrying in 60 seconds", file=sys.stderr)
            STOP.wait(60)
        while not STOP.wait(300):
            if reconcile(port):
                MARKER.touch()
            else:
                clear_marker()
                if not STOP.is_set():
                    print("Deluge port reconciliation failed; retrying after the normal interval", file=sys.stderr)
    finally:
        clear_marker()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

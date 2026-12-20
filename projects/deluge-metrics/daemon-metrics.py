import sys
import textwrap
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from socketserver import ThreadingMixIn

from sidecar import STOP, handle_stop_signals, run_child

REFRESH_SECONDS = 60


def parse_status(output):
    total = errors = 0
    for line in output.splitlines():
        key, _, value = line.partition(":")
        if key.strip() == "Total torrents":
            total = int(value.strip() or 0)
        elif key.strip() == "Error":
            errors = int(value.strip() or 0)
    return total, errors


assert parse_status("Total torrents: 2\nError: 1\n") == (2, 1)


def deluge_status():
    try:
        result = run_child(
            [sys.executable, "-B", str(Path(__file__).with_name("daemon-status.py"))],
            timeout=20,
            capture=True,
        )
        if result is None or result.returncode != 0:
            return 0, 0, 0
        total, errors = parse_status(result.stdout)
        return 1, total, errors
    except Exception:  # noqa: BLE001 - report probe failure as unhealthy.
        return 0, 0, 0


def vpn_healthy():
    try:
        urllib.request.urlopen("http://127.0.0.1:9999/", timeout=5).close()
        return 1
    except Exception:  # noqa: BLE001 - report probe failure as unhealthy.
        return 0


def render_metrics(healthy, vpn, total, errors):
    return textwrap.dedent(f"""\
        # HELP deluge_daemon_rpc_healthy Whether authenticated RPC can query the Deluge daemon.
        # TYPE deluge_daemon_rpc_healthy gauge
        deluge_daemon_rpc_healthy {healthy}
        # HELP deluge_vpn_healthy Whether the Gluetun VPN health endpoint is healthy.
        # TYPE deluge_vpn_healthy gauge
        deluge_vpn_healthy {vpn}
        # HELP deluge_torrents_total Number of torrents reported by Deluge.
        # TYPE deluge_torrents_total gauge
        deluge_torrents_total {total}
        # HELP deluge_torrents_error Number of torrents currently in Deluge Error state.
        # TYPE deluge_torrents_error gauge
        deluge_torrents_error {errors}
    """).encode()


cached_metrics = render_metrics(0, 0, 0, 0)


def refresh_metrics():
    global cached_metrics
    while not STOP.is_set():
        healthy, total, errors = deluge_status()
        if STOP.is_set():
            return
        cached_metrics = render_metrics(healthy, vpn_healthy(), total, errors)
        STOP.wait(REFRESH_SECONDS)


class MetricsServer(ThreadingMixIn, HTTPServer):
    # The Deluge image has Python 3.6, before ThreadingHTTPServer.
    daemon_threads = True


class MetricsHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_response(404)
            self.end_headers()
            return
        body = cached_metrics
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        return


def main():
    handle_stop_signals()
    with MetricsServer(("0.0.0.0", 9797), MetricsHandler) as server:
        server.timeout = 0.2
        refresh = threading.Thread(target=refresh_metrics, daemon=True)
        refresh.start()
        try:
            while not STOP.is_set():
                server.handle_request()
        finally:
            STOP.set()
            refresh.join(timeout=2)


if __name__ == "__main__":
    main()

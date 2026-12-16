from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.request import urlopen

class MetricsProxy(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != '/metrics':
            self.send_error(404)
            return
        try:
            with urlopen('http://127.0.0.1:9999/metrics', timeout=2) as response:
                payload = response.read(16384)
        except OSError:
            self.send_error(503)
            return
        self.send_response(200)
        self.send_header('Content-Type', 'text/plain; version=0.0.4')
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format, *args):
        return

HTTPServer(('0.0.0.0', 9798), MetricsProxy).serve_forever()

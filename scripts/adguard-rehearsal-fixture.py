"""Loopback-only synthetic DNS/filter fixtures for the AdGuard rehearsal Job."""

import base64
import hashlib
import http.server
import ipaddress
import json
from pathlib import Path
import socket
import socketserver
import struct
import sys
import threading
import time
import urllib.error
import urllib.request

LOOPBACK = '127.0.0.1'
DNS_PORT = 10053
STATE = Path('/state')
OBSERVATIONS = Path('/observations')
FILTER = b'! Synthetic rehearsal filter\n||blocked.rehearsal.test^\n'
PASSWORD = 'fixture1' * 4
AUTH = 'Basic ' + base64.b64encode(('admin:' + PASSWORD).encode()).decode()
BLOCKED, ALLOWED = 'blocked.rehearsal.test', 'allowed.rehearsal.test'
FILTER_URL = 'http://127.0.0.1:8000/filter.txt'


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def stage():
    phase = STATE / 'phase'
    return phase.read_text().strip() if phase.exists() else ''


class Filter(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != '/filter.txt':
            self.send_error(404)
            return
        if stage() == 'replacement':
            self.send_error(503)
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(FILTER)

    def log_message(self, *_):
        pass


def synthetic_answer(packet):
    # The upstream fixture accepts one ordinary, uncompressed IN question.
    labels, offset = [], 12
    while packet[offset]:
        length = packet[offset]
        require(length <= 63, 'Unexpected synthetic DNS label')
        labels.append(packet[offset + 1:offset + 1 + length].decode('ascii').lower())
        offset += length + 1
    kind, family = struct.unpack_from('!HH', packet, offset + 1)
    name = '.'.join(labels)
    addresses = {1: '192.0.2.7', 28: '2001:db8::7'}
    if name != ALLOWED or family != 1 or kind not in addresses:
        return packet[:2] + struct.pack('!HHHHH', 0x8183, 1, 0, 0, 0) + packet[12:offset + 5]
    data = ipaddress.ip_address(addresses[kind]).packed
    return (packet[:2] + struct.pack('!HHHHH', 0x8180, 1, 1, 0, 0) + packet[12:offset + 5]
            + struct.pack('!HHHIH', 0xc00c, kind, family, 5, len(data)) + data)


class UDP(socketserver.BaseRequestHandler):
    def handle(self):
        packet, sock = self.request
        sock.sendto(synthetic_answer(packet), self.client_address)


def read_exact(stream, count):
    data = stream.read(count)
    require(len(data) == count, 'Truncated DNS stream')
    return data


class TCP(socketserver.StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(3)
        size, = struct.unpack('!H', read_exact(self.rfile, 2))
        answer = synthetic_answer(read_exact(self.rfile, size))
        self.wfile.write(struct.pack('!H', len(answer)) + answer)


def query(name, kind, transport):
    encoded = b''.join(bytes([len(label)]) + label.encode() for label in name.split('.')) + b'\0'
    packet = struct.pack('!HHHHHH', 42, 0x0100, 1, 0, 0, 0) + encoded + struct.pack('!HH', kind, 1)
    with socket.socket(socket.AF_INET, transport) as connection:
        connection.settimeout(3)
        connection.connect((LOOPBACK, DNS_PORT))
        if transport == socket.SOCK_DGRAM:
            connection.sendall(packet)
            answer = connection.recv(4096)
        else:
            connection.sendall(struct.pack('!H', len(packet)) + packet)
            with connection.makefile('rb') as stream:
                length, = struct.unpack('!H', read_exact(stream, 2))
                answer = read_exact(stream, length)
    identifier, flags, questions, answers = struct.unpack_from('!HHHH', answer)
    require(identifier == 42 and flags & 0x800f == 0x8000 and questions == answers == 1,
            'Unexpected synthetic DNS response')
    # For these two fixtures the single A/AAAA record is the final answer;
    # client requests have no EDNS or authority records.
    return str(ipaddress.ip_address(answer[-(4 if kind == 1 else 16):]))


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        return None


OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())


def admin(path, body=None, authenticated=True):
    headers = {'Content-Type': 'application/json'}
    if authenticated:
        headers['Authorization'] = AUTH
    request = urllib.request.Request(f'http://{LOOPBACK}:3000{path}',
                                     data=None if body is None else json.dumps(body).encode(),
                                     headers=headers)
    try:
        with OPENER.open(request, timeout=3) as response:
            if body is None and authenticated and path.startswith('/control/'):
                return response.status, json.load(response)
            return response.status, None
    except urllib.error.HTTPError as error:
        error.close()
        return error.code, None


def wait_until(check, message, timeout=50):
    last_error = None
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            if check():
                return
        except OSError as error:
            # DNS or HTTP may still be starting. Preserve the last failure for timeout diagnostics.
            last_error = error
        time.sleep(0.25)
    raise RuntimeError(message) from last_error


def verify_phase(phase, expected_version, initial_cache):
    wait_until(lambda: stage() == phase, f'Candidate never entered {phase}',
               timeout=120 if phase == 'initial' else 50)
    work = 'fresh' if phase == 'fresh' else 'work'
    cache_file = STATE / work / 'data/filters/1.txt'
    wait_until(lambda: cache_file.is_file() and (admin('/control/status')[1] or {}).get('running') is True
               and any(f.get('rules_count', 0) > 0 for f in
                       (admin('/control/filtering/status')[1] or {}).get('filters', [])),
               f'Candidate did not load its synthetic filter in {phase}')
    status = admin('/control/status')[1]
    require(status['version'].removeprefix('v') == expected_version
            and status['protection_enabled'] is True, 'Candidate version or protection differs')
    require(admin('/control/status', authenticated=False)[0] in (401, 403)
            and admin('/install/get_addresses')[0] in (403, 404)
            and admin('/control/profile')[1]['name'] == 'admin', 'Synthetic administration differs')
    active = admin('/control/filtering/status')[1]
    require(active['enabled'] is True and len(active['filters']) == 1
            and active['filters'][0]['url'] == FILTER_URL and active['filters'][0]['enabled'] is True,
            'Expected synthetic filter is inactive')
    for transport in (socket.SOCK_DGRAM, socket.SOCK_STREAM):
        for kind, denied, allowed in ((1, '0.0.0.0', '192.0.2.7'), (28, '::', '2001:db8::7')):
            require(query(BLOCKED, kind, transport) == denied and query(ALLOWED, kind, transport) == allowed,
                    'Synthetic DNS filtering or forwarding differs')
    cache = cache_file.read_bytes()
    require(bool(cache), 'Synthetic filter cache missing')
    digest = hashlib.sha256(cache).hexdigest()
    require(initial_cache is None or digest == initial_cache, 'Synthetic filter cache differs')
    if phase == 'initial':
        require(admin('/control/filtering/config', {'enabled': False, 'interval': 24})[0] == 200
                and admin('/control/filtering/status')[1]['enabled'] is False,
                'Synthetic configuration mutation did not take effect')
    (OBSERVATIONS / f'{phase}.verified').touch()
    print(f'{phase}: version {expected_version}, private admin, UDP/TCP A/AAAA and cache verified', flush=True)
    return digest


def main():
    try:
        with http.server.ThreadingHTTPServer((LOOPBACK, 8000), Filter) as filters, \
                socketserver.ThreadingUDPServer((LOOPBACK, 1053), UDP) as udp, \
                socketserver.ThreadingTCPServer((LOOPBACK, 1053), TCP) as tcp:
            for server in (filters, udp, tcp):
                threading.Thread(target=server.serve_forever, daemon=True).start()
            (OBSERVATIONS / 'listening').touch(exist_ok=False)
            first = verify_phase('initial', sys.argv[1], None)
            verify_phase('replacement', sys.argv[1], first)
            verify_phase('fresh', sys.argv[1], first)
            threading.Event().wait()
    except Exception:
        (OBSERVATIONS / 'failed').touch()
        raise


if __name__ == '__main__':
    main()

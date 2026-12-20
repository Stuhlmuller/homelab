"""Offline checks for the AdGuard rehearsal boundary and fixture protocol."""

import http.server
import importlib.util
import json
from pathlib import Path
import socket
import socketserver
import struct
import tempfile
import subprocess
import threading
from urllib import error, request
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / 'adguard-rehearsal.py'
SPEC = importlib.util.spec_from_file_location('adguard_rehearsal', SCRIPT)
REHEARSAL = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(REHEARSAL)
FIXTURE = REHEARSAL.FIXTURE
NS = 'automation'
REPO = REHEARSAL.CHECK.IMAGE_REPOSITORY
IMAGE = f'{REPO}@sha256:' + 'b' * 64


def render(stage, *arguments, namespace=NS):
    return subprocess.run(['python3', '-I', str(SCRIPT), '--namespace', namespace,
                           '--stage', stage, *arguments], text=True, capture_output=True, check=False)


class AdGuardRehearsalTests(unittest.TestCase):
    def test_main_runs_all_phases_with_the_initial_digest(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(FIXTURE, 'OBSERVATIONS', Path(temp)), \
                patch.object(FIXTURE.http.server, 'ThreadingHTTPServer'), \
                patch.object(socketserver, 'ThreadingUDPServer'), patch.object(socketserver, 'ThreadingTCPServer'), \
                patch.object(threading, 'Thread'), patch.object(threading, 'Event'), \
                patch.object(FIXTURE.sys, 'argv', ['fixture', '1.0.2']), \
                patch.object(FIXTURE, 'verify_phase', side_effect=['first', 'second', 'third']) as verify:
            FIXTURE.main()
            self.assertTrue((Path(temp) / 'listening').is_file())
        self.assertEqual([call.args for call in verify.call_args_list], [
            ('initial', '1.0.2', None), ('replacement', '1.0.2', 'first'), ('fresh', '1.0.2', 'first')])

    def test_retry_keeps_last_connection_failure_and_rejects_invalid_responses(self):
        with patch.object(FIXTURE.time, 'monotonic', side_effect=[0, 0, 2]), patch.object(FIXTURE.time, 'sleep'):
            with self.assertRaisesRegex(RuntimeError, 'unavailable') as failure:
                def refused():
                    raise error.URLError('refused')
                FIXTURE.wait_until(refused, 'unavailable', timeout=1)
        self.assertIsInstance(failure.exception.__cause__, OSError)
        with self.assertRaisesRegex(ValueError, 'invalid'):
            FIXTURE.wait_until(lambda: int('invalid'), 'unexpected timeout')

    def test_scope_and_candidate_must_be_explicit(self):
        for namespace in ('media', 'default', 'adguard-rehearsal-' + 'a' * 46):
            result = render('boundary', namespace=namespace)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, '')
        for image, version in ((REPO + ':latest', '1.0.2'), (IMAGE, '1.0.2-beta.1'),
                               (IMAGE.replace(REPO, 'docker.io/adguard/adguardhome'), '1.0.2')):
            result = render('job', '--image', image, '--version', version)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, '')

    def test_boundary_precedes_the_pod_and_is_default_deny(self):
        rendered = render('boundary')
        self.assertEqual(rendered.returncode, 0, rendered.stderr)
        account, policy, cilium = json.loads(rendered.stdout)['items']
        self.assertEqual(account['kind'], 'ServiceAccount')
        self.assertFalse(account['automountServiceAccountToken'])
        self.assertEqual(policy['spec'], {
            'podSelector': {'matchLabels': {'app.kubernetes.io/name': 'adguard-rehearsal'}},
            'policyTypes': ['Ingress', 'Egress'],
        })
        self.assertEqual(cilium['spec'], {
            'endpointSelector': {'matchLabels': {'io.cilium.k8s.policy.serviceaccount': 'adguard-rehearsal'}},
            'ingressDeny': [{'fromEntities': ['all']}], 'egressDeny': [{'toEntities': ['all']}],
        })
        self.assertTrue(all(item['metadata']['namespace'] == NS for item in (account, policy, cilium)))

    def test_job_is_nonroot_harbor_only_loopback_and_ephemeral(self):
        rendered = render('job', '--image', IMAGE.replace('@', ':latest@'), '--version', 'v1.0.2')
        self.assertEqual(rendered.returncode, 0, rendered.stderr)
        config_map, job = json.loads(rendered.stdout)['items']
        self.assertEqual([config_map['kind'], job['kind']], ['ConfigMap', 'Job'])
        config = json.loads(config_map['data']['config.json'])
        self.assertEqual(config['http']['address'], '127.0.0.1:3000')
        self.assertEqual(config['dns']['bind_hosts'], ['127.0.0.1'])
        self.assertGreater(config['dns']['port'], 1024)
        self.assertEqual(config['dns']['upstream_dns'], ['127.0.0.1:1053'])
        self.assertEqual(config['dns']['bootstrap_dns'], ['127.0.0.1:1053'])
        self.assertFalse(config['dns']['fallback_dns'])
        self.assertEqual(config['filters'][0]['url'], FIXTURE.FILTER_URL)
        pod = job['spec']['template']['spec']
        self.assertEqual(pod['serviceAccountName'], 'adguard-rehearsal')
        self.assertEqual(job['spec']['template']['metadata']['labels']['app.kubernetes.io/name'], 'adguard-rehearsal')
        self.assertEqual(pod['imagePullSecrets'], [{'name': 'harbor-proxy-dockerhub-pull'}])
        candidate, = pod['containers']
        fixture, = pod['initContainers']
        self.assertIs(pod['automountServiceAccountToken'], False)
        self.assertIs(pod['securityContext']['runAsNonRoot'], True)
        self.assertEqual(pod['dnsConfig']['nameservers'], ['127.0.0.1'])
        self.assertNotIn('hostNetwork', pod)
        self.assertEqual(candidate['image'], IMAGE)
        self.assertEqual(fixture['command'][-1], '1.0.2')
        self.assertEqual(fixture['restartPolicy'], 'Always')
        self.assertRegex(fixture['image'], r'^harbor[.]stinkyboi[.]com/proxy-dockerhub/library/python:.+@sha256:[0-9a-f]{64}$')
        for container in (candidate, fixture):
            self.assertEqual(container['imagePullPolicy'], 'Always')
            self.assertTrue(container['securityContext']['readOnlyRootFilesystem'])
            self.assertFalse(container['securityContext']['allowPrivilegeEscalation'])
            self.assertEqual(container['securityContext']['capabilities'], {'drop': ['ALL']})
            self.assertNotIn('ports', container)
        self.assertEqual(fixture['startupProbe']['exec']['command'], ['/bin/sh', '-ec', 'test -f /observations/listening'])
        self.assertEqual(pod['imagePullSecrets'], [{'name': REHEARSAL.PULL_READER_NAME}])
        self.assertTrue(next(m for m in fixture['volumeMounts'] if m['name'] == 'state')['readOnly'])
        self.assertTrue(next(m for m in candidate['volumeMounts'] if m['name'] == 'observations')['readOnly'])
        self.assertEqual({kind for volume in pod['volumes'] for kind in volume if kind != 'name'},
                         {'configMap', 'emptyDir'})
        self.assertEqual(job['spec']['backoffLimit'], 0)
        self.assertLessEqual(job['spec']['activeDeadlineSeconds'], 360)
        subprocess.run(['sh', '-n'], input=candidate['command'][-1], text=True, check=True)

    def test_version_mismatch_never_marks_the_phase_verified(self):
        with tempfile.TemporaryDirectory() as temp:
            observations = Path(temp)
            def admin(path):
                self.assertEqual(path, '/control/status')
                return 200, {'version': 'v0.107.80', 'running': True, 'protection_enabled': True}

            # Skip startup polling to exercise the independent digest-release assertion.
            with patch.object(FIXTURE, 'OBSERVATIONS', observations), patch.object(FIXTURE, 'wait_until'), \
                    patch.object(FIXTURE, 'admin', side_effect=admin):
                with self.assertRaisesRegex(RuntimeError, 'version'):
                    FIXTURE.verify_phase('initial', '1.0.2', None)
            self.assertEqual(list(observations.iterdir()), [])

    def test_synthetic_filter_defines_the_rule_and_fails_during_cache_replacement(self):
        with http.server.ThreadingHTTPServer(('127.0.0.1', 0), FIXTURE.Filter) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                url = f'http://127.0.0.1:{server.server_port}/filter.txt'
                with patch.object(FIXTURE, 'stage', return_value='initial'), request.urlopen(url) as response:
                    self.assertIn(b'||blocked.rehearsal.test^', response.read())
                with patch.object(FIXTURE, 'stage', return_value='replacement'), self.assertRaises(error.HTTPError) as failure:
                    request.urlopen(url)
                failure.exception.close()
                self.assertEqual(failure.exception.code, 503)
            finally:
                server.shutdown()
                thread.join()

    def test_dns_fixture_returns_only_the_known_synthetic_answer(self):
        def query(name, kind, transport):
            wire = b''.join(bytes([len(label)]) + label.encode() for label in name.split('.')) + b'\0'
            packet = struct.pack('!HHHHHH', 42, 0x0100, 1, 0, 0, 0) + wire + struct.pack('!HH', kind, 1)
            self.assertEqual(FIXTURE.synthetic_answer(packet)[3] & 15, 0)
            return FIXTURE.query(name, kind, transport)

        for server_class, handler, transport in (
                (socketserver.ThreadingUDPServer, FIXTURE.UDP, socket.SOCK_DGRAM),
                (socketserver.ThreadingTCPServer, FIXTURE.TCP, socket.SOCK_STREAM)):
            with server_class(('127.0.0.1', 0), handler) as server:
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    with patch.object(FIXTURE, 'DNS_PORT', server.server_address[1]):
                        self.assertEqual(query(FIXTURE.ALLOWED, 1, transport), '192.0.2.7')
                        self.assertEqual(query(FIXTURE.ALLOWED, 28, transport), '2001:db8::7')
                        with self.assertRaisesRegex(RuntimeError, 'DNS response'):
                            FIXTURE.query('outside.invalid', 1, transport)
                finally:
                    server.shutdown()
                    thread.join()


if __name__ == '__main__':
    unittest.main()

"""Exercise mesh cutover guards and DNS reconciliation without network access."""
import contextlib
import copy
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("check", ROOT / "scripts/tailscale-private-dns-check.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


class Readiness(unittest.TestCase):
    def test_fixed_inventory_covers_apps_and_only_intended_legacy_names(self):
        value = check.inventory()
        apps = ['affine', 'argocd', 'bazarr', 'cleanuparr', 'maintainerr', 'compass', 'deluge', 'dispatcharr', 'fleet', 'grafana', 'harbor', 'kagent', 'kiali', 'langfuse', 'litellm', 'multica', 'n8n', 'nofx', 'openclaw', 'policy-bot', 'prowlarr', 'radarr', 'sonarr', 'sure']
        self.assertEqual(set(value['hostnames']), {f'{app}.stinkyboi.com' for app in apps} | {
            'stinkyboi.com', 'cordium.stinkyboi.com', '*.cordium.stinkyboi.com', 'console.stinkyboi.com',
            'octelium.stinkyboi.com', 'octelium-api.stinkyboi.com', 'portal.stinkyboi.com',
            'console.oce.stinkyboi.com', '*.agents.oce.stinkyboi.com', 'uptime-kuma.stinkyboi.com',
            'immich.stinkyboi.com'})
        self.assertEqual(set(value['retired_hostnames']), {f'{name}.stinkyboi.com' for name in (
            'octelium-transport', 'kubernetes-api-ci', 'n8n-webhook', 'policy-bot-hook')})
        self.assertEqual(set(value['retired_private_hostnames']), {
            'multica.stinkyboi.com',
            'kiali.stinkyboi.com', 'stinkyboi.com', 'cordium.stinkyboi.com', '*.cordium.stinkyboi.com',
            'console.stinkyboi.com', 'octelium.stinkyboi.com', 'octelium-api.stinkyboi.com',
            'portal.stinkyboi.com', 'console.oce.stinkyboi.com',
        })
        self.assertTrue(set(check.active_names(value)).isdisjoint(value['retired_private_hostnames']))
        self.assertNotIn('kiali.stinkyboi.com', check.active_names(value))
        self.assertEqual(check.retirement_names(value), value['hostnames'][1:27])
        self.assertEqual(len(check.retirement_names(value)), 26)
        self.assertNotIn('stinkyboi.com', check.retirement_names(value))
        self.assertFalse(set(check.retirement_names(value)) & set(value['retired_hostnames']))
        with tempfile.TemporaryDirectory() as directory:
            changed = Path(directory)/'inventory.json'
            changed.write_text(json.dumps({**value, 'hostnames': value['hostnames'][:-1]}))
            with patch.object(check, 'INVENTORY', changed), self.assertRaisesRegex(RuntimeError, 'fixed 27-name'):
                check.inventory()

    def test_private_app_additions_never_expand_public_retirement(self):
        value = check.inventory()
        self.assertEqual(value['hostnames'][27:], check.PRIVATE_ONLY_NAMES)
        self.assertEqual(len(value['hostnames'][:27]), 27)
        public_retirement = check.retirement_names(value)
        self.assertEqual(len(public_retirement), 26)
        for host in ('uptime-kuma.stinkyboi.com', 'immich.stinkyboi.com', 'maintainerr.stinkyboi.com',
                     'sure.stinkyboi.com', 'kagent.stinkyboi.com'):
            self.assertNotIn(host, public_retirement)
            self.assertNotIn(host, value['retired_hostnames'])
        with tempfile.TemporaryDirectory() as directory:
            changed = Path(directory) / 'inventory.json'
            for suffix in [check.PRIVATE_ONLY_NAMES + ['unreviewed.stinkyboi.com'],
                           check.OCE_NAMES + ['unreviewed.stinkyboi.com'],
                           list(reversed(check.PRIVATE_ONLY_NAMES))]:
                changed.write_text(json.dumps({**value, 'hostnames': value['hostnames'][:27] + suffix}))
                with patch.object(check, 'INVENTORY', changed), self.assertRaisesRegex(RuntimeError, 'fixed 27-name'):
                    check.inventory()

    def exercise(self, failure=None, dualstack_peer=False, *, app_installed=False):
        service = {'metadata': {'annotations': {'tailscale.com/hostname': 'homelab-ingress'}},
                   'spec': {'type': 'LoadBalancer', 'loadBalancerClass': 'tailscale',
                            'ports': [{'port': 443, 'targetPort': 8443}]},
                   'status': {'loadBalancer': {'ingress': [{'hostname': check.TARGET}, {'ip': '100.100.100.1'}]}}}
        config = {'data': {name: (ROOT/'clusters/homelab/apps/traefik'/name).read_text()
                           for name in ('routes.yaml', 'tls.yaml')}}
        if failure == 'hostname':
            service['status']['loadBalancer']['ingress'][0]['hostname'] = 'unexpected.tail67beb.ts.net'
        if failure == 'unpublished':
            service['status']['loadBalancer']['ingress'].pop()
        if failure == 'address':
            service['status']['loadBalancer']['ingress'][1]['ip'] = '8.8.8.8'
        if failure == 'config':
            config['data']['routes.yaml'] = 'old routes'
        commands = []

        def run(*command):
            commands.append(command)
            if command[0] == 'kubectl':
                return json.dumps(service if 'service' in command else config)
            if command[-2:] == ('status', '--json'):
                return json.dumps({'BackendState':'Running', 'Self':{'Online':True},
                    'CurrentTailnet':{'MagicDNSSuffix':'tail67beb.ts.net'},
                    'Peer':{'ingress':{'DNSName':check.TARGET+'.', 'Online':True,
                        'TailscaleIPs':['100.100.100.1' if failure != 'peer' else '100.100.100.2']
                                       + (['fd7a:115c:a1e0::1'] if dualstack_peer else [])}}})
            host = command[-1].split('/')[2]
            if host == 'octelium-api.stinkyboi.com':
                protocol = next(value.split(': ', 1)[1] for value in command if value.startswith('content-type: '))
                body = b''
                status = f'grpc-status: {0 if failure == "grpc" else 16}\n'
                if failure == 'duplicate-status':
                    status += 'grpc-status: 0\n'
                if failure == 'native-proto' and protocol == 'application/grpc':
                    protocol += '+proto'
                if failure == 'browser-body' and protocol == 'application/grpc-web+proto':
                    trailer = b'grpc-status: 16\r\n'
                    body = b'\x80' + len(trailer).to_bytes(4, 'big') + trailer
                    status = ''
                if failure == 'parameters':
                    protocol += '; charset=utf-8'
                Path(command[command.index('--output') + 1]).write_bytes(body)
                return f'HTTP/2 200\ncontent-type: {protocol}\n{status}\n200'
            if host == 'harbor.stinkyboi.com':
                realm = 'wrong.example' if failure == 'realm' else host
                return f'HTTP/2 401\nwww-authenticate: Bearer realm="https://{realm}/service/token"\n\n401'
            return 'HTTP/2 503\n\n503' if failure == 'backend' else 'HTTP/2 200\n\n200'

        with patch.object(check, 'run', side_effect=run), contextlib.redirect_stderr(io.StringIO()):
            # Keep binary discovery inside the offline sandbox, including on macOS.
            with tempfile.TemporaryDirectory() as directory:
                binary = Path(directory) / 'Tailscale'
                if app_installed:
                    binary.touch()
                with patch.object(check, 'Path', return_value=binary) as lookup:
                    addresses = check.mesh_addresses()
                app = '/Applications/Tailscale.app/Contents/MacOS/Tailscale'
                lookup.assert_called_once_with(app)
                self.assertIn((app if app_installed else 'tailscale', 'status', '--json'), commands)
            if dualstack_peer:
                self.assertEqual(addresses, {'A':['100.100.100.1'], 'AAAA':[]})
            check.declared_routes()
            for address in addresses['A'] + addresses['AAAA']:
                check.routes(check.inventory(), address)
        return commands

    def test_installed_macos_client_is_preferred(self):
        self.exercise(app_installed=True)

    def test_readiness_uses_real_host_tls_and_rejects_wrong_mesh_or_upstreams(self):
        commands = self.exercise()
        self.assertEqual(commands[0], ('kubectl', '-n', 'traefik', 'get', 'service', 'traefik-private', '-o', 'json'))
        probes = [command for command in commands if command[0] == 'curl']
        self.assertEqual(len(probes), len(check.inventory()['hostnames']) + 1)
        self.assertEqual(sum('https://immich.stinkyboi.com/' in command for command in probes), 1)
        self.assertTrue(all('--connect-to' in command and '--disable' in command and '--insecure' not in command
                            for command in probes))
        for failure in ('hostname', 'unpublished', 'config', 'grpc', 'realm', 'backend', 'address', 'peer'):
            with self.subTest(failure=failure), self.assertRaises(RuntimeError):
                self.exercise(failure)

    def test_ipv4_service_does_not_publish_dualstack_peers_unsupported_ipv6(self):
        commands = self.exercise(dualstack_peer=True)
        probes = [command for command in commands if command[0] == 'curl']
        self.assertEqual(len(probes), len(check.inventory()['hostnames']) + 1)
        self.assertTrue(all(command[command.index('--connect-to') + 1].endswith(':100.100.100.1:443')
                            for command in probes))

    def test_api_parser_accepts_protocol_variants_and_rejects_conflicting_status(self):
        for response in ('native-proto', 'browser-body', 'parameters'):
            with self.subTest(response=response):
                self.exercise(response)
        with self.assertRaisesRegex(RuntimeError, 'authentication probes'):
            self.exercise('duplicate-status')

    def test_execute_checks_reviewed_main_before_readiness(self):
        with patch.object(sys, 'argv', ['check', '--retire-private', '--execute', '--expected-sha', 'a'*40,
                                        '--evidence', '/private/tmp/cutover-evidence.json']), \
                patch.object(check, 'verify_main', side_effect=RuntimeError('main differs')) as verify, \
                patch.object(check, 'mesh_addresses') as readiness:
            with self.assertRaisesRegex(RuntimeError, 'main differs'):
                check.main()
            verify.assert_called_once_with('a'*40)
            readiness.assert_not_called()

    def test_affine_500_502_and_503_require_explicit_source_and_live_suspension(self):
        source = {'kind':'Deployment', 'metadata':{'name':'affine'}, 'spec':{'replicas':0}}
        live = {'metadata':{'name':'affine','namespace':'affine'},'spec':{'replicas':0},'status':{'replicas':0}}
        cases = [(source, live, True), (source, {key:value for key,value in live.items() if key != 'status'}, True)]
        for target, fields in ((source, {'kind':['StatefulSet',None], 'metadata':[{'name':'other'},{}],
                                        'spec':[{'replicas':value} for value in (1,None,'0',False)]}),
                               (live, {'metadata':[{'name':'other','namespace':'affine'}, {'name':'affine','namespace':'other'},{}],
                                       'spec':[{'replicas':value} for value in (1,None,'0',False)],
                                       'status':[{'replicas':1}, {'replicas':'0'}]})):
            for field, values in fields.items():
                for value in values:
                    changed = dict(target, **{field:value})
                    cases.append((changed if target is source else source, changed if target is live else live, False))
        for status in (500, 502, 503):
            for desired, actual, accepted in cases:
                with self.subTest(status=status, desired=desired, actual=actual), patch.object(check, 'run',
                        side_effect=[json.dumps(desired), json.dumps(actual)]), patch.object(check, 'probe', return_value=(status, [])), \
                        contextlib.redirect_stderr(io.StringIO()):
                    if accepted:
                        check.routes({'hostnames':['affine.stinkyboi.com']}, '100.100.100.1')
                    else:
                        with self.assertRaisesRegex(RuntimeError, 'readiness failed'):
                            check.routes({'hostnames':['affine.stinkyboi.com']}, '100.100.100.1')
            for responses in ([RuntimeError('source read failed')], [json.dumps(source), RuntimeError('live read failed')]):
                with self.subTest(status=status, failure=responses), patch.object(check, 'run', side_effect=responses), \
                        patch.object(check, 'probe', return_value=(status, [])), \
                    self.assertRaisesRegex(RuntimeError, 'read failed'):
                    check.routes({'hostnames':['affine.stinkyboi.com']})

    def test_openclaw_502_requires_explicit_source_and_live_suspension(self):
        source = {'controllers':{'openclaw':{'replicas':0}}}
        live = {'metadata':{'name':'openclaw','namespace':'ai'},'spec':{'replicas':0},
                'status':{'replicas':0}}
        empty = {'kind':'List', 'items':[
            {'kind':'EndpointSlice', 'metadata':{'namespace':'ai', 'labels':{
                'kubernetes.io/service-name':'openclaw'}}, 'endpoints':None}]}
        with patch.object(check, 'run', side_effect=[json.dumps(source), json.dumps(live), json.dumps(empty)]) as run, \
                patch.object(check, 'probe', return_value=(502, [])), contextlib.redirect_stderr(io.StringIO()):
            check.routes({'hostnames':['openclaw.stinkyboi.com']}, '100.100.100.1')
        self.assertEqual(run.call_args_list[0].args,
                         ('yq', '-o=json', '.', str(ROOT/'clusters/homelab/apps/openclaw/values.yaml')))
        self.assertEqual(run.call_args_list[1].args,
                         ('kubectl', '-n', 'ai', 'get', 'deployment', 'openclaw', '-o', 'json'))
        self.assertEqual(run.call_args_list[2].args,
                         ('kubectl', '-n', 'ai', 'get', 'endpointslices', '-l',
                          'kubernetes.io/service-name=openclaw', '-o', 'json'))

        invalid_sources = (None, {}, {'controllers':None}, {'controllers':{}},
                           {'controllers':{'openclaw':None}},
                           *({'controllers':{'openclaw':{'replicas':value}}}
                             for value in (1, None, '0', False)))
        for desired in invalid_sources:
            with self.subTest(source=desired), patch.object(check, 'run', return_value=json.dumps(desired)) as run, \
                    patch.object(check, 'probe', return_value=(502, [])), \
                self.assertRaisesRegex(RuntimeError, 'readiness failed'):
                check.routes({'hostnames':['openclaw.stinkyboi.com']})
                run.assert_called_once()

        invalid_live = (
            {**live, 'metadata':{'name':'other','namespace':'ai'}},
            {**live, 'metadata':{'name':'openclaw','namespace':'other'}},
            *({**live, 'spec':{'replicas':value}} for value in (1, None, '0', False)),
            *({**live, 'status':{'replicas':value}} for value in (1, '0')),
        )
        for actual in invalid_live:
            with self.subTest(live=actual), patch.object(check, 'run',
                    side_effect=[json.dumps(source), json.dumps(actual)]), \
                    patch.object(check, 'probe', return_value=(502, [])), \
                self.assertRaisesRegex(RuntimeError, 'readiness failed'):
                check.routes({'hostnames':['openclaw.stinkyboi.com']})

        for endpoints in ({'kind':'List', 'items':[]},
                          {'kind':'List', 'items':[
                              {'kind':'EndpointSlice', 'metadata':{'namespace':'ai', 'labels':{
                                  'kubernetes.io/service-name':'openclaw'}},
                               'endpoints':[{'addresses':['10.0.0.1']}]}]},
                          {'kind':'List', 'items':[
                              {'kind':'EndpointSlice', 'metadata':{'namespace':'ai', 'labels':{
                                  'kubernetes.io/service-name':'other'}}, 'endpoints':None}]},
                          {'kind':'List', 'items':[{'kind':'EndpointSlice', 'metadata':None, 'endpoints':None}]},
                          {'kind':'List', 'items':[{'kind':'EndpointSlice', 'metadata':{'namespace':'ai',
                              'labels':None}, 'endpoints':None}]}):
            with self.subTest(endpoints=endpoints), patch.object(check, 'run', side_effect=[
                    json.dumps(source), json.dumps(live), json.dumps(endpoints)]), \
                    patch.object(check, 'probe', return_value=(502, [])), \
                self.assertRaisesRegex(RuntimeError, 'readiness failed'):
                check.routes({'hostnames':['openclaw.stinkyboi.com']})

        for responses in ([RuntimeError('source read failed')], [json.dumps(source), RuntimeError('live read failed')],
                          [json.dumps(source), json.dumps(live), RuntimeError('endpoint read failed')]):
            with self.subTest(failure=responses), patch.object(check, 'run', side_effect=responses), \
                    patch.object(check, 'probe', return_value=(502, [])), \
                self.assertRaisesRegex(RuntimeError, 'read failed'):
                check.routes({'hostnames':['openclaw.stinkyboi.com']})

    def test_openclaw_500_requires_suspension(self):
        for suspended in (False, True):
            with self.subTest(suspended=suspended), patch.object(check, 'probe', return_value=(500, [])), \
                    patch.object(check, 'openclaw_suspended', return_value=suspended) as guard, \
                    contextlib.redirect_stderr(io.StringIO()):
                if suspended:
                    check.routes({'hostnames':['openclaw.stinkyboi.com']})
                else:
                    with self.assertRaisesRegex(RuntimeError, 'readiness failed'):
                        check.routes({'hostnames':['openclaw.stinkyboi.com']})
                guard.assert_called_once()

    def dispatcharr_fixture(self):
        selector = {"app.kubernetes.io/controller": "dispatcharr", "app.kubernetes.io/instance": "dispatcharr",
                    "app.kubernetes.io/name": "dispatcharr"}
        return {
            "values.yaml": 0,
            "pods": {"kind": "List", "items": []},
            "routes.yaml": {"router": {"entryPoints": ["websecure"], "rule": "Host(`dispatcharr.stinkyboi.com`)",
                                       "service": "dispatcharr", "tls": {}},
                            "servers": [{"url": "http://dispatcharr.media.svc.cluster.local:9191"}]},
            "service": {"kind": "Service", "metadata": {"namespace": "media", "name": "dispatcharr", "uid": "service-uid"},
                        "spec": {"selector": selector, "ports": [{"port": 9191, "targetPort": 9191, "protocol": "TCP"}]}},
            "deployment": {"kind": "Deployment", "metadata": {"namespace": "media", "name": "dispatcharr",
                                                              "uid": "deployment-uid", "generation": 10},
                           "spec": {"selector": {"matchLabels": dict(selector)}, "replicas": 0},
                           "status": {"observedGeneration": 10}},
            "endpointslices": {"kind": "List", "items": [{"kind": "EndpointSlice", "endpoints": None,
                    "metadata": {"namespace": "media", "labels": {"kubernetes.io/service-name": "dispatcharr"},
                                 "ownerReferences": [{"apiVersion": "v1", "kind": "Service", "name": "dispatcharr",
                                                      "uid": "service-uid", "controller": True}]}}]},
        }

    def dispatcharr_command(self, responses, *args):
        if args[0] == "yq":
            return json.dumps(responses[Path(args[-1]).name])
        self.assertEqual(args[:4], ("kubectl", "-n", "media", "get"))
        name = args[4]
        target = ("-l", "kubernetes.io/service-name=dispatcharr") if name == "endpointslices" else ("dispatcharr",)
        if name == "pods":
            target = ("-l", ("app.kubernetes.io/controller=dispatcharr,app.kubernetes.io/instance=dispatcharr,"
                             "app.kubernetes.io/name=dispatcharr"))
        self.assertEqual(args[5:], (*target, "-o", "json"))
        return json.dumps(responses[name])

    def test_dispatcharr_503_is_reported_as_paused_only_by_routine_check(self):
        dispatcharr = "dispatcharr.stinkyboi.com"
        other = "n8n.stinkyboi.com"
        response = self.dispatcharr_fixture()

        def commands(*args):
            return self.dispatcharr_command(response, *args)

        with tempfile.TemporaryDirectory() as directory:
            evidence = Path(directory) / "evidence.json"
            evidence.write_text('{"previous_ttl_seconds": 60}\n')
            for flags, routine in (
                (["--check"], True),
                (["--retire-private", "--check"], False),
                (["--retire-private", "--execute", "--expected-sha", "a" * 40, "--evidence", str(evidence)], False),
            ):
                log = io.StringIO()
                with self.subTest(flags=flags), patch.object(sys, "argv", ["check", *flags]), \
                        patch.object(check, "mesh_addresses", return_value={"A": ["100.100.100.1"], "AAAA": []}), \
                        patch.object(check, "declared_routes") as declared, \
                        patch.object(check, "active_names", return_value=[dispatcharr, other]), \
                        patch.object(check, "verify_main"), \
                        patch.object(check, "validate_retirement_evidence", return_value="100.100.100.2"), \
                        patch.object(check, "previous_ttl", return_value=60), \
                        patch.object(check, "verify_private_dns") as verify_dns, \
                        patch.object(check, "run", side_effect=commands) as run, \
                        patch.object(check, "probe", side_effect=[(503, []), (200, [])]) as probe, \
                        contextlib.redirect_stderr(log):
                    if routine:
                        check.main()
                        self.assertIn(f"intentionally paused backend: {dispatcharr}: HTTP 503", log.getvalue())
                        self.assertIn(f"Verified mesh TLS route: {other}", log.getvalue())
                        self.assertEqual(probe.call_count, 2)
                    else:
                        with self.assertRaisesRegex(RuntimeError, r"dispatcharr[.]stinkyboi[.]com: HTTP 503"):
                            check.main()
                        self.assertEqual(probe.call_count, 1)
                        self.assertNotIn("intentionally paused", log.getvalue())
                        run.assert_not_called()
                    declared.assert_called_once()
                    verify_dns.assert_not_called()

        response["endpointslices"]["items"][0]["endpoints"] = []
        with patch.object(check, "run", side_effect=commands):
            self.assertTrue(check.backend_suspended("dispatcharr"))

    def test_dispatcharr_pause_rejects_reactivation_and_mismatched_backend(self):
        original = self.dispatcharr_fixture()
        deleting = {"deletionTimestamp": "2026-12-06T00:00:00Z"}
        changes = (
            ("positive source replicas", lambda responses: responses.update({"values.yaml": 1})),
            ("non-integer source replicas", lambda responses: responses.update({"values.yaml": False})),
            ("Pod terminating", lambda responses: responses["pods"]["items"].append({"metadata": deleting})),
            ("missing Pod inventory", lambda responses: responses["pods"].pop("items")),
            ("wrong route", lambda responses: responses["routes.yaml"]["router"].update(service="other")),
            ("live desired replicas", lambda responses: responses["deployment"]["spec"].update(replicas=1)),
            ("live actual replicas", lambda responses: responses["deployment"]["status"].update(replicas=1)),
            ("live ready replicas", lambda responses: responses["deployment"]["status"].update(readyReplicas=1)),
            ("unobserved Deployment", lambda responses: responses["deployment"]["status"].update(observedGeneration=9)),
            ("terminating Deployment", lambda responses: responses["deployment"]["metadata"].update(deleting)),
            ("wrong service namespace", lambda responses: responses["service"]["metadata"].update(namespace="other")),
            ("wrong service port", lambda responses: responses["service"]["spec"]["ports"][0].update(targetPort=9192)),
            ("wrong backend selector", lambda responses: responses["service"]["spec"]["selector"].update(other="app")),
            ("terminating Service", lambda responses: responses["service"]["metadata"].update(deleting)),
            ("missing EndpointSlice", lambda responses: responses["endpointslices"].update(items=[])),
            ("missing endpoints field", lambda responses: responses["endpointslices"]["items"][0].pop("endpoints")),
            ("stale Service owner", lambda responses: responses["endpointslices"]["items"][0]["metadata"]["ownerReferences"][0].update(uid="old-uid")),
            ("wrong EndpointSlice namespace", lambda responses: responses["endpointslices"]["items"][0]["metadata"].update(namespace="other")),
            ("terminating EndpointSlice", lambda responses: responses["endpointslices"]["items"][0]["metadata"].update(deleting)),
            ("still draining", lambda responses: responses["endpointslices"]["items"][0].update(endpoints=[{"conditions": {"ready": False}}])),
        )
        hosts = {"hostnames": ["dispatcharr.stinkyboi.com"]}
        for label, change in changes:
            for status in (502, 503):
                responses = copy.deepcopy(original)
                change(responses)
                with self.subTest(label=label, status=status), patch.object(check, "run", side_effect=lambda *args, responses=responses: self.dispatcharr_command(responses, *args)), \
                        patch.object(check, "probe", return_value=(status, [])), \
                        self.assertRaisesRegex(RuntimeError, f"HTTP {status}"):
                    check.routes(hosts, "100.100.100.1", routine_check=True)
        for host, status in (("dispatcharr", 500), ("dispatcharr", 504), ("n8n", 502), ("n8n", 503)):
            with self.subTest(host=host, status=status), patch.object(check, "probe", return_value=(status, [])), \
                    patch.object(check, "backend_suspended") as guard:
                with self.assertRaises(RuntimeError):
                    check.routes({"hostnames": [f"{host}.stinkyboi.com"]}, routine_check=True)
                guard.assert_not_called()

    def test_capacity_pause_uses_each_exact_service_and_route(self):
        for app, port in (("dispatcharr", 9191), ("bazarr", 6767), ("cleanuparr", 11011),
                          ("maintainerr", 6246), ("immich", 2283), ("radarr", 7878), ("sonarr", 8989)):
            namespace = "immich" if app == "immich" else "media"
            host = app + ".stinkyboi.com"
            data = json.loads(json.dumps(self.dispatcharr_fixture()).replace("dispatcharr", app).replace("media", namespace))
            service = data["service"]["spec"]
            service["ports"][0].update(port=port, targetPort="http" if app == "immich" else port)
            if app == "immich":
                service["selector"] = {"app.kubernetes.io/name": app}
                data["deployment"]["spec"]["selector"]["matchLabels"] = service["selector"]
                data["server.yaml"] = {"kind": "Deployment", "metadata": {"name": app, "namespace": namespace},
                                       "spec": {"replicas": 0}}

            def commands(*args, app=app, data=data, namespace=namespace):
                if args[0] == "yq":
                    path = Path(args[-1])
                    if path.name == "routes.yaml":
                        return subprocess.check_output(args, text=True)
                    self.assertEqual(path.parent.name, app)
                    return json.dumps(data[path.name])
                self.assertEqual(args[:4], ("kubectl", "-n", namespace, "get"))
                resource = args[4]
                if resource == "endpointslices":
                    self.assertEqual(args[5:7], ("-l", f"kubernetes.io/service-name={app}"))
                elif resource != "pods":
                    self.assertEqual(args[5], app)
                return json.dumps(data[resource])

            for status in (502, 503):
                with self.subTest(app=app, status=status), patch.object(check, "run", side_effect=commands), \
                        patch.object(check, "probe", return_value=(status, [])), contextlib.redirect_stderr(io.StringIO()):
                    check.routes({"hostnames": [host]}, routine_check=True)
                    with self.assertRaisesRegex(RuntimeError, f"HTTP {status}"):
                        check.routes({"hostnames": [host]})
                    data["deployment"]["spec"]["replicas"] = 1
                    with self.assertRaisesRegex(RuntimeError, f"HTTP {status}"):
                        check.routes({"hostnames": [host]}, routine_check=True)
                    data["deployment"]["spec"]["replicas"] = 0

    def test_routine_check_probes_later_hosts_without_hiding_failures(self):
        output = io.StringIO()
        with patch.object(check, "probe", side_effect=[(502, []), (200, []), (504, [])]) as probe, \
                contextlib.redirect_stderr(output), self.assertRaises(RuntimeError) as error:
            check.routes({"hostnames": [check.OCE_NAMES[1], "kagent.stinkyboi.com", "n8n.stinkyboi.com"]},
                         routine_check=True)
        self.assertEqual(probe.call_count, 3)
        self.assertIn(check.OCE_NAMES[1] + ": HTTP 502", str(error.exception))
        self.assertIn("n8n.stinkyboi.com: HTTP 504", str(error.exception))
        self.assertIn("Verified mesh TLS route: kagent.stinkyboi.com", output.getvalue())

    def test_suspension_exception_does_not_allow_other_apps_or_other_5xx(self):
        for host in ('affine', 'openclaw', 'dispatcharr', 'n8n', 'fleet', 'harbor'):
            for status in (500, 502, 503, 504):
                if (host == 'affine' and status in (500, 502, 503)) or (host == 'openclaw' and status in (500, 502)):
                    continue
                with self.subTest(host=host, status=status), patch.object(check, 'probe', return_value=(status, [])), \
                        patch.object(check, 'affine_suspended') as affine, \
                        patch.object(check, 'openclaw_suspended') as openclaw:
                    with self.assertRaisesRegex(RuntimeError, 'readiness failed'):
                        check.routes({'hostnames':[f'{host}.stinkyboi.com']})
                    affine.assert_not_called()
                    openclaw.assert_not_called()

    def test_oce_agent_probe_matches_route_and_rejects_edge_404(self):
        name = '*.agents.oce.stinkyboi.com'
        child = 'agent-' + '0' * 32 + '.agents.oce.stinkyboi.com'
        for status in (200, 401, 403):
            with self.subTest(status=status), patch.object(check, 'probe', return_value=(status, [])) as probe, \
                    contextlib.redirect_stderr(io.StringIO()):
                check.routes({'hostnames':[name]}, '100.100.100.1')
                probe.assert_called_once_with(child, '100.100.100.1', '/')
        for status in (404, 502):
            with self.subTest(status=status), patch.object(check, 'probe', return_value=(status, [])) as probe:
                with self.assertRaisesRegex(RuntimeError, 'readiness failed'):
                    check.routes({'hostnames':[name]}, '100.100.100.1')
                probe.assert_called_once_with(child, '100.100.100.1', '/')
        with patch.object(check, 'probe', return_value=(404, [])) as probe, contextlib.redirect_stderr(io.StringIO()):
            check.routes({'hostnames':['*.cordium.stinkyboi.com']}, '100.100.100.1')
            probe.assert_called_once_with('dns-preflight.cordium.stinkyboi.com', '100.100.100.1', '/')

    def test_retirement_route_check_excludes_staged_oce_backends(self):
        value = check.inventory()
        for args, expected in ((['--check'], len(check.active_names(value))),
                               (['--retire-private', '--check'], len(check.active_names(value, migration_only=True)))):
            with self.subTest(args=args), patch.object(sys, 'argv', ['check', *args]), \
                    patch.object(check, 'mesh_addresses', return_value={'A':['100.100.100.1'], 'AAAA':[]}), \
                    patch.object(check, 'declared_routes'), patch.object(check, 'routes') as routes:
                check.main()
                self.assertEqual(len(routes.call_args.args[0]['hostnames']), expected)
                self.assertEqual(routes.call_args.args[1], '100.100.100.1')
        with patch.object(check, 'run'), patch.object(check.socket, 'getaddrinfo',
                return_value=[(None,None,None,None,('100.100.100.1',443))]) as dns, \
                patch.object(check, 'routes') as routes, contextlib.redirect_stderr(io.StringIO()):
            check.verify_private_dns(value, {'A':['100.100.100.1'], 'AAAA':[]}, '100.100.100.2')
            self.assertEqual(dns.call_count, len(check.active_names(value)))
            self.assertEqual(routes.call_args.args[0]['hostnames'],
                             check.active_names(value, migration_only=True))

    def test_private_preflight_requires_direct_and_normal_client_dns_without_connection_override(self):
        commands = []
        addresses = {'A':['100.100.100.1'], 'AAAA':[]}
        def run(*command):
            commands.append(command)
            return 'HTTP/2 200\n\n200'
        value = {'hostnames':['stinkyboi.com', '*.cordium.stinkyboi.com'], 'retired_hostnames':[],
                 'retired_private_hostnames':[]}
        with patch.object(check, 'run', side_effect=run), patch.object(check.socket, 'getaddrinfo',
                return_value=[(None,None,None,None,('100.100.100.1',443))]), contextlib.redirect_stderr(io.StringIO()):
            check.verify_private_dns(value, addresses, '100.100.100.2')
        self.assertEqual(commands[0][-2:], ('--server', '100.100.100.2'))
        probes = [command for command in commands if command[0] == 'curl']
        self.assertEqual(len(probes), 2)
        self.assertNotIn('--connect-to', probes[0])
        with patch.object(check, 'run', side_effect=run), patch.object(check.socket, 'getaddrinfo',
                return_value=[(None,None,None,None,('104.16.1.2',443))]), self.assertRaisesRegex(RuntimeError, 'does not match'):
            check.verify_private_dns(value, addresses, '100.100.100.2')


class RetirementEvidence(unittest.TestCase):
    def test_authoritative_answer_parser_requires_aa_and_valid_owner(self):
        header = ';; ->>HEADER<<- opcode: QUERY, status: NOERROR, id: 1\n;; flags: qr aa; QUERY: 1, ANSWER: 1, AUTHORITY: 0\n'
        answer = ';; ANSWER SECTION:\nportal.stinkyboi.com. 60 IN A 100.99.16.74\n'
        with patch.object(check, 'run', return_value=header + answer):
            self.assertEqual(check.public_answers('mock.ns.cloudflare.com.', 'portal.stinkyboi.com', 'A'),
                             [('portal.stinkyboi.com', 'A', '100.99.16.74', 60)])
            self.assertEqual(check.answers('mock.ns.cloudflare.com.', 'portal.stinkyboi.com', 'A'),
                             [('A', '100.99.16.74', 60)])
        nodata = header.replace('ANSWER: 1', 'ANSWER: 0')
        with patch.object(check, 'run', return_value=nodata):
            self.assertEqual(check.answers('mock.ns.cloudflare.com.', 'portal.stinkyboi.com', 'A'), [])
        for response in (header.replace('qr aa', 'qr') + answer,
                         header.replace('qr aa', 'qr aa tc') + answer,
                         header.replace('NOERROR', 'SERVFAIL') + answer,
                         header + answer.replace('portal.stinkyboi.com.', 'wrong.stinkyboi.com.'),
                         header + answer.replace('60 IN A', 'invalid'), header,
                         nodata + answer, ''):
            with self.subTest(response=response), patch.object(check, 'run', return_value=response), \
                    self.assertRaises(RuntimeError):
                check.answers('mock.ns.cloudflare.com.', 'portal.stinkyboi.com', 'A')

    def test_previous_ttl_accepts_authoritative_nodata_and_rejects_failed_dns(self):
        nodata = ';; ->>HEADER<<- opcode: QUERY, status: NOERROR, id: 1\n;; flags: qr aa; QUERY: 1, ANSWER: 0, AUTHORITY: 1\n'
        with patch.object(check, 'authoritative_servers', return_value=['mock.ns.cloudflare.com.']), \
                patch.object(check, 'run', return_value=nodata):
            self.assertEqual(check.previous_ttl(check.inventory()), 0)
        for response in ('', nodata.replace('NOERROR', 'SERVFAIL'), nodata.replace('qr aa', 'qr')):
            with self.subTest(response=response), patch.object(check, 'authoritative_servers',
                    return_value=['mock.ns.cloudflare.com.']), patch.object(check, 'run', return_value=response), \
                    self.assertRaises(RuntimeError):
                check.previous_ttl(check.inventory())

    def test_cloudflare_zone_nameservers_match_parent_delegation(self):
        referral = (';; ->>HEADER<<- opcode: QUERY, status: NOERROR, id: 1\n'
                    ';; flags: qr; QUERY: 1, ANSWER: 0, AUTHORITY: 2\n'
                    ';; AUTHORITY SECTION:\n'
                    'stinkyboi.com. 172800 IN NS ursula.ns.cloudflare.com.\n'
                    'stinkyboi.com. 172800 IN NS armando.ns.cloudflare.com.\n')
        with patch.object(check, 'run', return_value=referral):
            self.assertEqual(check.authoritative_servers(),
                             ['armando.ns.cloudflare.com.', 'ursula.ns.cloudflare.com.'])
            check.verify_zone_nameservers(['URSULA.ns.cloudflare.com', 'armando.ns.cloudflare.com.'])
            for names in ([], ['ursula.ns.cloudflare.com'],
                          ['ursula.ns.cloudflare.com', 'wrong.ns.cloudflare.com'],
                          ['ursula.ns.cloudflare.com', 'ursula.ns.cloudflare.com']):
                with self.subTest(names=names), self.assertRaises(RuntimeError):
                    check.verify_zone_nameservers(names)
        for response in ('', referral.replace('NOERROR', 'SERVFAIL'),
                         referral.replace('flags: qr;', 'flags: qr tc;'),
                         referral.replace('AUTHORITY: 2', 'AUTHORITY: 3'),
                         referral.replace('stinkyboi.com. 172800', 'other.com. 172800')):
            with self.subTest(response=response), patch.object(check, 'run', return_value=response), \
                    self.assertRaises(RuntimeError):
                check.authoritative_servers()

    def evidence(self):
        value = check.inventory()
        names = check.retirement_names(value)
        return {
            'reviewed_main_sha': 'a' * 40,
            'resolver_ip': '100.100.100.2',
            'owner_tailnet_dns_confirmed': True,
            'normal_client_dns_confirmed': True,
            'critical_paths_confirmed': {
                'fleet_setup_denied': True, 'harbor_node_pulls': True,
                'native_api': True, 'cordium_reconnect': True, 'public_callbacks': True,
            },
            'off_tailnet': {name: 'migrated' for name in names},
            'previous_ttl_seconds': 300,
            'checked_names': names,
            'baseline_records': [
                {'id': f'record-{index}', 'name': host, 'type': 'A',
                 'content': '100.100.100.1', 'proxied': False, 'ttl': 60}
                for index, host in enumerate(names)
            ],
        }

    def test_evidence_is_exact_and_requires_all_cutover_decisions(self):
        value = check.inventory()
        evidence = self.evidence()
        self.assertEqual(check.validate_retirement_evidence(evidence, value, 'a' * 40),
                         '100.100.100.2')
        for key, replacement in (
            ('reviewed_main_sha', 'b' * 40), ('owner_tailnet_dns_confirmed', False),
            ('normal_client_dns_confirmed', False), ('resolver_ip', '8.8.8.8'),
            ('previous_ttl_seconds', 0),
            ('critical_paths_confirmed', {'fleet_setup_denied': True}),
            ('off_tailnet', {'*.cordium.stinkyboi.com': 'migrated'}),
            ('off_tailnet', {**evidence['off_tailnet'], 'stinkyboi.com': 'accepted_loss'}),
            ('checked_names', value['hostnames']),
            ('checked_names', check.retirement_names(value)[:-1]),
        ):
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                check.validate_retirement_evidence({**evidence, key: replacement}, value, 'a' * 40)
        for record in ({**evidence['baseline_records'][0], 'name': 'mastodon.stinkyboi.com'},
                       {**evidence['baseline_records'][0], 'name': 'stinkyboi.com'},
                       {**evidence['baseline_records'][0], 'type': 'TXT'}):
            with self.subTest(record=record), self.assertRaises(RuntimeError):
                check.validate_retirement_evidence(
                    {**evidence, 'baseline_records': [record] + evidence['baseline_records'][1:]},
                    value, 'a' * 40)
        self.assertEqual(check.validate_retirement_evidence(
            {**evidence, 'baseline_records': evidence['baseline_records'][:-1]}, value, 'a' * 40),
            '100.100.100.2')
        self.assertEqual(check.validate_retirement_evidence(
            {**evidence, 'baseline_records': [], 'previous_ttl_seconds': 0}, value, 'a' * 40),
            '100.100.100.2')
        with self.assertRaisesRegex(RuntimeError, 'measured old TTL'):
            check.validate_retirement_evidence({**evidence, 'previous_ttl_seconds': 0}, value, 'a' * 40)

    def test_execute_rejects_a_public_ttl_above_the_saved_baseline(self):
        with tempfile.TemporaryDirectory() as directory:
            evidence_file = Path(directory)/'evidence.json'
            evidence_file.write_text(json.dumps(self.evidence()))
            with patch.object(sys, 'argv', ['check', '--retire-private', '--execute',
                                            '--expected-sha', 'a'*40, '--evidence', str(evidence_file)]), \
                    patch.object(check, 'verify_main'), patch.object(check, 'previous_ttl', return_value=301), \
                    patch.object(check, 'mesh_addresses') as mesh:
                with self.assertRaisesRegex(RuntimeError, 'exceeds the saved baseline'):
                    check.main()
                mesh.assert_not_called()


class DNS(unittest.TestCase):
    def exercise(self, execute=False, failure=None, already=False, retry=False,
                 missing=False, empty_baseline=False):
        with tempfile.TemporaryDirectory(prefix='private-dns-test-') as directory:
            base = Path(directory)
            repo = base/'repo'
            script = repo/'scripts/tailscale-private-dns.sh'
            script.parent.mkdir(parents=True)
            shutil.copyfile(ROOT/'scripts/tailscale-private-dns.sh', script)
            (repo/'scripts/config').mkdir()
            shutil.copyfile(ROOT/'scripts/config/tailscale-private-dns.json', repo/'scripts/config/tailscale-private-dns.json')
            inventory = check.inventory()
            initial = {}
            for index, host in enumerate(inventory['hostnames']):
                initial[host] = [] if (empty_baseline and host != 'stinkyboi.com') or (missing and index == 26) else [
                    {'id': f'a-{index}', 'name': host, 'type': 'A',
                     'content': '100.100.100.1', 'proxied': False, 'ttl': 60}]
            if not empty_baseline:
                for kind, ident, content in (('AAAA', 'v6', 'fd7a:115c:a1e0::1'),
                                             ('CNAME', 'alias', 'old.cfargotunnel.com')):
                    host = inventory['hostnames'][1 if kind == 'AAAA' else 2]
                    initial[host].append({'id': ident, 'name': host, 'type': kind,
                                          'content': content, 'proxied': kind == 'CNAME', 'ttl': 60})
            initial['stinkyboi.com'].extend([
                {'id': 'keep-txt', 'name': 'stinkyboi.com', 'type': 'TXT', 'content': 'dummy-private-value'},
                {'id': 'keep-mx', 'name': 'stinkyboi.com', 'type': 'MX', 'content': 'mail.example'},
                {'id': 'keep-caa', 'name': 'stinkyboi.com', 'type': 'CAA', 'content': 'issue letsencrypt.org'},
                {'id': 'keep-ns', 'name': 'stinkyboi.com', 'type': 'NS', 'content': 'a.ns.cloudflare.com'},
                {'id': 'keep-soa', 'name': 'stinkyboi.com', 'type': 'SOA', 'content': 'a.ns.cloudflare.com'},
            ])
            initial['argocd.stinkyboi.com'].append(
                {'id': 'keep-target-txt', 'name': 'argocd.stinkyboi.com', 'type': 'TXT', 'content': 'retain'})
            for index, host in enumerate(inventory['retired_hostnames']):
                initial[host] = [{'id': f'legacy-{index}', 'name': host, 'type': 'CNAME',
                                  'content': 'old.cfargotunnel.com', 'proxied': True, 'ttl': 60}]
            initial['mastodon.stinkyboi.com'] = [
                {'id': 'public', 'name': 'mastodon.stinkyboi.com', 'type': 'A', 'content': '192.0.2.10'}]
            for index in range(110):
                host = f'unrelated-{index}.stinkyboi.com'
                initial[host] = [{'id': f'unrelated-{index}', 'name': host, 'type': 'A', 'content': '192.0.2.10'}]
            if failure in ('wildcard', 'cname'):
                initial['*.stinkyboi.com'] = [
                    {'id': 'public-wildcard', 'name': '*.stinkyboi.com',
                     'type': 'CNAME' if failure == 'cname' else 'A', 'content': 'public.example'}]
            if failure == 'delegation':
                initial['cordium.stinkyboi.com'].append(
                    {'id': 'child-ns', 'name': 'cordium.stinkyboi.com', 'type': 'NS', 'content': 'ns.child.example'})
            if failure == 'wildcard-delegation':
                initial['*.stinkyboi.com'] = [
                    {'id': 'wildcard-ns', 'name': '*.stinkyboi.com',
                     'type': 'NS', 'content': 'ns.child.example'}]
            if failure == 'child':
                initial['dns-preflight.cordium.stinkyboi.com'] = [
                    {'id': 'public-child', 'name': 'dns-preflight.cordium.stinkyboi.com',
                     'type': 'A', 'content': '192.0.2.11'}]
            before = json.loads(json.dumps(initial))
            evidence = RetirementEvidence().evidence()
            evidence['baseline_records'] = [
                record for host in check.retirement_names(inventory) for record in initial[host]
                if record['type'] in ('A', 'AAAA', 'CNAME')]
            if empty_baseline:
                evidence['previous_ttl_seconds'] = 0
            evidence_file = base/'cutover-evidence.json'
            evidence_file.write_text(json.dumps(evidence))
            if already:
                for host in check.retirement_names(inventory):
                    initial[host] = [record for record in initial[host]
                                     if record['type'] not in ('A', 'AAAA', 'CNAME')]
            if failure == 'drift':
                initial['sonarr.stinkyboi.com'][0]['content'] = '100.100.100.9'
            state = base/'state.json'
            state.write_text(json.dumps(initial))
            calls = base/'calls.jsonl'
            calls.write_text('')
            binary = base/'bin'
            binary.mkdir()
            fake = r'''
import json, sys
from pathlib import Path
from urllib.parse import urlparse, parse_qs
BASE = Path(BASE_VALUE)
args = sys.argv[1:]
name = Path(sys.argv[0]).name
failure = FAILURE_VALUE
if name == 'python3':
    import importlib.util
    with (BASE/'calls.jsonl').open('a') as stream: stream.write(json.dumps(['preflight', args]) + '\n')
    if failure in ('ttl-servfail', 'ttl-nonauthoritative') and ('--execute' in args or '--baseline-ttl' in args):
        spec = importlib.util.spec_from_file_location('check', SOURCE_VALUE)
        check = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(check)
        reply = (';; ->>HEADER<<- opcode: QUERY, status: NOERROR, id: 1\n'
                 ';; flags: qr aa; QUERY: 1, ANSWER: 0, AUTHORITY: 0\n')
        reply = reply.replace('NOERROR', 'SERVFAIL') if failure == 'ttl-servfail' else reply.replace('qr aa', 'qr')
        check.verify_main = lambda expected: None
        check.authoritative_servers = lambda: ['mock.ns.cloudflare.com.']
        check.run = lambda *command: reply
        sys.argv = ['check'] + args[args.index('--retire-private'):]
        try:
            check.main()
        except RuntimeError as error:
            print(str(error), file=sys.stderr)
            sys.exit(1)
        sys.exit(2)
    if '--baseline-ttl' in args:
        print('0' if EMPTY_BASELINE else '300')
    if '--inspect-zone' in args or '--zone-name-servers' in args:
        spec = importlib.util.spec_from_file_location('check', SOURCE_VALUE)
        check = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(check)
        if '--zone-name-servers' in args:
            check.authoritative_servers = lambda: (
                ['wrong.ns.cloudflare.com.', 'ursula.ns.cloudflare.com.'] if failure == 'delegation-mismatch' else
                ['ursula.ns.cloudflare.com.', 'armando.ns.cloudflare.com.'])
        else:
            check.authoritative_servers = lambda: ['mock.ns.cloudflare.com.']
            check.public_answers = lambda server, host, kind: (
                [(host, 'A')] if failure == 'authoritative' and host == 'portal.stinkyboi.com' and kind == 'A' else [])
        try:
            if '--zone-name-servers' in args:
                check.verify_zone_nameservers(json.loads(args[args.index('--zone-name-servers') + 1]))
            else:
                check.inspect_public_zone(check.inventory(),
                    json.loads(Path(args[args.index('--inspect-zone') + 1]).read_text()),
                    json.loads(Path(args[args.index('--current') + 1]).read_text()))
        except RuntimeError as error:
            print(str(error), file=sys.stderr)
            sys.exit(1)
    sys.exit(1 if failure == 'preflight' and '--execute' in args else 0)
else:
    supplied_header = sys.stdin.read()
    assert supplied_header == 'Authorization: Bearer fake-secret-must-not-leak\n'
    assert not any('fake-secret-must-not-leak' in arg for arg in args)
    method = args[args.index('-X')+1]
    path = urlparse(args[-1])
    with (BASE/'calls.jsonl').open('a') as stream: stream.write(json.dumps([method, path.path, path.query]) + '\n')
    statefile = BASE/'state.json'
    if path.path.endswith('/zones'):
        result = [{'id':'zone','name':'stinkyboi.com',
                   'name_servers':['ursula.ns.cloudflare.com', 'armando.ns.cloudflare.com']}]
        if failure == 'delegation-incomplete':
            result[0].pop('name_servers')
        info = {'total_count': 1}
    elif method == 'GET':
        state = json.loads(statefile.read_text())
        query = parse_qs(path.query)
        if 'name' in query:
            host = query['name'][0]
            result = state.get(host, [])
            if failure == 'read' and host == 'sonarr.stinkyboi.com':
                sys.exit(22)
            if failure == 'wrong-owner-txt' and host == 'sonarr.stinkyboi.com':
                result = result + [{'id':'wrong-txt','name':'other.stinkyboi.com','type':'TXT','content':'retain'}]
            if failure == 'wrong-owner' and host == 'sonarr.stinkyboi.com':
                result = [{**record, 'name':'other.stinkyboi.com'} for record in result]
            if failure == 'target-race' and host == 'sonarr.stinkyboi.com':
                result = []
            count = len(result) + (1 if failure == 'pagination' else 0)
            info = {'total_count': count}
        else:
            all_records = sorted((record for records in state.values() for record in records), key=lambda record: record['id'])
            page = int(query['page'][0])
            result = all_records[(page - 1) * 100:page * 100]
            if failure == 'zone-duplicate' and page == 1:
                result[0] = dict(result[1])
            total = len(all_records) + (1 if failure == 'zone-pagination' else 0)
            info = {'page':page, 'per_page':100, 'count':len(result), 'total_count':total,
                    'total_pages':(total + 99)//100}
            if failure == 'zone-missing-info':
                del info['total_pages']
            if failure in ('target-content-race', 'target-proxy-race', 'target-ttl-race') and page == info['total_pages']:
                record = state['sonarr.stinkyboi.com'][0]
                field, replacement = {
                    'target-content-race': ('content', '100.100.100.9'),
                    'target-proxy-race': ('proxied', True),
                    'target-ttl-race': ('ttl', 120),
                }[failure]
                record[field] = replacement
                statefile.write_text(json.dumps(state))
    elif method == 'DELETE':
        state = json.loads(statefile.read_text())
        ident = path.path.rsplit('/',1)[1]
        if failure == 'partial' and not (BASE/'failed-once').exists():
            count_file = BASE/'delete-count'
            count = int(count_file.read_text()) if count_file.exists() else 0
            count_file.write_text(str(count + 1))
            if count == 1:
                (BASE/'failed-once').write_text('1')
                sys.exit(22)
        state = {host:[record for record in records if record['id'] != ident]
                 for host, records in state.items()}
        result = {'id':ident}
        info = {'total_count': 1}
        statefile.write_text(json.dumps(state))
    else:
        sys.exit(2)
    print(json.dumps({'success': True, 'result': result, 'result_info': info}))
'''.replace('BASE_VALUE', repr(str(base))).replace('FAILURE_VALUE', repr(failure)).replace(
                'EMPTY_BASELINE', repr(empty_baseline)).replace(
                'SOURCE_VALUE', repr(str(ROOT/'scripts/tailscale-private-dns-check.py')))
            shell = shutil.which('bash')
            self.assertIsNotNone(shell)
            for name, value in (('git', 'a' * 40), ('aws', 'fake-secret-must-not-leak')):
                path = binary/name
                path.write_text(f"#!{shell}\nprintf '%s\\n' {value}\n")
                path.chmod(0o755)
            for name in ('curl', 'python3'):
                path = binary/name
                path.write_text(f'#!{sys.executable} -S\n'+fake)
                path.chmod(0o755)
            environment = dict(os.environ, PATH=str(binary)+os.pathsep+os.environ['PATH'])
            command = ['bash', str(script), '--retire-private']
            if execute:
                command += ['--execute', '--expected-sha', 'a'*40, '--evidence', str(evidence_file)]
            else:
                command += ['--dry-run', '--baseline-out', str(base/'baseline.json')]
            first = subprocess.run(command, env=environment, capture_output=True, text=True, timeout=60, check=False)
            if retry:
                second = subprocess.run(command, env=environment, capture_output=True, text=True, timeout=60, check=False)
                result = (first, second)
            else:
                result = first
            output = ''.join(item.stdout + item.stderr for item in result) if retry else result.stdout + result.stderr
            self.assertNotIn('fake-secret-must-not-leak', output)
            baseline = json.loads((base/'baseline.json').read_text()) if not execute and first.returncode == 0 else None
            return result, before, json.loads(state.read_text()), [
                json.loads(line) for line in calls.read_text().splitlines()], baseline

    def test_dry_run_generates_private_baseline_and_never_writes(self):
        result, before, after, calls, baseline = self.exercise()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(before, after)
        self.assertEqual(baseline['previous_ttl_seconds'], 300)
        names = check.retirement_names(check.inventory())
        self.assertEqual(baseline['checked_names'], names)
        self.assertEqual(set(baseline['off_tailnet']), set(names))
        self.assertTrue(all(decision == '' for decision in baseline['off_tailnet'].values()))
        self.assertEqual(len({item['name'] for item in baseline['baseline_records']}), 26)
        self.assertFalse(baseline['owner_tailnet_dns_confirmed'])
        self.assertFalse(any(call[0] in ('DELETE','PUT','POST') for call in calls))
        queried = [parse_qs(call[2])['name'][0] for call in calls
                   if call[0] == 'GET' and '/dns_records' in call[1] and 'name=' in call[2]]
        self.assertEqual(queried, names)
        self.assertEqual(sum(call[0] == 'GET' and 'page' in parse_qs(call[2]) for call in calls), 2)
        self.assertIn('DRY-RUN delete', result.stdout)
        self.assertNotIn('dummy-private-value', result.stdout + result.stderr)

    def test_execute_deletes_only_exact_address_records_and_is_idempotent(self):
        result, before, after, calls, _ = self.exercise(execute=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('--execute', calls[0][1])
        names = check.inventory()
        for host in check.retirement_names(names):
            self.assertFalse(any(record['type'] in ('A','AAAA','CNAME') for record in after[host]))
        for host in names['retired_hostnames'] + ['mastodon.stinkyboi.com']:
            self.assertEqual(after[host], before[host])
        self.assertEqual(after['stinkyboi.com'], before['stinkyboi.com'])
        self.assertEqual(after['argocd.stinkyboi.com'], [record for record in before['argocd.stinkyboi.com']
                                                          if record['type'] == 'TXT'])
        self.assertEqual(after['unrelated-0.stinkyboi.com'], before['unrelated-0.stinkyboi.com'])
        self.assertEqual(sum(call[0] == 'DELETE' for call in calls), 28)
        self.assertFalse(any(call[0] in ('PUT','POST') for call in calls))
        self.assertIn('All 26 app subdomains', result.stdout)
        result, before, after, calls, _ = self.exercise(execute=True, already=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(sum(call[0] == 'DELETE' for call in calls), 0)

    def test_missing_public_record_and_fully_retired_baseline_are_valid(self):
        result, _, after, calls, _ = self.exercise(execute=True, missing=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(sum(call[0] == 'DELETE' for call in calls), 27)
        self.assertEqual(after['portal.stinkyboi.com'], [])
        result, _, _, calls, _ = self.exercise(execute=True, empty_baseline=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(any(call[0] == 'DELETE' for call in calls))
        preview, _, _, _, baseline = self.exercise(empty_baseline=True)
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertEqual(baseline['previous_ttl_seconds'], 0)
        self.assertEqual(baseline['baseline_records'], [])

    def test_failed_preflight_or_incomplete_or_drifted_snapshot_never_writes(self):
        for failure in ('preflight', 'read', 'pagination', 'drift', 'wrong-owner', 'wrong-owner-txt',
                        'zone-pagination', 'zone-missing-info', 'zone-duplicate', 'target-race',
                        'wildcard', 'cname', 'delegation', 'wildcard-delegation', 'child',
                        'delegation-mismatch', 'delegation-incomplete'):
            with self.subTest(failure=failure):
                result, _, after, calls, _ = self.exercise(execute=True, failure=failure)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(any(call[0] in ('DELETE','PUT','POST') for call in calls))
                self.assertTrue(after)

    def test_partial_failure_retries_from_same_baseline(self):
        (first, second), _, after, calls, _ = self.exercise(execute=True, failure='partial', retry=True)
        self.assertNotEqual(first.returncode, 0)
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual(sum(call[0] == 'DELETE' for call in calls), 29)
        for host in check.retirement_names(check.inventory()):
            self.assertFalse(any(record['type'] in ('A','AAAA','CNAME') for record in after[host]))

    def test_unexplained_authoritative_answer_blocks_before_delete(self):
        result, _, _, calls, _ = self.exercise(execute=True, failure='authoritative', missing=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Unexpected effective public answer source', result.stderr)
        self.assertFalse(any(call[0] == 'DELETE' for call in calls))

    def test_failed_authoritative_ttl_reply_blocks_before_delete(self):
        for failure in ('ttl-servfail', 'ttl-nonauthoritative'):
            with self.subTest(failure=failure):
                result, before, after, calls, _ = self.exercise(execute=True, failure=failure)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('Incomplete authoritative DNS inspection', result.stderr)
                self.assertEqual(after, before)
                self.assertFalse(any(call[0] in ('DELETE', 'PUT', 'POST') for call in calls))

    def test_same_id_target_edit_during_zone_scan_blocks_before_delete(self):
        for failure in ('target-content-race', 'target-proxy-race', 'target-ttl-race'):
            with self.subTest(failure=failure):
                result, _, _, calls, _ = self.exercise(execute=True, failure=failure)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('public target records changed during inspection', result.stderr)
                self.assertFalse(any(call[0] in ('DELETE', 'PUT', 'POST') for call in calls))

    def test_old_publication_cli_is_disabled(self):
        result = subprocess.run(['bash', str(ROOT/'scripts/tailscale-private-dns.sh'), '--dry-run'],
                                capture_output=True, text=True, timeout=5, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('public publication is disabled', result.stderr)
        result = subprocess.run(['bash', str(ROOT/'scripts/tailscale-private-dns.sh'),
                                 '--retire-private', '--dry-run', '--baseline-out',
                                 str(ROOT/'.tailnet-dns-evidence-should-not-exist.json')],
                                capture_output=True, text=True, timeout=5, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('outside the public repository', result.stderr)
        with patch.object(sys, 'argv', ['check', '--retire-hostname', 'old.stinkyboi.com']), \
                contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            check.main()


if __name__ == '__main__':
    unittest.main()

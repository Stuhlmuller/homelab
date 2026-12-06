#!/usr/bin/env python3
"""Check mesh readiness, credential preservation, and exact macOS migration ownership."""
import copy
import importlib.util
import json
import os
from pathlib import Path
import plistlib
import shlex
import ssl
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('desktop', ROOT / 'scripts/multica-desktop-connect.py')
desktop = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(desktop)
ADDRESS = '100.100.10.20'
IPV6 = 'fd7a:115c:a1e0::1234'
ADDRESSES = [ADDRESS, IPV6]
STATUS = {'BackendState': 'Running', 'CurrentTailnet': {'MagicDNSSuffix': desktop.TAILNET},
          'Self': {'ID': 'own-profile', 'UserID': 1, 'Online': True, 'TailscaleIPs': ['100.100.10.21']},
          'Peer': {'ingress': {'DNSName': desktop.INGRESS + '.', 'Online': True, 'TailscaleIPs': ADDRESSES}}}


class MigrationTests(unittest.TestCase):
    def test_resume_changes_no_saved_preferences_or_profile(self):
        stopped = copy.deepcopy(STATUS)
        stopped['BackendState'] = 'Stopped'
        stopped['Self']['Online'] = False
        with patch.object(desktop, 'run', side_effect=[json.dumps(stopped), '', json.dumps(STATUS)]) as run:
            self.assertEqual(desktop.mesh_addresses(True), ADDRESSES)
            self.assertEqual(run.call_args_list[1].args, (desktop.TAILSCALE, 'up'))
        for changed in ('other-tailnet', 'different-owner', 'different-profile', 'stopped'):
            after = copy.deepcopy(STATUS)
            if changed == 'other-tailnet':
                after['CurrentTailnet']['MagicDNSSuffix'] = 'other.ts.net'
            elif changed == 'different-owner':
                after['Self']['UserID'] = 2
            elif changed == 'different-profile':
                after['Self']['ID'] = 'other-profile'
            else:
                after['BackendState'] = 'Stopped'
            with self.subTest(changed=changed), patch.object(desktop, 'run', side_effect=[json.dumps(STATUS), json.dumps(after)]):
                with self.assertRaises(RuntimeError):
                    desktop.mesh_addresses()

    def test_resume_waits_for_same_profile_network_extension(self):
        stopped = copy.deepcopy(STATUS)
        stopped['BackendState'] = 'Stopped'
        stopped['Self']['Online'] = False
        with patch.object(desktop, 'run', side_effect=[json.dumps(stopped), '', json.dumps(stopped), json.dumps(STATUS)]), \
                patch.object(desktop.time, 'sleep') as sleep:
            self.assertEqual(desktop.mesh_addresses(True), ADDRESSES)
            sleep.assert_called_once_with(0.5)

    def test_resume_only_never_migrates_desktop_or_carrier(self):
        with patch.object(desktop.sys, 'argv', ['multica-desktop-connect.py', '--resume-only']), \
             patch.object(desktop.sys, 'platform', 'darwin'), \
             patch.object(desktop.os, 'geteuid', return_value=501), \
             patch.object(desktop, 'mesh_addresses', return_value=ADDRESSES) as mesh, \
             patch.object(desktop, 'migrate') as migrate:
            desktop.main()
            mesh.assert_called_once_with(True)
            migrate.assert_not_called()

    def test_auth_requires_mesh_dns_valid_tls_and_exact_user_without_redirects(self):
        response = SimpleNamespace(status=200, read=lambda _limit: b'{"id":"owner"}')
        connection = Mock()
        connection.getresponse.return_value = response
        resolved = [(2, 1, 6, '', (ADDRESS, 443)), (10, 1, 6, '', (IPV6, 443, 0, 0))]
        with patch.object(desktop.socket, 'getaddrinfo', return_value=resolved), \
             patch.object(desktop.http.client, 'HTTPSConnection', return_value=connection) as factory:
            desktop.authenticated_ready(ADDRESSES, 'fixture-token', 'owner')
            context = factory.call_args.kwargs['context']
            self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
            self.assertTrue(context.check_hostname)
            connection.request.assert_called_with('GET', '/api/me', headers={'Authorization': 'Bearer fixture-token'})
            for status in (301, 401, 403, 500):
                response.status = status
                with self.subTest(status=status), self.assertRaises(RuntimeError):
                    desktop.authenticated_ready(ADDRESSES, 'fixture-token', 'owner')
            response.status = 200
            with self.assertRaises(RuntimeError):
                desktop.authenticated_ready(ADDRESSES, 'fixture-token', 'other-user')
        for invalid in ([], [(2, 1, 6, '', ('1.1.1.1', 443))], resolved + [(2, 1, 6, '', ('1.1.1.1', 443))]):
            with patch.object(desktop.socket, 'getaddrinfo', return_value=invalid):
                with self.assertRaises(RuntimeError):
                    desktop.authenticated_ready(ADDRESSES, 'fixture-token', 'owner')

    def exercise(self, *, auth_failed=False, api_failed=False, conflict=False, canonical=False, footprint=None):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        home = Path(temporary.name)
        profile = home / '.multica'
        target = profile / 'profiles/desktop-multica.stinkyboi.com'
        source = target if canonical else profile / 'profiles/desktop-127.0.0.1-18080'
        source.mkdir(parents=True)
        endpoint = desktop.API if canonical else 'http://127.0.0.1:18080'
        websocket = 'wss://multica.stinkyboi.com/ws' if canonical else 'ws://127.0.0.1:18080/ws'
        credentials = {'server_url': endpoint, 'token': 'fixture-token', 'other': 'preserved'}
        original_credentials = json.dumps(credentials, indent=2) + '\n'
        (source/'config.json').write_text(original_credentials)
        (source/'.desktop-user-id').write_text('owner\n')
        if not canonical:
            target.mkdir()
            (target/'config.json').write_text(json.dumps(dict(server_url=desktop.API, **({'token': 'different-token'} if conflict else {}))))
        original = json.dumps({'apiUrl': endpoint, 'wsUrl': websocket, 'appUrl': 'unchanged'}, indent=2) + '\n'
        (profile/'desktop.json').write_text(original)
        (profile/'desktop.before-octelium.json').write_text('old unrelated backup')
        runner = profile/'octelium-client.py'
        plist = home/'Library/LaunchAgents'/f'{desktop.LABEL}.plist'
        if not canonical:
            runner.write_text(desktop.LABEL)
            plist.parent.mkdir(parents=True)
            plist.write_bytes(plistlib.dumps({'Label': desktop.LABEL, 'ProgramArguments': ['python3', str(runner), '--supervise', 'octelium']}))
        carrier = SimpleNamespace(probe=Mock(return_value=not api_failed), PLIST=home/'system.plist',
                                  MARKER='# homelab-octelium-api-carrier')
        hosts = home/'hosts'
        hosts.write_text('127.0.0.1 localhost\n')
        if footprint == 'plist':
            carrier.PLIST.touch()
        if footprint == 'hosts':
            with hosts.open('a') as entries:
                entries.write(f'127.0.0.1 octelium-api.stinkyboi.com {carrier.MARKER}\n')

        commands = home/'commands'
        tools = home/'bin'
        tools.mkdir()
        for name, body in (
            ('launchctl', f'if [ "$1" = print ]; then exit {int(canonical)}; fi\n'),
            ('sudo', ''),
        ):
            executable = tools/name
            executable.write_text(f'#!/bin/sh\nprintf "{name} %s\\n" "$*" >>{shlex.quote(str(commands))}\n{body}')
            executable.chmod(0o700)
        response = SimpleNamespace(status=403 if auth_failed else 200, read=lambda _limit: b'{"id":"owner"}')
        connection = Mock()
        connection.getresponse.return_value = response
        with patch.object(desktop.socket, 'getaddrinfo', return_value=[(2, 1, 6, '', (ADDRESS, 443))]), \
             patch.object(desktop.http.client, 'HTTPSConnection', return_value=connection), \
             patch.object(desktop, 'carrier_module', return_value=carrier), \
             patch.object(desktop, 'HOSTS', hosts), \
             patch.dict(os.environ, {'PATH': str(tools) + os.pathsep + os.environ['PATH']}):
            if auth_failed or (footprint and api_failed) or conflict:
                with self.assertRaises(RuntimeError):
                    desktop.migrate(home, ADDRESSES)
                self.assertEqual((profile/'desktop.json').read_text(), original)
                self.assertTrue(plist.exists() and runner.exists())
                self.assertFalse(commands.exists())
                self.assertFalse(list(profile.rglob('*.before-tailscale')))
                return
            desktop.migrate(home, ADDRESSES)
            connection.request.assert_called_once_with('GET', '/api/me', headers={'Authorization': 'Bearer fixture-token'})
            self.assertEqual(json.loads((target/'config.json').read_text()), dict(credentials, server_url=desktop.API))
            self.assertEqual((target/'.desktop-user-id').read_bytes(), (source/'.desktop-user-id').read_bytes())
            self.assertEqual((target/'config.json').stat().st_mode & 0o777, 0o600)
            self.assertEqual(json.loads((profile/'desktop.json').read_text()), {
                'apiUrl': desktop.API, 'wsUrl': 'wss://multica.stinkyboi.com/ws', 'appUrl': 'unchanged'})
            self.assertEqual((profile/'desktop.json.before-tailscale').read_text(), original)
            self.assertEqual((profile/'desktop.before-octelium.json').read_text(), 'old unrelated backup')
            self.assertEqual(json.loads((source/'config.json').read_text()), credentials)
            self.assertFalse(plist.exists() or runner.exists())
            invocations = commands.read_text().splitlines()
            if footprint:
                self.assertEqual([call.args for call in carrier.probe.call_args_list],
                                 [('application/grpc', ADDRESS), ('application/grpc-web+proto', ADDRESS)])
                self.assertTrue(invocations[0].startswith('sudo '))
                self.assertTrue(invocations[0].endswith(f'migrate-to-tailscale --mesh-address {ADDRESS} --mesh-address {IPV6}'))
            else:
                carrier.probe.assert_not_called()
                self.assertTrue(all(call.startswith('launchctl ') for call in invocations))
            if canonical:
                self.assertEqual((profile/'desktop.json').read_text(), original)
                self.assertEqual((target/'config.json').read_text(), original_credentials)
            desktop.migrate(home, ADDRESSES)
            self.assertEqual((profile/'desktop.json.before-tailscale').read_text(), original)

    def test_migration_preserves_tokens_markers_unknown_settings_and_backups(self):
        self.exercise(api_failed=True)

    def test_already_canonical_profile_does_not_need_retired_native_api(self):
        self.exercise(api_failed=True, canonical=True)

    def test_retained_carrier_uses_guarded_privileged_caller(self):
        for footprint in ('plist', 'hosts'):
            with self.subTest(footprint=footprint):
                self.exercise(footprint=footprint)

    def test_failed_auth_keeps_working_octelium_state(self):
        self.exercise(auth_failed=True)

    def test_failed_native_api_keeps_working_octelium_state(self):
        for footprint in ('plist', 'hosts'):
            with self.subTest(footprint=footprint):
                self.exercise(api_failed=True, footprint=footprint)

    def test_conflicting_canonical_token_is_never_overwritten(self):
        self.exercise(conflict=True)


if __name__ == '__main__':
    unittest.main()

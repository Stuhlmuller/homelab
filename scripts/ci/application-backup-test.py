#!/usr/bin/env python3
"""Offline fault injection for the real application publication state machine."""
import hashlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('application_backup', Path(__file__).resolve().parents[1] / 'application-backup.py')
APP = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(APP)


class FakeAWS:
    def __init__(self):
        self.target = APP.target()
        self.objects = {}
        self.fail_key = None
        self.corrupt = False
        self.lose_ack = False
        self.wrong_version = False
        self.calls = []
        self.check_calls = 0

    def check(self):
        self.check_calls += 1

    def meta(self, version, data):
        return {'VersionId': version, 'ContentLength': len(data),
                'ChecksumSHA256': APP.OFFSITE.checksum({'sha256': hashlib.sha256(data).hexdigest()}),
                'ServerSideEncryption': 'aws:kms', 'BucketKeyEnabled': True}

    def call(self, service, operation, args=(), missing=False):
        self.calls.append(operation)
        assert service == 's3api'
        if operation == 'list-objects-v2':
            prefix = args[args.index('--prefix') + 1]
            return {'Contents': [{'Key': key} for key in self.objects if key.startswith(prefix)]}
        key = args[args.index('--key') + 1]
        if key.endswith(self.fail_key or '/impossible'):
            raise ValueError('injected failure')
        if operation == 'put-object':
            assert args[args.index('--if-none-match') + 1] == '*'
            assert key not in self.objects
            data = Path(args[args.index('--body') + 1]).read_bytes()
            assert args[args.index('--checksum-sha256') + 1] == self.meta('v', data)['ChecksumSHA256']
            version = f'v{len(self.objects)}'
            self.objects[key] = (version, data)
            if self.lose_ack:
                self.lose_ack = False
                raise ValueError('lost PUT response')
            return self.meta(version, data)
        if key not in self.objects:
            if missing:
                return None
            raise ValueError('missing remote object')
        version, data = self.objects[key]
        if '--version-id' in args:
            assert args[args.index('--version-id') + 1] == version
        if operation == 'get-object':
            assert '--version-id' in args
            Path(args[-1]).write_bytes(b'corrupt' if self.corrupt else data)
        elif operation != 'head-object':
            raise AssertionError(operation)
        return self.meta('wrong-version' if self.wrong_version else version, data)


class ConditionalAWS(FakeAWS):
    """Scoped provider: existing writes return 412; missing HEAD is forbidden."""
    def __init__(self):
        super().__init__()
        self.requests = []
        self.conflicts = set()
        self.lose_key = None
        self.deny_put = False
        self.metadata_updates = {}
        self.pinned_updates = {}

    def call(self, service, operation, args=(), missing=False, *, conditional_conflicts=False):
        self.requests.append((operation, list(args), conditional_conflicts))
        if operation == 'list-objects-v2':
            return super().call(service, operation, args, missing)
        key = args[args.index('--key') + 1]
        if operation == 'put-object':
            assert conditional_conflicts
            assert args[args.index('--if-none-match') + 1] == '*'
            if self.deny_put:
                self.calls.append(operation)
                raise ValueError('AWS put-object failed; denied')
            if key in self.objects:
                self.calls.append(operation)
                self.conflicts.add(key)
                raise APP.OFFSITE.ConditionalPutConflict('confirmed conditional conflict')
            if self.lose_key and key.endswith(self.lose_key):
                self.lose_ack = True
                self.lose_key = None
        if operation == 'head-object' and '--version-id' not in args:
            assert key in self.conflicts or key.endswith('/complete.json'), 'unversioned HEAD before confirmed conflict'
            if key not in self.objects:
                raise ValueError('scoped HEAD denied for missing key')
        result = super().call(service, operation, args, missing)
        if operation == 'head-object':
            result.update(self.metadata_updates)
            if '--version-id' in args:
                result.update(self.pinned_updates)
        return result


class PublicationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.workspace = self.root / 'private'
        self.workspace.mkdir(mode=0o700)
        self.source = self.root / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        self.source.mkdir()
        self.make_source('octelium')
        self.aws = FakeAWS()

    def make_source(self, app):
        sums = []
        for name in APP.CONTRACTS[app]:
            if name == 'capture.json' and app in APP.STOPPED_CONFIG_SOURCES:
                expected = APP.STOPPED_CONFIG_SOURCES[app]
                data = json.dumps({
                    'format': 1, 'app': app, 'namespace': expected['namespace'], 'pvc': expected['pvc'],
                    'pvc_uid': '123e4567-e89b-12d3-a456-426614174000',
                    'captured_at': self.source.name, 'writers_fenced': True,
                    'approved_fence_reference': 'reviewed synthetic fence fixture',
                }, sort_keys=True, separators=(',', ':')).encode() + b'\n'
            else:
                data = b'synthetic fixture: ' + name.encode()
            (self.source / name).write_bytes(data)
            sums.append(f'{hashlib.sha256(data).hexdigest()}  {name}\n')
        (self.source / 'SHA256SUMS').write_text(''.join(sums))

    def prepare(self, app='octelium'):
        return APP.prepare(self.source, self.workspace, app)

    def kagent_conditional(self):
        self.make_source('kagent')
        self.aws = ConditionalAWS()
        return self.prepare('kagent')

    def test_kagent_conditional_cli_creates_and_repeats_without_overwrite(self):
        prepared = self.kagent_conditional()
        argv = ['application-backup.py', 'publish', '--app', 'kagent', '--create-only',
                '--workspace', str(self.workspace), '--id', prepared.name, '--aws-cli', '/fixture/aws']
        self.addCleanup(os.umask, os.umask(0o077))
        for retry in (False, True):
            with self.subTest(retry=retry), patch.object(sys, 'argv', argv), \
                    patch.object(APP.OFFSITE, 'AWS', return_value=self.aws), redirect_stdout(io.StringIO()):
                self.assertEqual(APP.main(), 0)
            self.assertEqual(len(self.aws.objects), 3)
        self.assertEqual(self.aws.requests[0][0], 'put-object')
        puts = [args for operation, args, opted in self.aws.requests if operation == 'put-object']
        self.assertEqual(len(puts), 6)
        self.assertTrue(all(args[args.index('--if-none-match')+1] == '*' for args in puts))
        self.assertTrue(all(opted for operation, _, opted in self.aws.requests if operation == 'put-object'))
        for operation, args, _ in self.aws.requests:
            if operation == 'get-object':
                self.assertIn('--version-id', args)
        self.assertFalse(json.loads((prepared / 'publication.json').read_text())['application_restore_tested'])

    def test_kagent_lost_payload_response_reconciles_exact_version_on_retry(self):
        prepared = self.kagent_conditional()
        self.aws.lose_key = '/globals.sql'
        with self.assertRaisesRegex(ValueError, 'lost PUT response'):
            APP.publish(prepared, self.workspace, self.aws, create_only=True)
        original = dict(self.aws.objects)
        self.assertFalse((prepared / 'publication.json').exists())
        self.assertFalse(any(key.endswith('/complete.json') for key in self.aws.objects))
        APP.publish(prepared, self.workspace, self.aws, create_only=True)
        self.assertEqual(len(self.aws.objects), 3)
        self.assertTrue(all(self.aws.objects[key] == value for key, value in original.items()))
        recovered = APP.retrieve('kagent', prepared.name, self.workspace, self.aws)
        self.assertEqual((recovered / 'kagent.dump').read_bytes(), (self.source / 'kagent.dump').read_bytes())

    def test_kagent_lost_marker_response_reconciles_without_changing_versions(self):
        prepared = self.kagent_conditional()
        self.aws.lose_key = '/complete.json'
        with self.assertRaisesRegex(ValueError, 'lost PUT response'):
            APP.publish(prepared, self.workspace, self.aws, create_only=True)
        original = dict(self.aws.objects)
        self.assertEqual(len(original), 3)
        self.assertFalse((prepared / 'publication.json').exists())
        APP.publish(prepared, self.workspace, self.aws, create_only=True)
        self.assertEqual(self.aws.objects, original)

    def test_kagent_existing_mismatch_and_unpinned_metadata_fail_closed(self):
        prepared = self.kagent_conditional()
        first = 'applications/kagent/' + prepared.name + '/globals.sql'
        data = (prepared / 'globals.sql').read_bytes()
        failures = [
            {'ChecksumSHA256': 'wrong'}, {'ContentLength': len(data)+1},
            {'ServerSideEncryption': 'AES256'}, {'BucketKeyEnabled': False},
            {'VersionId': 'null'}, {'VersionId': ''}, {'VersionId': None},
        ]
        for updates in failures:
            self.aws = ConditionalAWS()
            self.aws.objects[first] = ('existing-version', data)
            self.aws.metadata_updates = updates
            with self.subTest(updates=updates), self.assertRaises(ValueError):
                APP.publish(prepared, self.workspace, self.aws, create_only=True)
            self.assertEqual(self.aws.objects, {first: ('existing-version', data)})
            self.assertFalse((prepared / 'publication.json').exists())

    def test_kagent_recovered_version_and_download_bytes_are_verified(self):
        prepared = self.kagent_conditional()
        first = 'applications/kagent/' + prepared.name + '/globals.sql'
        for variant in ('version', 'bytes'):
            self.aws = ConditionalAWS()
            self.aws.objects[first] = ('existing-version', (prepared / 'globals.sql').read_bytes())
            if variant == 'version':
                self.aws.pinned_updates = {'VersionId': 'different-version'}
            else:
                self.aws.corrupt = True
            with self.subTest(variant=variant), self.assertRaises(ValueError):
                APP.publish(prepared, self.workspace, self.aws, create_only=True)
            self.assertFalse(any(key.endswith('/complete.json') for key in self.aws.objects))
            self.assertFalse((prepared / 'publication.json').exists())

    def test_kagent_denied_put_never_probes_or_recovers(self):
        prepared = self.kagent_conditional()
        self.aws.deny_put = True
        with self.assertRaises(ValueError):
            APP.publish(prepared, self.workspace, self.aws, create_only=True)
        self.assertEqual(self.aws.calls, ['put-object'])
        self.assertFalse((prepared / 'publication.json').exists())

    def test_conditional_flag_remains_unavailable_to_other_apps(self):
        argv = ['application-backup.py', 'publish', '--app', 'media-postgres', '--create-only',
                '--workspace', str(self.workspace)]
        with patch.object(sys, 'argv', argv), patch.object(APP.OFFSITE, 'AWS') as provider, \
                redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            APP.main()
        self.assertEqual(error.exception.code, 2)
        provider.assert_not_called()

    def test_stopped_config_capture_contract_binds_app_pvc_uid_and_fence(self):
        for app in APP.STOPPED_CONFIG_SOURCES:
            with self.subTest(app=app):
                self.make_source(app)
                capture_path = self.source / 'capture.json'
                valid = json.loads(capture_path.read_text())
                self.assertEqual(APP.load(APP.prepare(self.source, self.workspace, app))['app'], app)
                for field, value in (
                        ('app', 'wrong-app'), ('namespace', 'wrong-namespace'), ('pvc', 'wrong-pvc'),
                        ('pvc_uid', 'not-a-uid'), ('captured_at', '20000101T000000Z'),
                        ('writers_fenced', False), ('approved_fence_reference', ' ')):
                    invalid = dict(valid)
                    invalid[field] = value
                    capture_path.write_text(json.dumps(invalid, sort_keys=True, separators=(',', ':')) + '\n')
                    sums = []
                    for name in APP.CONTRACTS[app]:
                        data = (self.source / name).read_bytes()
                        sums.append(f'{hashlib.sha256(data).hexdigest()}  {name}\n')
                    (self.source / 'SHA256SUMS').write_text(''.join(sums))
                    with self.subTest(field=field), self.assertRaises(ValueError):
                        APP.prepare(self.source, self.workspace, app)
                capture_path.write_text(json.dumps(valid, sort_keys=True, separators=(',', ':')) + '\n')
                sums = []
                for name in APP.CONTRACTS[app]:
                    data = (self.source / name).read_bytes()
                    sums.append(f'{hashlib.sha256(data).hexdigest()}  {name}\n')
                (self.source / 'SHA256SUMS').write_text(''.join(sums))

    def test_stopped_config_create_only_publishes_versioned_readback(self):
        for app in APP.STOPPED_CONFIG_SOURCES:
            with self.subTest(app=app):
                self.make_source(app)
                prepared = self.prepare(app)
                self.aws = ConditionalAWS()
                argv = ['application-backup.py', 'publish', '--app', app, '--create-only',
                        '--workspace', str(self.workspace), '--id', prepared.name, '--aws-cli', '/fixture/aws']
                self.addCleanup(os.umask, os.umask(0o077))
                with patch.object(sys, 'argv', argv), patch.object(APP.OFFSITE, 'AWS', return_value=self.aws), \
                        redirect_stdout(io.StringIO()):
                    self.assertEqual(APP.main(), 0)
                expected_keys = {f'applications/{app}/{prepared.name}/{name}'
                                 for name in APP.CONTRACTS[app]} | {
                                     f'applications/{app}/{prepared.name}/complete.json'}
                self.assertEqual(set(self.aws.objects), expected_keys)
                self.assertEqual(self.aws.calls.count('put-object'), len(expected_keys))
                self.assertEqual(self.aws.calls.count('get-object'), len(expected_keys))
                versions = dict(self.aws.objects)
                APP.publish(prepared, self.workspace, self.aws, create_only=True, expected_app=app)
                self.assertEqual(self.aws.objects, versions)
                recovered = APP.retrieve(app, prepared.name, self.workspace, self.aws)
                self.assertEqual((recovered / 'capture.json').read_bytes(), (prepared / 'capture.json').read_bytes())

    def test_stopped_config_publish_requires_create_only_before_cloud_calls(self):
        for app in APP.STOPPED_CONFIG_SOURCES:
            with self.subTest(app=app):
                self.make_source(app)
                prepared = self.prepare(app)
                self.aws = FakeAWS()
                with self.assertRaisesRegex(ValueError, 'requires create-only'):
                    APP.publish(prepared, self.workspace, self.aws, expected_app=app)
                self.assertEqual(self.aws.check_calls, 0)
                self.assertEqual(self.aws.calls, [])

    def test_stopped_config_capture_rejects_nil_uuid_and_oversize_before_json_parse(self):
        app = 'nofx'
        capture_path = self.source / 'capture.json'
        self.make_source(app)
        capture = json.loads(capture_path.read_text())
        capture['pvc_uid'] = '00000000-0000-0000-0000-000000000000'
        with self.assertRaisesRegex(ValueError, 'requires the PVC UID'):
            APP.validate_stopped_config_capture(app, self.source.name, capture)
        capture_path.write_bytes(b'{' * 16385)
        with patch.object(APP.json, 'loads', side_effect=AssertionError('oversized JSON was parsed')) as parse:
            with self.assertRaisesRegex(ValueError, 'oversized capture record'):
                APP.load_stopped_config_capture(app, self.source.name, capture_path)
            parse.assert_not_called()

    def test_stopped_config_publish_and_retrieve_reject_oversized_capture(self):
        app = 'home-assistant'
        self.make_source(app)
        prepared = self.prepare(app)
        record = APP.load(prepared)
        capture_path = prepared / 'capture.json'
        capture_path.write_bytes(b'{' * 16385)
        self.aws = FakeAWS()
        with patch.object(APP, 'load', return_value=record):
            with self.assertRaisesRegex(ValueError, 'oversized capture record'):
                APP.publish(prepared, self.workspace, self.aws, create_only=True, expected_app=app)
        self.assertEqual(self.aws.check_calls, 0)
        self.assertEqual(self.aws.calls, [])

        capture_path.write_bytes(b'')
        capture_path.write_text(json.dumps({
            'format': 1, 'app': app, 'namespace': 'home-assistant', 'pvc': 'home-assistant-config',
            'pvc_uid': '123e4567-e89b-12d3-a456-426614174000', 'captured_at': self.source.name,
            'writers_fenced': True, 'approved_fence_reference': 'reviewed synthetic fence fixture',
        }, sort_keys=True, separators=(',', ':')) + '\n')
        sums = []
        for name in APP.CONTRACTS[app]:
            data = (self.source / name).read_bytes()
            sums.append(f'{hashlib.sha256(data).hexdigest()}  {name}\n')
        (self.source / 'SHA256SUMS').write_text(''.join(sums))
        prepared = self.prepare(app)
        self.aws = ConditionalAWS()
        APP.publish(prepared, self.workspace, self.aws, create_only=True, expected_app=app)
        original_download = APP.download

        def oversized_download(aws, key, item, path):
            original_download(aws, key, item, path)
            if key.endswith('/capture.json'):
                path.write_bytes(b'{' * 16385)

        with patch.object(APP, 'download', side_effect=oversized_download):
            with self.assertRaisesRegex(ValueError, 'oversized capture record'):
                APP.retrieve(app, prepared.name, self.workspace, self.aws)

    def test_remote_only_retrieval_and_resumable_success(self):
        prepared = self.prepare()
        identifier = APP.publish(prepared, self.workspace, self.aws)
        APP.publish(prepared, self.workspace, self.aws)
        self.assertEqual(len(self.aws.objects), 3)
        # Retrieval needs only the app and remote identifier; no local receipt.
        (prepared / 'publication.json').unlink()
        recovered = APP.retrieve('octelium', identifier, self.workspace, self.aws)
        self.assertEqual((recovered / 'octelium.dump').read_bytes(), (self.source / 'octelium.dump').read_bytes())
        self.assertEqual(APP.completed(self.aws, 'octelium'), [identifier])
        self.assertFalse(json.loads((recovered / 'retrieval.json').read_text())['application_restore_tested'])

    def test_fresh_scoped_publication_never_probes_unversioned_payload(self):
        path = self.source / 'octelium.dump'
        path.chmod(0o600)
        digest = APP.OFFSITE.digest(path)
        key = 'applications/octelium-rscstore/sample/rscstore.part01'
        with patch.object(self.aws, 'call', wraps=self.aws.call) as call:
            version = APP.upload(self.aws, key, path, digest, create_only=True)
        self.assertEqual(self.aws.calls, ['put-object', 'head-object'])
        self.assertIn('--if-none-match', call.call_args_list[0].args[2])
        self.assertEqual(call.call_args_list[1].args[2][-2:], ['--version-id', version])

    def test_partial_upload_never_completes_then_retries(self):
        prepared = self.prepare()
        self.aws.fail_key = '/octelium.dump'
        with self.assertRaises(ValueError):
            APP.publish(prepared, self.workspace, self.aws)
        self.assertEqual(APP.completed(self.aws, 'octelium'), [])
        self.aws.fail_key = None
        APP.publish(prepared, self.workspace, self.aws)
        self.assertEqual(len(self.aws.objects), 3)

    def test_lost_upload_ack_resumes_without_overwrite(self):
        prepared = self.prepare()
        self.aws.lose_ack = True
        with self.assertRaises(ValueError):
            APP.publish(prepared, self.workspace, self.aws)
        APP.publish(prepared, self.workspace, self.aws)
        self.assertEqual(len(self.aws.objects), 3)

    def test_download_corruption_blocks_completion(self):
        prepared = self.prepare()
        self.aws.corrupt = True
        with self.assertRaises(ValueError):
            APP.publish(prepared, self.workspace, self.aws)
        self.assertEqual(APP.completed(self.aws, 'octelium'), [])

    def test_completion_marker_failure_is_resumable(self):
        prepared = self.prepare()
        self.aws.fail_key = '/complete.json'
        with self.assertRaises(ValueError):
            APP.publish(prepared, self.workspace, self.aws)
        self.assertEqual(APP.completed(self.aws, 'octelium'), [])
        self.aws.fail_key = None
        APP.publish(prepared, self.workspace, self.aws)

    def test_wrong_version_blocks_retrieval(self):
        prepared = self.prepare()
        APP.publish(prepared, self.workspace, self.aws)
        self.aws.wrong_version = True
        with self.assertRaises((ValueError, AssertionError)):
            APP.retrieve('octelium', prepared.name, self.workspace, self.aws)

    def test_source_checksum_failure_and_partial_set(self):
        (self.source / 'octelium.dump').write_bytes(b'changed')
        with self.assertRaises(ValueError):
            self.prepare()
        self.make_source('octelium')
        (self.source / 'globals.sql').unlink()
        with self.assertRaises(OSError):
            self.prepare()

    def test_no_symlink_or_checksum_path_escape(self):
        (self.source / 'octelium.dump').unlink()
        (self.source / 'octelium.dump').symlink_to(self.source / 'globals.sql')
        with self.assertRaises(ValueError):
            self.prepare()
        (self.source / 'SHA256SUMS').write_text('0' * 64 + '  ../private\n')
        with self.assertRaises(ValueError):
            self.prepare()

    def test_changed_preparation_rejected(self):
        prepared = self.prepare()
        (prepared / 'octelium.dump').write_bytes(b'changed')
        with self.assertRaises(ValueError):
            APP.publish(prepared, self.workspace, self.aws)
        self.assertEqual(self.aws.objects, {})

    def test_publish_cli_hashes_preparation_once_before_publisher_checks(self):
        self.make_source('media-postgres')
        prepared = self.prepare('media-postgres')
        digest = APP.OFFSITE.digest
        argv = ['application-backup.py', 'publish', '--app', 'media-postgres', '--workspace', str(self.workspace),
                '--id', prepared.name, '--aws-cli', '/fixture/aws']

        def counted(path):
            if path.parent == prepared:
                hashes[path.name] += 1
            return digest(path)

        self.addCleanup(os.umask, os.umask(0o077))
        members = APP.CONTRACTS['media-postgres']
        for retry in (False, True):
            hashes = Counter()
            self.aws.calls.clear()
            with self.subTest(retry=retry), patch.object(sys, 'argv', argv), \
                    patch.object(APP.OFFSITE, 'AWS', return_value=self.aws), \
                    patch.object(APP.OFFSITE, 'digest', side_effect=counted), redirect_stdout(io.StringIO()):
                self.assertEqual(APP.main(), 0)
                self.assertEqual(hashes, {name: len(members) + 2 for name in members})
                self.assertEqual(self.aws.calls.count('get-object'), 8)
                self.assertEqual(self.aws.calls.count('put-object'), 0 if retry else 8)

    def test_publish_cli_rejects_wrong_app_before_contacting_provider(self):
        prepared = self.prepare()
        argv = ['application-backup.py', 'publish', '--app', 'media-postgres', '--workspace', str(self.workspace),
                '--id', prepared.name, '--aws-cli', '/fixture/aws']
        self.addCleanup(os.umask, os.umask(0o077))
        error = io.StringIO()
        with patch.object(sys, 'argv', argv), patch.object(APP.OFFSITE, 'AWS', return_value=self.aws), \
                patch.object(self.aws, 'check') as check, redirect_stderr(error):
            self.assertEqual(APP.main(), 1)
        self.assertIn('Application backup failed; retain private scratch.', error.getvalue())
        check.assert_not_called()
        self.assertEqual(self.aws.calls, [])

    def test_sibling_mutation_with_same_size_and_mtime_stops_before_next_put(self):
        self.make_source('media-postgres')
        prepared = self.prepare('media-postgres')
        names = sorted(APP.CONTRACTS['media-postgres'])
        sibling = prepared / names[-1]
        original = sibling.read_bytes()
        info = sibling.stat()
        lstat = Path.lstat

        def same_tick(path):
            current = lstat(path)
            if path != sibling:
                return current
            return os.stat_result(current, {
                'st_ctime_ns': info.st_ctime_ns // resolution * resolution,
                'st_mtime_ns': info.st_mtime_ns // resolution * resolution,
            })

        def mutate(service, operation, args=(), missing=False):
            result = call(service, operation, args, missing)
            if operation == 'get-object' and args[args.index('--key')+1].endswith('/' + names[0]):
                sibling.write_bytes(b'X' * len(original))
                os.utime(sibling, ns=(info.st_atime_ns, info.st_mtime_ns))
            return result

        for resolution in (None, 10_000, 1_000_000_000):
            self.aws = FakeAWS()
            call = self.aws.call
            with self.subTest(resolution_ns=resolution), patch.object(Path, 'lstat', same_tick if resolution else lstat):
                with patch.object(self.aws, 'call', side_effect=mutate), self.assertRaisesRegex(ValueError, 'source changed'):
                    APP.publish(prepared, self.workspace, self.aws)
                self.assertEqual(self.aws.calls, ['head-object', 'put-object', 'head-object', 'get-object'])
                self.assertEqual([key.rsplit('/', 1)[-1] for key in self.aws.objects], [names[0]])
                self.assertFalse((prepared / 'publication.json').exists())
                sibling.write_bytes(original)
        APP.publish(prepared, self.workspace, self.aws)
        self.assertEqual(len(self.aws.objects), len(names) + 1)

    def test_mutation_during_upload_or_after_final_readback_cannot_publish_marker(self):
        for phase in ('put-object', 'get-object'):
            self.aws = FakeAWS()
            prepared = self.prepare()
            path = prepared / 'globals.sql'
            original = path.read_bytes()
            call = self.aws.call

            def mutate(service, operation, args=(), missing=False):
                if phase == operation == 'put-object':
                    path.write_bytes(b'X' * len(original))
                result = call(service, operation, args, missing)
                if phase == operation == 'get-object' and args[args.index('--key')+1].endswith('/octelium.dump'):
                    path.write_bytes(b'X' * len(original))
                return result

            with self.subTest(phase=phase), patch.object(self.aws, 'call', side_effect=mutate), \
                    self.assertRaises((AssertionError, ValueError)):
                APP.publish(prepared, self.workspace, self.aws)
            self.assertEqual(len(self.aws.objects), 0 if phase == 'put-object' else 2)
            self.assertFalse((prepared / 'publication.json').exists())
            path.write_bytes(original)

    def test_stale_and_future_source_not_refreshed_by_upload(self):
        for hours in (31, -1):
            with patch.object(APP, 'now', return_value=APP.captured(self.source.name) + hours * 3600):
                with self.assertRaises(ValueError):
                    self.prepare()

    def test_paired_sets_require_matching_capture_fence(self):
        for app in ('multica', 'dispatcharr'):
            self.make_source(app)
            with self.assertRaises(ValueError):
                self.prepare(app)
            capture = {'captured_at': self.source.name, 'writers_fenced': True,
                       'approved_fence_reference': 'fixture-only-fence'}
            for fenced in (False, True):
                capture['writers_fenced'] = fenced
                (self.source / 'capture.json').write_text(json.dumps(capture))
                (self.source / 'SHA256SUMS').write_text(''.join(
                    f'{hashlib.sha256((self.source / name).read_bytes()).hexdigest()}  {name}\n'
                    for name in APP.CONTRACTS[app]))
                if not fenced:
                    with self.assertRaises(ValueError):
                        self.prepare(app)
                    continue
                prepared = self.prepare(app)
                APP.publish(prepared, self.workspace, self.aws)
                restored = APP.retrieve(app, prepared.name, self.workspace, self.aws)
                self.assertEqual(set(APP.CONTRACTS[app]), set(json.loads(
                    (restored / 'complete.json').read_text())['objects']))
                self.assertFalse(json.loads((restored / 'retrieval.json').read_text())['application_restore_tested'])
            if app == 'dispatcharr':
                (self.source / 'data.tar').unlink()
                with self.assertRaises(OSError):
                    self.prepare(app)

    def test_all_six_media_databases_required(self):
        self.make_source('media-postgres')
        prepared = self.prepare('media-postgres')
        APP.publish(prepared, self.workspace, self.aws)
        recovered = APP.retrieve('media-postgres', prepared.name, self.workspace, self.aws)
        self.assertTrue(all((recovered / name).exists() for name in APP.CONTRACTS['media-postgres']))
        self.assertEqual(len(self.aws.objects), 8)

    def test_immich_valkey_rdb_requires_a_fenced_capture(self):
        self.make_source('immich-valkey')
        capture = {'captured_at': self.source.name, 'writers_fenced': True,
                   'approved_fence_reference': 'fixture-only-fence', 'isolated_restore_matches': True,
                   'checked_rdb_sha256': hashlib.sha256((self.source / 'dump.rdb').read_bytes()).hexdigest()}

        def record(**changes):
            (self.source / 'capture.json').write_text(json.dumps({**capture, **changes}))
            (self.source / 'SHA256SUMS').write_text(''.join(
                f'{hashlib.sha256((self.source / name).read_bytes()).hexdigest()}  {name}\n'
                for name in APP.CONTRACTS['immich-valkey']))

        for invalid, reason in (({'writers_fenced': False}, 'writer fence'),
                                ({'approved_fence_reference': ''}, 'writer fence'),
                                ({'checked_rdb_sha256': '0' * 64}, 'checked RDB'),
                                ({'isolated_restore_matches': False}, 'isolated restore')):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, reason):
                record(**invalid)
                self.prepare('immich-valkey')
        record()
        prepared = self.prepare('immich-valkey')
        identifier = APP.publish(prepared, self.workspace, self.aws, expected_app='immich-valkey')
        recovered = APP.retrieve('immich-valkey', identifier, self.workspace, self.aws)
        self.assertEqual((recovered / 'dump.rdb').read_bytes(), (self.source / 'dump.rdb').read_bytes())
        self.assertTrue(all(key.startswith('applications/immich-valkey/') for key in self.aws.objects))

    def test_kagent_requires_complete_scoped_logical_recovery_set(self):
        self.make_source('kagent')
        prepared = self.prepare('kagent')
        identifier = APP.publish(prepared, self.workspace, self.aws, expected_app='kagent')
        recovered = APP.retrieve('kagent', identifier, self.workspace, self.aws)
        for name in ('globals.sql', 'kagent.dump'):
            self.assertEqual((recovered / name).read_bytes(), (self.source / name).read_bytes())
        self.assertTrue(all(key.startswith('applications/kagent/') for key in self.aws.objects))
        self.assertFalse(json.loads((recovered / 'retrieval.json').read_text())['application_restore_tested'])
        manifest = self.source / 'SHA256SUMS'
        original = manifest.read_text()
        for missing in ('globals.sql', 'kagent.dump'):
            with self.subTest(missing=missing):
                manifest.write_text(''.join(line for line in original.splitlines(keepends=True)
                                            if not line.endswith(f'  {missing}\n')))
                with self.assertRaisesRegex(ValueError, 'incomplete'):
                    self.prepare('kagent')
        manifest.write_text(original + hashlib.sha256(b'not part of the contract').hexdigest() + '  other.dump\n')
        with self.assertRaisesRegex(ValueError, 'invalid source checksum'):
            self.prepare('kagent')
        self.assertEqual(len(self.aws.objects), 3)

    def prometheus_capture(self):
        source_file = self.root / 'prometheus.snapshot'
        source_file.touch(mode=0o600)
        source_file.write_bytes(b''.join(bytes([part]) * 512 for part in range(1, 5)))
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        if (self.workspace / stamp).exists():
            from datetime import timedelta
            stamp = (datetime.now(timezone.utc) + timedelta(seconds=2)).strftime('%Y%m%dT%H%M%SZ')
        return APP.capture_prometheus(source_file, self.workspace, stamp,
                                      '123e4567-e89b-12d3-a456-426614174000',
                                      'reviewed synthetic writer fence', APP.PROMETHEUS_CLAIM[1])

    def test_prometheus_four_piece_capture_publishes_and_retrieves_exact_versions(self):
        source = self.prometheus_capture()
        self.assertEqual(tuple(p.name for p in sorted(source.glob('prometheus-tsdb.part*'))),
                         APP.CONTRACTS['prometheus-tsdb'][:4])
        prepared = APP.prepare(source, self.workspace, 'prometheus-tsdb')
        self.aws = ConditionalAWS()
        with self.assertRaisesRegex(ValueError, 'create-only'):
            APP.publish(prepared, self.workspace, self.aws, expected_app='prometheus-tsdb')
        self.assertFalse(self.aws.objects)
        with patch.object(APP.OFFSITE, 'digest', wraps=APP.OFFSITE.digest) as digest:
            identifier = APP.publish(prepared, self.workspace, self.aws, create_only=True, expected_app='prometheus-tsdb')
        for part in APP.CONTRACTS['prometheus-tsdb'][:4]:
            reads = [call for call in digest.call_args_list if call.args[0] == prepared / part]
            self.assertEqual(len(reads), 3, part)
            self.assertEqual(sum('archive_digest' in call.kwargs for call in reads), 2, part)
        recovered = APP.retrieve('prometheus-tsdb', identifier, self.workspace, self.aws)
        for name in APP.CONTRACTS['prometheus-tsdb']:
            self.assertEqual((recovered / name).read_bytes(), (prepared / name).read_bytes())
        self.assertEqual(len([key for key in self.aws.objects if key.endswith('/complete.json')]), 1)
        self.assertEqual(self.aws.calls.count('get-object'), 2 * len(APP.CONTRACTS['prometheus-tsdb']) + 2)
        capture = json.loads((recovered / 'capture.json').read_text())
        self.assertEqual(capture['pvc'], APP.PROMETHEUS_CLAIM[1])
        self.assertFalse(json.loads((recovered / 'retrieval.json').read_text())['application_restore_tested'])

    def test_prometheus_stream_capture_binds_selected_claim_and_full_publication(self):
        payload = b'ordered-prometheus-stream-fixture'
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        expected_digest = hashlib.sha256(payload).hexdigest()
        argv = ['application-backup.py', 'capture-prometheus-stream', '--app', 'prometheus-tsdb',
                '--workspace', str(self.workspace), '--source-id', stamp,
                '--source-pvc', APP.PROMETHEUS_LOCAL_CLAIM[1],
                '--pvc-uid', '123e4567-e89b-12d3-a456-426614174000',
                '--fence-reference', 'reviewed synthetic writer fence',
                '--archive-bytes', str(len(payload)), '--archive-sha256', expected_digest]
        with patch.object(sys, 'argv', argv), patch.object(sys, 'stdin', SimpleNamespace(buffer=io.BytesIO(payload))), \
                redirect_stdout(io.StringIO()) as stdout:
            self.assertEqual(APP.main(), 0)
        identifier = stdout.getvalue().strip()
        prepared = self.workspace / identifier
        record = APP.load(prepared)
        self.assertEqual(record['app'], 'prometheus-tsdb')
        self.assertEqual(record['captured_at'], stamp)
        self.assertTrue((prepared / 'source.json').exists())
        self.assertTrue((prepared / 'SHA256SUMS').exists())
        self.assertTrue(all((prepared / name).stat().st_nlink == 1
                            for name in APP.CONTRACTS['prometheus-tsdb']))
        parts = APP.CONTRACTS['prometheus-tsdb'][:4]
        self.assertEqual(b''.join((prepared / name).read_bytes() for name in parts), payload)
        capture = json.loads((prepared / 'capture.json').read_text())
        self.assertEqual((capture['namespace'], capture['pvc']), APP.PROMETHEUS_LOCAL_CLAIM)
        self.assertEqual(capture['archive_bytes'], len(payload))
        self.assertEqual(capture['archive_sha256'], expected_digest)

        legacy_workspace = self.root / 'legacy-private'
        legacy_workspace.mkdir(mode=0o700)
        archive = self.root / 'legacy-prometheus.tar'
        archive.write_bytes(payload)
        archive.chmod(0o600)
        same = APP.capture_prometheus(
            archive, legacy_workspace, stamp, capture['pvc_uid'], capture['approved_fence_reference'],
            APP.PROMETHEUS_LOCAL_CLAIM[1])
        file_prepared = APP.prepare(same, legacy_workspace, 'prometheus-tsdb')
        self.assertEqual(file_prepared.name, identifier)
        self.assertEqual(APP.load(file_prepared), record)

        nfs_workspace = self.root / 'nfs-private'
        nfs_workspace.mkdir(mode=0o700)
        original = APP.capture_prometheus(
            archive, nfs_workspace, stamp, capture['pvc_uid'], capture['approved_fence_reference'],
            APP.PROMETHEUS_CLAIM[1])
        nfs_prepared = APP.prepare(original, nfs_workspace, 'prometheus-tsdb')
        self.assertNotEqual(nfs_prepared.name, identifier)
        self.assertEqual(APP.load(nfs_prepared)['app'], 'prometheus-tsdb')
        old_capture = json.loads((nfs_prepared / 'capture.json').read_text())
        self.assertEqual((old_capture['namespace'], old_capture['pvc']), APP.PROMETHEUS_CLAIM)
        self.assertEqual(b''.join((nfs_prepared / name).read_bytes() for name in parts), payload)

        self.aws = ConditionalAWS()
        APP.publish(prepared, self.workspace, self.aws, create_only=True, expected_app='prometheus-tsdb')
        receipts = list(self.workspace.glob('.partial-verification-*'))
        self.assertEqual(len(receipts), 1)
        self.assertEqual({path.name for path in receipts[0].iterdir()}, {'complete.json', 'marker-check.json', 'capture.json'})
        recovered = APP.retrieve('prometheus-tsdb', identifier, self.workspace, self.aws)
        self.assertNotEqual(recovered, prepared)
        self.assertEqual(b''.join((recovered / name).read_bytes() for name in parts), payload)
        for name in APP.CONTRACTS['prometheus-tsdb']:
            self.assertEqual((recovered / name).read_bytes(), (prepared / name).read_bytes())
        self.assertEqual(self.aws.calls.count('get-object'), 2 * len(APP.CONTRACTS['prometheus-tsdb']) + 2)

    def test_prometheus_stream_rejects_malformed_measures_and_bad_streams(self):
        payload = b'0123456789abcdef'
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        uid = '123e4567-e89b-12d3-a456-426614174000'
        digest = hashlib.sha256(payload).hexdigest()
        invalid = [
            (payload, 3, digest, '4 bytes through 16 GiB'),
            (payload, len(payload), 'not-a-sha256', 'SHA-256'),
            (payload, len(payload), '0' * 64, 'differs from independently measured'),
            (payload[:-1], len(payload), digest, 'ended before measured byte count'),
            (payload + b'x', len(payload), digest, 'exceeds measured byte count'),
        ]
        for stream_data, size, expected, message in invalid:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                APP.capture_prometheus_stream(io.BytesIO(stream_data), self.workspace, stamp, uid,
                                              'reviewed synthetic writer fence', size, expected, APP.PROMETHEUS_CLAIM[1])
        with self.assertRaisesRegex(ValueError, 'invalid Prometheus snapshot timestamp'):
            APP.capture_prometheus_stream(io.BytesIO(payload), self.workspace, 'not-a-time', uid,
                                          'reviewed synthetic writer fence', len(payload), digest, APP.PROMETHEUS_CLAIM[1])
        self.assertFalse(any(APP.ID.fullmatch(path.name) for path in self.workspace.iterdir()))

        class InterruptedStream:
            def __init__(self):
                self.called = False

            def read(self, size=-1):
                if self.called:
                    raise OSError('injected interrupted input stream')
                self.called = True
                return payload[:4]

        with self.assertRaisesRegex(OSError, 'interrupted input stream'):
            APP.capture_prometheus_stream(InterruptedStream(), self.workspace, stamp, uid,
                                          'reviewed synthetic writer fence', len(payload), digest, APP.PROMETHEUS_CLAIM[1])
        self.assertFalse(any(APP.ID.fullmatch(path.name) for path in self.workspace.iterdir()))

    def test_prometheus_stream_cli_forbids_source_path(self):
        stamp = self.source.name
        argv = ['application-backup.py', 'capture-prometheus-stream', '--app', 'prometheus-tsdb',
                '--workspace', str(self.workspace), '--source-id', stamp, '--source', '/private/archive.tar',
                '--source-pvc', APP.PROMETHEUS_CLAIM[1], '--pvc-uid', '123e4567-e89b-12d3-a456-426614174000',
                '--fence-reference', 'reviewed synthetic writer fence',
                '--archive-bytes', '16', '--archive-sha256', hashlib.sha256(b'0123456789abcdef').hexdigest()]
        with patch.object(sys, 'argv', argv), patch.object(sys, 'stdin', SimpleNamespace(buffer=io.BytesIO(b'0123456789abcdef'))), \
                redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            APP.main()
        self.assertEqual(error.exception.code, 2)
        self.assertFalse(list(self.workspace.glob('.partial-prometheus-stream-*')))

        missing_claim = [item for item in argv if item not in ('--source-pvc', APP.PROMETHEUS_CLAIM[1])]
        with patch.object(sys, 'argv', missing_claim), patch.object(sys, 'stdin', SimpleNamespace(buffer=io.BytesIO(b'0123456789abcdef'))), \
                redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            APP.main()
        self.assertEqual(error.exception.code, 2)
        self.assertFalse(list(self.workspace.glob('.partial-prometheus-stream-*')))

    def test_prometheus_cli_and_interrupted_publication(self):
        source = self.root / 'tsdb.tar'
        source.write_bytes(bytes(range(251)))
        source.chmod(0o600)
        stamp = self.source.name
        aws = ConditionalAWS()

        def cli(action, *args):
            argv = ['backup', action, '--app', 'prometheus-tsdb', '--workspace', str(self.workspace), *args]
            with patch.object(sys, 'argv', argv), patch.object(APP.OFFSITE, 'AWS', return_value=aws), \
                    redirect_stdout(io.StringIO()) as stdout, redirect_stderr(io.StringIO()):
                result = APP.main()
            return result, stdout.getvalue().strip()

        self.assertEqual(cli('capture-prometheus', '--source', str(source), '--source-id', stamp,
                             '--source-pvc', APP.PROMETHEUS_CLAIM[1], '--pvc-uid', '123e4567-e89b-12d3-a456-426614174000',
                             '--fence-reference', 'synthetic reviewed hold')[0], 0)
        status, identifier = cli('prepare', '--source', str(self.workspace / stamp))
        self.assertEqual(status, 0)
        aws.lose_key = APP.CONTRACTS['prometheus-tsdb'][1]
        self.assertNotEqual(cli('publish', '--create-only', '--id', identifier)[0], 0)
        self.assertFalse(any(k.endswith('/complete.json') for k in aws.objects))
        self.assertEqual(cli('publish', '--create-only', '--id', identifier), (0, identifier))
        self.assertTrue(aws.conflicts)
        status, restored = cli('retrieve', '--id', identifier)
        self.assertEqual(status, 0)
        parts = sorted((self.workspace / restored).glob('prometheus-tsdb.part*'))
        self.assertEqual([p.stat().st_size for p in parts], [63, 63, 63, 62])
        self.assertEqual(b''.join(p.read_bytes() for p in parts), source.read_bytes())

    def test_prometheus_limits_and_source_identity(self):
        self.assertEqual(APP.MAX_SET_BYTES['prometheus-tsdb'], 16 * 1024**3 + 16384)
        self.assertEqual(APP.PROMETHEUS_CLAIM, (
            'monitoring', 'prometheus-prometheus-kube-prometheus-prometheus-db-'
            'prometheus-prometheus-kube-prometheus-prometheus-0'))
        with patch.object(APP, 'PROMETHEUS_PART_BYTES', 511):
            with self.assertRaisesRegex(ValueError, '4 bytes through 16 GiB'):
                self.prometheus_capture()
        self.assertFalse(list(self.workspace.iterdir()))

    def test_prometheus_capture_rejects_reordered_and_truncated_parts(self):
        for mutation in ('reorder', 'truncate'):
            with self.subTest(mutation=mutation):
                source = self.prometheus_capture()
                parts = APP.CONTRACTS['prometheus-tsdb'][:4]
                if mutation == 'reorder':
                    left, right = (source / parts[0]).read_bytes(), (source / parts[1]).read_bytes()
                    (source / parts[0]).write_bytes(right)
                    (source / parts[1]).write_bytes(left)
                else:
                    path = source / parts[-1]
                    path.write_bytes(path.read_bytes()[:-1])
                (source / 'SHA256SUMS').write_text(''.join(
                    f'{hashlib.sha256((source / name).read_bytes()).hexdigest()}  {name}\n'
                    for name in APP.CONTRACTS['prometheus-tsdb']))
                with self.assertRaisesRegex(ValueError, 'ordered archive parts'):
                    APP.prepare(source, self.workspace, 'prometheus-tsdb')

    def test_prometheus_publication_corruption_cannot_complete_recovery_set(self):
        source = self.prometheus_capture()
        prepared = APP.prepare(source, self.workspace, 'prometheus-tsdb')
        self.aws = ConditionalAWS()
        self.aws.corrupt = True
        with self.assertRaisesRegex(ValueError, 'checksum'):
            APP.publish(prepared, self.workspace, self.aws, create_only=True, expected_app='prometheus-tsdb')
        self.assertFalse(any(key.endswith('/complete.json') for key in self.aws.objects))

    def test_prometheus_publication_rechecks_an_already_uploaded_part(self):
        prepared = APP.prepare(self.prometheus_capture(), self.workspace, 'prometheus-tsdb')
        self.aws = ConditionalAWS()
        original_download = APP.download
        part = prepared / APP.CONTRACTS['prometheus-tsdb'][0]

        def download_and_change_source(aws, key, item, path):
            original_download(aws, key, item, path)
            if path.name == part.name:
                part.write_bytes(bytes(part.stat().st_size))

        with patch.object(APP, 'download', side_effect=download_and_change_source):
            with self.assertRaisesRegex(ValueError, 'part checksum differs'):
                APP.publish(prepared, self.workspace, self.aws, create_only=True)
        self.assertFalse(any(key.endswith('/complete.json') for key in self.aws.objects))

    def test_prometheus_capture_claims_are_explicit_allowlisted_and_receipt_bound(self):
        source_file = self.root / 'prometheus-explicit.snapshot'
        source_file.write_bytes(b'abcd')
        source_file.chmod(0o600)
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        uid = '123e4567-e89b-12d3-a456-426614174000'
        new_claim = APP.PROMETHEUS_LOCAL_CLAIM[1]
        argv = ['application-backup.py', 'capture-prometheus', '--app', 'prometheus-tsdb',
                '--workspace', str(self.workspace), '--source', str(source_file), '--source-id', stamp,
                '--source-pvc', new_claim, '--pvc-uid', uid, '--fence-reference', 'reviewed fence']
        with patch.object(sys, 'argv', argv), redirect_stdout(io.StringIO()):
            self.assertEqual(APP.main(), 0)
        capture = json.loads((self.workspace / stamp / 'capture.json').read_text())
        self.assertEqual((capture['namespace'], capture['pvc']), APP.PROMETHEUS_LOCAL_CLAIM)
        with self.assertRaisesRegex(ValueError, 'not allowlisted'):
            APP.capture_prometheus(source_file, self.workspace, stamp, uid, 'reviewed fence', 'other-claim')

        missing = ['application-backup.py', 'capture-prometheus', '--app', 'prometheus-tsdb',
                   '--workspace', str(self.workspace), '--source', str(source_file), '--source-id', stamp,
                   '--pvc-uid', uid, '--fence-reference', 'reviewed fence']
        with patch.object(sys, 'argv', missing), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            APP.main()
        self.assertEqual(error.exception.code, 2)

    def test_prometheus_capture_requires_fixed_claim_fence_and_supported_size(self):
        source_file = self.root / 'prometheus.snapshot'
        source_file.touch(mode=0o600)
        source_file.write_bytes(b'abc')
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        with self.assertRaisesRegex(ValueError, '4 bytes through 16 GiB'):
            APP.capture_prometheus(source_file, self.workspace, stamp,
                                   '123e4567-e89b-12d3-a456-426614174000', 'reviewed fence', APP.PROMETHEUS_CLAIM[1])
        source_file.write_bytes(b'abcd')
        source = APP.capture_prometheus(source_file, self.workspace, stamp,
                                        '123e4567-e89b-12d3-a456-426614174000', 'reviewed fence', APP.PROMETHEUS_CLAIM[1])
        capture_path = source / 'capture.json'
        capture = json.loads(capture_path.read_text())
        capture['pvc'] = 'other-claim'
        capture_path.write_text(json.dumps(capture))
        (source / 'SHA256SUMS').write_text(''.join(
            f'{hashlib.sha256((source / name).read_bytes()).hexdigest()}  {name}\n'
            for name in APP.CONTRACTS['prometheus-tsdb']))
        with self.assertRaisesRegex(ValueError, 'identity, writer fence'):
            APP.prepare(source, self.workspace, 'prometheus-tsdb')

    def test_retention_protects_last_seven_and_never_deletes(self):
        identifiers = [f'202601{day:02}T000000Z-' + 'a' * 64 for day in range(1, 12)]
        self.assertEqual(APP.retention_plan(identifiers, APP.captured('20260112T000000Z')), [])
        self.assertEqual(APP.retention_plan(identifiers, APP.captured('20260301T000000Z')), identifiers[:4])
        self.assertEqual(APP.retention_plan(identifiers[:3], APP.captured('20260301T000000Z')), [])
        self.assertFalse(any('delete' in call for call in self.aws.calls))

    def test_failure_metrics_cannot_report_fresh_success(self):
        output = self.root / 'application.prom'
        APP.metrics(output, 'octelium', False)
        self.assertIn('check_success{app="octelium"} 0', output.read_text())
        self.assertIn('capture_timestamp_seconds{app="octelium"} 0', output.read_text())

    def test_metrics_recover_after_interruption(self):
        output = self.root / 'application.prom'
        APP.metrics(output, 'octelium', True, 123)
        previous = output.read_bytes()
        output.with_name(output.name + '.partial').write_text('interrupted old write')
        write = APP.write

        def interrupted(path, data):
            write(path, data)
            raise OSError('interrupted metrics write')

        with patch.object(APP, 'write', side_effect=interrupted), self.assertRaises(OSError):
            APP.metrics(output, 'octelium', False)
        self.assertEqual(output.read_bytes(), previous)
        APP.metrics(output, 'octelium', False)
        self.assertIn('check_success{app="octelium"} 0', output.read_text())
        self.assertEqual(output.stat().st_mode & 0o777, 0o600)
        self.assertEqual(list(self.root.glob('.application.prom-*')), [])


if __name__ == '__main__':
    unittest.main()

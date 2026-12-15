#!/usr/bin/env python3
"""Exercise fail-closed bootstrap ordering, idempotency, and restorable backups."""
from functools import partial
import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / 'clusters/homelab/apps/cleanuparr'
spec = importlib.util.spec_from_file_location('cleanuparr_bootstrap', APP / 'bootstrap.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class FakeApi:
    def __init__(self):
        self.calls = []
        self.configs = {name: {'enabled': True} for name in ('queue_cleaner', 'download_cleaner', 'malware_blocker', 'blacklist_sync', 'seeker')}
        self.configs['general'] = {'dryRun': False}
        self.configs['seeker'] = {'searchEnabled': True, 'proactiveSearchEnabled': True}
        self.instances = {'sonarr': [], 'radarr': []}
        self.clients = []
        self.rules = []

    def call(self, method, path, data=None):
        self.calls.append((method, path, data))
        if path.endswith('/test'):
            return {}
        name = path.rsplit('/', 1)[-1]
        if path == '/api/queue-rules/stall' or '/api/queue-rules/stall/' in path:
            collection = self.rules
        elif '/instances' in path:
            collection = self.instances[path.split('/')[3]]
        elif 'download_client' in path:
            collection = self.clients
            if method == 'GET':
                return {'clients': list(collection)}
        elif name in self.instances:
            return {'instances': list(self.instances[name])}
        else:
            if method == 'GET':
                return dict(self.configs[name])
            self.configs[name] = dict(data)
            return {}
        if method == 'GET':
            return list(collection)
        if method == 'POST':
            collection.append({'id': str(len(collection) + 1), **data})
        elif method == 'PUT':
            found = next(i for i in collection if i['id'] == name)
            found.update(data)
        return {}


class BootstrapTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for app in ('sonarr', 'radarr'):
            path = self.root / 'arr' / app
            path.mkdir(parents=True, mode=0o700)
            database = ('<PostgresHost>database</PostgresHost><PostgresPort>5432</PostgresPort>'
                        '<PostgresMainDb>sonarr</PostgresMainDb><PostgresUser>media</PostgresUser>'
                        '<PostgresPassword>private:secret\\value</PostgresPassword>') if app == 'sonarr' else ''
            config = path / 'config.xml'
            config.write_text(f'<Config><ApiKey>{app}-active-key</ApiKey>{database}</Config>')
            config.chmod(0o600)
            old_path = self.root / f'{app}-config-local'
            old_path.mkdir()
            (old_path / 'config.xml').write_text(f'<Config><ApiKey>{app}-old-key</ApiKey></Config>')
        self.credentials = self.root / 'credentials'
        self.credentials.mkdir()
        module.prepare_credentials(self.root / 'arr', self.credentials)
        (self.credentials / 'deluge-password').write_text('private-password\n')

    def reconcile(self, api):
        with patch.object(module, 'authenticate'):
            module.reconcile(api, self.root, self.credentials)

    def test_dry_run_precedes_integration_and_enable_and_repeat_does_not_duplicate(self):
        api = FakeApi()
        self.reconcile(api)
        writes = [call for call in api.calls if call[0] != 'GET']
        self.assertEqual(writes[0][1], '/api/configuration/general')
        self.assertTrue(writes[0][2]['dryRun'])
        self.assertEqual(writes[-1][1], '/api/configuration/queue_cleaner')
        self.assertTrue(writes[-1][2]['enabled'])
        self.reconcile(api)
        self.assertEqual([len(api.instances[x]) for x in ('sonarr', 'radarr')], [1, 1])
        for app, instances in api.instances.items():
            self.assertEqual(instances[0]['apiKey'], f'{app}-active-key')
        self.assertEqual(len(api.clients), 1)
        self.assertEqual(len(api.rules), 1)
        self.assertEqual(api.rules[0]['maxStrikes'], 168)
        self.assertEqual(api.rules[0]['privacyType'], 'Public')
        self.assertTrue(api.configs['general']['dryRun'])
        self.assertFalse(api.configs['download_cleaner']['enabled'])

    def test_masked_password_fails_before_enabling_jobs(self):
        (self.credentials / 'deluge-password').write_text('********\n')
        api = FakeApi()
        with self.assertRaisesRegex(RuntimeError, 'masked'):
            self.reconcile(api)
        self.assertFalse(api.configs['queue_cleaner']['enabled'])
        self.assertEqual(api.clients, [])

    def test_failed_dry_run_readback_never_enables_jobs(self):
        api = FakeApi()
        original = api.call
        def call(method, path, data=None):
            result = original(method, path, data)
            if method == 'GET' and path.endswith('/general'):
                return {'dryRun': False}
            return result
        api.call = call
        with self.assertRaisesRegex(RuntimeError, 'Dry-run verification'):
            self.reconcile(api)
        self.assertFalse(any(call[0] == 'POST' for call in api.calls))

    def test_readonly_query_file_escapes_password_and_never_embeds_it_in_shell(self):
        script = (self.credentials / 'query.sh').read_text()
        self.assertIn('default_transaction_read_only=on', script)
        self.assertNotIn('private', script)
        self.assertIn('private\\:secret\\\\value', (self.credentials / 'pgpass').read_text())
        for name in ('pgpass', 'query.sh'):
            self.assertEqual((self.credentials / name).stat().st_mode & 0o777, 0o600)
        for name in ('sonarr-api-key', 'radarr-api-key', 'deluge-password'):
            self.assertEqual((self.credentials / name).stat().st_mode & 0o777, 0o640)

    def test_missing_active_config_does_not_fall_back_to_local(self):
        (self.root / 'arr/radarr/config.xml').unlink()
        empty = self.root / 'missing-config'
        with self.assertRaises(FileNotFoundError):
            module.prepare_credentials(self.root / 'arr', empty)
        self.assertFalse(empty.exists())

    def test_ambiguous_api_key_does_not_publish_partial_credentials(self):
        config = self.root / 'arr/radarr/config.xml'
        config.write_text('<Config><ApiKey>one</ApiKey><ApiKey>two</ApiKey></Config>')
        empty = self.root / 'ambiguous-key'
        with self.assertRaisesRegex(RuntimeError, 'missing or ambiguous'):
            module.prepare_credentials(self.root / 'arr', empty)
        self.assertFalse(empty.exists())

    def test_existing_account_without_credentials_is_not_taken_over(self):
        class ExistingAccount:
            def call(self, method, path, data=None):
                if path == '/api/auth/status':
                    return {'setupCompleted': True}
                raise AssertionError('Existing account must not be mutated')
        with self.assertRaisesRegex(RuntimeError, 'refusing takeover'):
            module.authenticate(ExistingAccount(), self.root)
        self.assertFalse((self.root / 'bootstrap-admin.json').exists())

    def test_existing_incomplete_account_is_not_completed_with_new_credentials(self):
        class IncompleteAccount:
            def call(self, method, path, data=None):
                if path == '/api/auth/status':
                    return {'setupCompleted': False}
                if path == '/api/auth/setup/account':
                    raise RuntimeError('Cleanuparr API POST /api/auth/setup/account: HTTP 409')
                raise AssertionError('Must not complete another account')
        with self.assertRaisesRegex(RuntimeError, 'refusing takeover'):
            module.authenticate(IncompleteAccount(), self.root)
        self.assertFalse((self.root / 'bootstrap-admin.json').exists())

    def test_online_backup_reads_committed_wal_with_readonly_source(self):
        config = self.root / 'wal-config'
        config.mkdir()
        databases = []
        try:
            for name in ('cleanuparr.db', 'events.db', 'users.db'):
                db = sqlite3.connect(config / name)
                databases.append(db)
                db.execute('PRAGMA journal_mode=WAL')
                db.execute('PRAGMA wal_autocheckpoint=0')
                db.execute('CREATE TABLE sample (value TEXT)')
                db.commit()
                db.execute('PRAGMA wal_checkpoint(TRUNCATE)')
                db.execute('INSERT INTO sample VALUES (?)', ('recent WAL write',))
                db.commit()
            (config / 'bootstrap-admin.json').write_text('{}')
            # Keep writers open so committed records remain in WAL, as on the live app.
            for path in config.iterdir():
                path.chmod(0o400)
            config.chmod(0o500)
            destination = self.root / 'wal-backup'
            module.backup(config, destination)
            with tarfile.open(next(destination.glob('*.tar.gz'))) as archive:
                for name in ('cleanuparr.db', 'events.db', 'users.db'):
                    restored = self.root / ('restored-' + name)
                    restored.write_bytes(archive.extractfile(name).read())
                    with sqlite3.connect(restored) as restored_db:
                        self.assertEqual(restored_db.execute('SELECT value FROM sample').fetchone(),
                                         ('recent WAL write',))
        finally:
            config.chmod(0o700)
            for path in config.iterdir():
                path.chmod(0o600)
            for db in databases:
                db.close()

    def test_clean_wal_backup_uses_private_copy_and_preserves_read_only_source(self):
        config = self.root / 'cold'
        config.mkdir()
        names = ('cleanuparr.db', 'events.db', 'users.db')
        for name in names:
            db = sqlite3.connect(config / name)
            self.assertEqual(db.execute('PRAGMA journal_mode=WAL').fetchone(), ('wal',))
            db.execute('CREATE TABLE sample AS SELECT ? AS value', (name,))
            db.commit()
            db.close()
        (config / 'bootstrap-admin.json').write_text('{}')
        before = {path.name: path.read_bytes() for path in config.iterdir()}
        self.assertEqual(set(before), {*names, 'bootstrap-admin.json'})
        destination = self.root / 'archives'
        config.chmod(0o500)
        try:
            with patch.object(module.shutil, 'copyfile', wraps=module.shutil.copyfile) as copy:
                module.backup(config, destination)
                self.assertEqual(copy.call_count, 3)
                for call in copy.call_args_list:
                    self.assertFalse(call.args[1].exists())
            self.assertEqual(before, {path.name: path.read_bytes() for path in config.iterdir()})
        finally:
            config.chmod(0o700)
        with tarfile.open(next(destination.glob('*.tar.gz'))) as archive:
            for name in names:
                restored = self.root / name
                restored.write_bytes(archive.extractfile(name).read())
                db = sqlite3.connect(restored)
                self.assertEqual(db.execute('PRAGMA integrity_check').fetchone(), ('ok',))
                self.assertEqual(db.execute('SELECT value FROM sample').fetchone(), (name,))
                db.close()

    def test_closed_wal_rejects_a_racing_writer_or_incomplete_copy(self):
        path = self.root / 'sample.db'
        db = sqlite3.connect(path)
        db.execute('PRAGMA journal_mode=WAL')
        db.execute('CREATE TABLE sample (v TEXT)')
        db.close()
        copy = module.shutil.copyfile
        for suffix in ('-wal', '-shm', '-journal', 'truncated', 'late-wal'):
            def race(src, dst):
                copy(src, dst)
                if suffix == 'truncated':
                    dst.write_bytes(b'')
                elif suffix != 'late-wal':
                    (self.root / ('sample.db' + suffix)).touch()
            with self.subTest(suffix=suffix), patch.object(module.shutil, 'copyfile', side_effect=race):
                with self.assertRaisesRegex(RuntimeError, 'Database changed'):
                    with module.backup_source(path):
                        if suffix == 'late-wal':
                            (self.root / 'sample.db-wal').touch()
            for file in self.root.glob('sample.db-*'):
                file.unlink()

    def make_backup_config(self):
        config = self.root / 'config'
        config.mkdir()
        for name in ('cleanuparr.db', 'events.db', 'users.db'):
            db = sqlite3.connect(config / name)
            db.execute('CREATE TABLE sample (value TEXT)')
            db.execute('INSERT INTO sample VALUES (?)', (name,))
            db.commit()
            db.close()
        (config / 'bootstrap-admin.json').write_text(json.dumps({'password': 'private'}))
        (config / 'DataProtection-Keys').mkdir()
        (config / 'DataProtection-Keys/key.xml').write_text('private-key')
        return config

    def test_backup_restores_databases_and_credentials(self):
        config = self.make_backup_config()
        destination = self.root / 'backup'
        module.backup(config, destination)
        archive = next(destination.glob('*.tar.gz'))
        self.assertEqual(archive.stat().st_mode & 0o777, 0o600)
        with tarfile.open(archive) as stream:
            self.assertIn('DataProtection-Keys/key.xml', stream.getnames())
            restored = self.root / 'restored.db'
            restored.write_bytes(stream.extractfile('cleanuparr.db').read())
        db = sqlite3.connect(restored)
        self.assertEqual(db.execute('SELECT value FROM sample').fetchone(), ('cleanuparr.db',))
        db.close()

    def test_backup_cli_prunes_only_on_schedule(self):
        config = self.make_backup_config()
        destination = self.root / 'backup'
        destination.mkdir()
        expired = destination / '20000101T000000Z.tar.gz'
        recent = destination / '20000102T000000Z.tar.gz'
        now = time.time()
        for path, age in ((expired, 15 * 86400), (recent, 13 * 86400)):
            path.touch()
            os.utime(path, (now - age, now - age))

        backup = partial(module.backup, config, destination)
        for command, stamp in (('initial-backup', '20200101T000000Z'), ('backup', '20200102T000000Z')):
            with self.subTest(command=command), patch.object(sys, 'argv', ['bootstrap.py', command]), \
                    patch.object(module, 'backup', side_effect=backup), \
                    patch.object(module.time, 'strftime', return_value=stamp):
                module.main()
                self.assertTrue(tarfile.is_tarfile(destination / (stamp + '.tar.gz')))
                self.assertTrue(recent.exists())
                self.assertEqual(expired.exists(), command == 'initial-backup')

    def test_initial_backup_preserves_existing_archive_on_timestamp_collision(self):
        config = self.make_backup_config()
        destination = self.root / 'backup'
        destination.mkdir()
        stamp = '20200101T000000Z'
        archive = destination / (stamp + '.tar.gz')
        archive.write_bytes(b'existing archive')
        with patch.object(module.time, 'strftime', return_value=stamp):
            with self.assertRaisesRegex(RuntimeError, 'Initial backup archive already exists'):
                module.backup(config, destination, prune=False)
        self.assertEqual(archive.read_bytes(), b'existing archive')
        self.assertEqual(list(destination.iterdir()), [archive])


class ManifestTests(unittest.TestCase):
    def test_backup_job_identities_and_deny_policy(self):
        rendered = subprocess.check_output(['kubectl', 'kustomize', str(APP)], timeout=20)
        resources = json.loads(subprocess.check_output(
            ['yq', 'ea', '-o=json', '[.]', '-'], input=rendered, timeout=10,
        ))
        by_name = {(resource['kind'], resource['metadata']['name']): resource for resource in resources}
        cron_name = 'cleanuparr-config-backup'
        hook_name = 'cleanuparr-initial-backup'
        cron = by_name[('CronJob', cron_name)]
        hook = by_name[('Job', hook_name)]
        policy = by_name[('NetworkPolicy', cron_name)]
        self.assertEqual(policy['metadata']['namespace'], 'media')
        self.assertEqual(policy['spec'], {
            'podSelector': {'matchLabels': {'app.kubernetes.io/name': cron_name}},
            'policyTypes': ['Ingress', 'Egress'],
        })
        self.assertEqual({name for kind, name in by_name if kind == 'ServiceAccount'}, {cron_name, hook_name})
        self.assertTrue({'Role', 'RoleBinding', 'ClusterRole', 'ClusterRoleBinding'}
                        .isdisjoint(kind for kind, _ in by_name))

        for workload, template, command in (
            (cron, cron['spec']['jobTemplate']['spec']['template'], 'backup'),
            (hook, hook['spec']['template'], 'initial-backup'),
        ):
            name = workload['metadata']['name']
            with self.subTest(workload=name):
                account = by_name[('ServiceAccount', name)]
                self.assertEqual(account['metadata']['namespace'], 'media')
                self.assertEqual(account['metadata']['annotations']['argocd.argoproj.io/sync-wave'], '-2')
                self.assertIs(account['automountServiceAccountToken'], False)
                self.assertEqual(template['spec']['serviceAccountName'], name)
                self.assertIs(template['spec']['automountServiceAccountToken'], False)
                self.assertEqual(template['metadata']['labels']['app.kubernetes.io/name'], cron_name)
                self.assertEqual(template['spec']['containers'][0]['command'],
                                 ['/usr/bin/python3', '/bootstrap/bootstrap.py', command])

    def test_run_as_and_volume_boundaries(self):
        manifest = APP / 'reconcile-job.yaml'
        job = json.loads(subprocess.check_output(['yq', '-o=json', '.', str(manifest)], timeout=10))
        pod = job['spec']['template']['spec']
        self.assertFalse(pod['automountServiceAccountToken'])
        self.assertEqual({key: pod['securityContext'][key] for key in ('runAsUser', 'runAsGroup', 'fsGroup')},
                         {'runAsUser': 1000, 'runAsGroup': 1000, 'fsGroup': 1000})
        prepare, postgres = pod['initContainers']
        self.assertEqual([prepare['securityContext']['runAsUser'], postgres['securityContext']['runAsUser']],
                         [65534, 65534])
        claims = {volume['name']: volume['persistentVolumeClaim'] for volume in pod['volumes']
                  if 'persistentVolumeClaim' in volume}
        for app in ('sonarr', 'radarr'):
            self.assertEqual(claims[f'{app}-config'], {'claimName': f'{app}-config-qnap', 'readOnly': True})
            mounts = [mount for mount in prepare['volumeMounts'] if mount['name'] == f'{app}-config']
            self.assertEqual(mounts, [{'name': f'{app}-config', 'mountPath': f'/arr/{app}/config.xml',
                                       'subPath': 'active/config.xml', 'readOnly': True}])
        self.assertEqual(next(volume['emptyDir']['medium'] for volume in pod['volumes']
                              if volume['name'] == 'credentials'), 'Memory')
        reconcile = pod['containers'][0]
        self.assertEqual({mount['subPath']: mount['readOnly'] for mount in reconcile['volumeMounts']
                          if mount['name'] == 'credentials'},
                         {'sonarr-api-key': True, 'radarr-api-key': True, 'deluge-password': True})
        self.assertEqual({mount['subPath']: mount.get('readOnly', False) for mount in postgres['volumeMounts']
                          if mount['name'] == 'credentials'},
                         {'pgpass': True, 'query.sh': True, 'deluge-password': False})
        self.assertEqual({mount['name'] for mount in reconcile['volumeMounts']},
                         {'local-config', 'bootstrap', 'tmp', 'credentials'})


if __name__ == '__main__':
    unittest.main()

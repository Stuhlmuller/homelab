#!/usr/bin/env python3
"""Exercise fail-closed bootstrap ordering, idempotency, and restorable backups."""
import importlib.util
import json
from pathlib import Path
import sqlite3
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('cleanuparr_bootstrap', ROOT / 'clusters/homelab/apps/cleanuparr/bootstrap.py')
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
            path.mkdir(parents=True)
            (path / 'config.xml').write_text('<Config><ApiKey>private-key</ApiKey></Config>')
        self.credentials = self.root / 'credentials'
        self.credentials.mkdir()
        (self.credentials / 'deluge-password').write_text('private-password\n')

    def reconcile(self, api):
        with patch.object(module, 'authenticate'):
            module.reconcile(api, self.root, self.root / 'arr', self.credentials)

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
        (self.root / 'arr/sonarr/config.xml').write_text('<Config><PostgresHost>database</PostgresHost><PostgresPort>5432</PostgresPort><PostgresMainDb>sonarr</PostgresMainDb><PostgresUser>media</PostgresUser><PostgresPassword>private:secret\\value</PostgresPassword></Config>')
        module.prepare_deluge(self.root / 'arr', self.credentials)
        script = (self.credentials / 'query.sh').read_text()
        self.assertIn('default_transaction_read_only=on', script)
        self.assertNotIn('private', script)
        self.assertIn('private\\:secret\\\\value', (self.credentials / 'pgpass').read_text())
        self.assertEqual((self.credentials / 'pgpass').stat().st_mode & 0o777, 0o600)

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

    def test_backup_restores_databases_and_credentials(self):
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


if __name__ == '__main__':
    unittest.main()

#!/usr/bin/env python3
"""Run the rendered manual restore against local PostgreSQL 14 fixture data."""

import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
BACKUP = '20260102T030405Z'
OPERATION = '20261206T030405Z'
NEXT_OPERATION = '20261206T040506Z'
DATABASES = ('sonarr-main', 'sonarr-log', 'radarr-main', 'radarr-log', 'prowlarr-main', 'prowlarr-log')
FILES = ('globals.sql', *(f'{database}.dump' for database in DATABASES))


def run(*args, env=None, **kwargs):
    return subprocess.run(args, env=env, capture_output=True, text=True, timeout=75, **kwargs)


def postgres_14_directory():
    for directory in os.get_exec_path():
        initdb = Path(directory) / 'initdb'
        if os.access(initdb, os.X_OK) and run(initdb, '--version', check=True).stdout.startswith('initdb (PostgreSQL) 14.'):
            return directory
    raise AssertionError('PostgreSQL 14 server tools are required by the recovery fixture')


class MediaRestoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        overlay = ROOT / 'clusters/homelab/apps/media-postgres-recovery'
        rendered = subprocess.check_output(['kubectl', 'kustomize', str(overlay)], timeout=20)
        documents = json.loads(subprocess.check_output(['yq', 'ea', '-o=json', '[.]', '-'], input=rendered, timeout=15))
        job, = (document for document in documents if document['kind'] == 'Job')
        cls.command = job['spec']['template']['spec']['containers'][0]['command']
        assert cls.command[:2] == ['/bin/sh', '-ec']
        assert any(item['name'] == 'RESTORE_ID' for item in job['spec']['template']['spec']['containers'][0]['env'])
        temp = tempfile.TemporaryDirectory(prefix='media-pg-fixture-')
        cls.addClassCleanup(temp.cleanup)
        cls.source = Path(temp.name)
        cls.environment = {'PATH': postgres_14_directory() + os.pathsep + os.environ['PATH'], 'LC_ALL': 'C'}
        socket = cls.source / 'socket'
        socket.mkdir()
        cls.source_data = cls.source / 'data'
        run('initdb', '-D', cls.source_data, '-U', 'media_apps', '--locale=C', '--encoding=UTF8',
            '--auth-local=trust', '--auth-host=reject', env=cls.environment, check=True)
        cls.start(cls.source_data, socket)
        try:
            cls.sql(socket, 'postgres', 'CREATE TABLE marker (value int); INSERT INTO marker VALUES (7)')
            cls.dump(socket, 'postgres', cls.source / 'verified.dump')
            cls.sql(socket, 'postgres', 'UPDATE marker SET value=99')
            cls.dump(socket, 'postgres', cls.source / 'different.dump')
            cls.sql(socket, 'postgres', 'CREATE DATABASE empty_fixture')
            cls.dump(socket, 'empty_fixture', cls.source / 'empty.dump')
        finally:
            cls.stop(cls.source_data)

    @classmethod
    def start(cls, data, socket):
        run('pg_ctl', '-D', data, '-l', data.parent / 'postgres.log', '-o',
            f"-c listen_addresses= -c unix_socket_directories={socket}", '-w', 'start', env=cls.environment, check=True)

    @classmethod
    def stop(cls, data):
        run('pg_ctl', '-D', data, '-m', 'fast', '-w', 'stop', env=cls.environment, check=True)

    @classmethod
    def sql(cls, socket, database, sql):
        return run('psql', '-XAtq', '-h', socket, '-U', 'media_apps', '-d', database,
                   '-v', 'ON_ERROR_STOP=1', '-c', sql, env=cls.environment, check=True).stdout.strip()

    @classmethod
    def dump(cls, socket, database, file):
        run('pg_dump', '-h', socket, '-U', 'media_apps', '--no-acl', '--no-owner', '-Fc', '-f', file, database,
            env=cls.environment, check=True)

    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix='media-pg-case-')
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.work = self.root / 'work'
        self.target = self.root / 'target'
        self.current = self.target / 'pgdata'
        self.backup = self.root / 'backup/logical-backups' / BACKUP
        self.socket = self.root / 'socket'
        for path in (self.work, self.target, self.backup, self.socket):
            path.mkdir(parents=True)
        (self.root / 'POSTGRES_PASSWORD').write_text('fixture-only\n')
        (self.backup / 'globals.sql').write_text('CREATE ROLE media_apps;\n')
        for name in FILES[1:]:
            shutil.copyfile(self.source / 'verified.dump', self.backup / name)
        self.write_manifest()

    def write_manifest(self):
        # The existing producer prefixes the six dumps with ./.
        records = []
        for name in FILES:
            checksum = hashlib.sha256((self.backup / name).read_bytes()).hexdigest()
            member = name if name == 'globals.sql' else f'./{name}'
            records.append(f'{checksum}  {member}\n')
        (self.backup / 'SHA256SUMS').write_text(''.join(records))

    def previous(self, operation=OPERATION):
        return self.target / f'pgdata.pre-restore-op-{operation}'

    def restore(self, operation=OPERATION, *, fault=None, change_archive=False, occupy_previous=False):
        shutil.rmtree(self.work)
        self.work.mkdir()
        shell = self.command[2]
        # Substitute the manifest's mount roots and CI locale, retaining its commands and inputs.
        for mount, destination in (
            ('/run/secrets/media-postgres', self.root), ('/backup', self.root / 'backup'),
            ('/target', self.target), ('/work', self.work),
        ):
            shell = shell.replace(mount, str(destination))
        shell = shell.replace('--locale=en_US.utf8', '--locale=C')
        env = self.environment | {'BACKUP_ID': BACKUP, 'TMPDIR': str(self.work)}
        if operation is not None:
            env['RESTORE_ID'] = operation
        if fault == 'after-journal':
            journal_write = r"""(set -C; printf '%s\n' "$restore_record" > "$in_progress")"""
            self.assertEqual(shell.count(journal_write), 1)
            shell = shell.replace(journal_write, journal_write + '\n  kill -KILL $$')
        elif fault:
            mock = self.root / 'mock'
            mock.mkdir(exist_ok=True)
            mv = mock / 'mv'
            executable = shlex.quote(shutil.which('mv', path=env['PATH']))
            mv.write_text(f'''#!/bin/sh
case "$3" in
  */pgdata) swap=first ;;
  */pgdata.restoring-*) swap=second ;;
  *) exec {executable} "$@" ;;
esac
if [ "$FIXTURE_STOP" = "before-$swap" ]; then kill -KILL "$PPID"; exit 1; fi
{executable} "$@"
if [ "$FIXTURE_STOP" = "after-$swap" ]; then kill -KILL "$PPID"; fi
''')
            mv.chmod(0o700)
            env.update(PATH=f"{mock}:{env['PATH']}", FIXTURE_STOP=fault)
        if change_archive or occupy_previous:
            mock = self.root / 'mock'
            mock.mkdir(exist_ok=True)
            pg_ctl = mock / 'pg_ctl'
            executable = shlex.quote(shutil.which('pg_ctl', path=env['PATH']))
            if change_archive:
                substitute = shlex.quote(str(self.source / 'different.dump'))
                member = shlex.quote(str(self.backup / 'sonarr-main.dump'))
                change = f'cp {substitute} {member}'
            else:
                change = f'mkdir {shlex.quote(str(self.previous(operation)))}'
            pg_ctl.write_text(f'''#!/bin/sh
set -eu
{executable} "$@"
case "$*" in
  *"--mode=fast --wait stop") {change} ;;
esac
''')
            pg_ctl.chmod(0o700)
            env['PATH'] = f"{mock}:{env['PATH']}"
        return run(*self.command[:2], shell, env=env)

    def verify_sql(self, data, expression):
        self.start(data, self.socket)
        try:
            return self.sql(self.socket, 'sonarr-main', expression)
        finally:
            self.stop(data)

    def assert_restored(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.current.is_dir())

    def test_invalid_manifests_never_promote(self):
        manifest = self.backup / 'SHA256SUMS'
        lines = manifest.read_text().splitlines(keepends=True)
        for name, records in (
            ('only globals', lines[:1]), ('missing last member', lines[:-1]),
            ('duplicate', [*lines, lines[0]]), ('additional', [*lines, 'a' * 64 + '  extra.dump\n']),
            ('invalid hash', ['z' * 64 + '  globals.sql\n', *lines[1:]]),
            ('traversal', [lines[0], lines[1].replace('./', '../'), *lines[2:]]),
        ):
            with self.subTest(name=name):
                manifest.write_text(''.join(records))
                self.assertNotEqual(self.restore().returncode, 0)
                self.assertFalse(self.current.exists())
                self.assertFalse(any(self.target.iterdir()))
        manifest.write_text(''.join(lines))
        shutil.copyfile(self.source / 'different.dump', self.backup / 'sonarr-main.dump')
        self.assertNotEqual(self.restore().returncode, 0)
        self.assertFalse(self.current.exists())
        self.assertFalse(any(self.target.iterdir()))

    def test_checksum_member_symlink_rejected(self):
        member = self.backup / 'sonarr-main.dump'
        member.unlink()
        member.symlink_to(self.source / 'verified.dump')
        self.assertNotEqual(self.restore().returncode, 0)
        self.assertFalse(self.current.exists())

    def test_archive_changed_after_verification_never_promotes(self):
        result = self.restore(change_archive=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('sonarr-main.dump: FAILED', result.stdout)
        self.assertFalse(self.current.exists())
        self.assertFalse((self.target / f'pgdata.restoring-op-{OPERATION}/.logical-restore-complete').exists())
        self.assertTrue((self.target / '.logical-restore-in-progress').exists())

    def test_empty_database_from_historical_backup(self):
        shutil.copyfile(self.source / 'empty.dump', self.backup / 'sonarr-main.dump')
        self.write_manifest()
        self.assert_restored(self.restore())
        self.assertEqual(self.verify_sql(self.current, "SELECT count(*) FROM pg_tables WHERE schemaname='public'"), '0')

    def test_same_operation_retry_and_new_operation_on_same_archive(self):
        self.assert_restored(self.restore())
        self.assertEqual(self.verify_sql(self.current, 'SELECT value FROM marker'), '7')
        self.verify_sql(self.current, 'UPDATE marker SET value=99')
        result = self.restore()
        self.assert_restored(result)
        self.assertIn('already complete', result.stdout)
        self.assertEqual(self.verify_sql(self.current, 'SELECT value FROM marker'), '99')
        self.assert_restored(self.restore(NEXT_OPERATION))
        self.assertEqual(self.verify_sql(self.current, 'SELECT value FROM marker'), '7')
        self.assertEqual(self.verify_sql(self.previous(NEXT_OPERATION), 'SELECT value FROM marker'), '99')
        self.assertNotEqual(self.restore().returncode, 0)
        self.assertEqual(self.verify_sql(self.current, 'SELECT value FROM marker'), '7')

    def test_interrupted_swaps_finish_original_operation_without_source(self):
        for point in ('before-first', 'after-first', 'before-second', 'after-second'):
            with self.subTest(point=point):
                shutil.copytree(self.source_data, self.current)
                self.assertEqual(self.restore(fault=point).returncode, -9)
                self.assertTrue((self.target / '.logical-restore-in-progress').exists())
                missing = self.backup.with_name('temporarily-unavailable')
                self.backup.rename(missing)
                try:
                    self.assert_restored(self.restore())
                    self.assertEqual(self.verify_sql(self.current, 'SELECT value FROM marker'), '7')
                    self.assertTrue(self.previous().is_dir())
                    self.assertFalse((self.target / '.logical-restore-in-progress').exists())
                finally:
                    missing.rename(self.backup)
                    for path in self.target.iterdir():
                        if path.is_dir():
                            shutil.rmtree(path)
                        else:
                            path.unlink()

    def test_previous_directory_created_during_restore_is_not_replaced(self):
        shutil.copytree(self.source_data, self.current)
        sentinel = self.current / 'retain'
        sentinel.write_text('keep')
        result = self.restore(occupy_previous=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(sentinel.read_text(), 'keep')
        self.assertTrue(self.previous().is_dir())
        self.assertEqual(list(self.previous().iterdir()), [])
        self.assertTrue((self.target / '.logical-restore-in-progress').exists())

    def test_unowned_directories_are_rejected_before_writing_journal(self):
        for occupied in (self.target / f'pgdata.restoring-op-{OPERATION}', self.previous()):
            with self.subTest(directory=occupied.name):
                occupied.mkdir()
                sentinel = occupied / 'retain'
                sentinel.write_text('keep')
                result = self.restore(fault='after-journal')
                self.assertEqual(result.returncode, 1)
                self.assertFalse((self.target / '.logical-restore-in-progress').exists())
                self.assertFalse(self.current.exists())
                self.assertEqual(sentinel.read_text(), 'keep')
                sentinel.unlink()
                occupied.rmdir()

    def test_legacy_interrupted_swap_can_finish(self):
        self.assert_restored(self.restore())
        staged = self.target / f'pgdata.restoring-{BACKUP}'
        self.current.rename(staged)
        (staged / '.logical-restore-complete').write_text(f'{BACKUP}\n')
        (self.target / '.logical-restore-in-progress').write_text(f'{BACKUP}\n')
        self.backup.rename(self.backup.with_name('temporarily-unavailable'))
        self.assert_restored(self.restore(None))
        self.assertEqual(self.verify_sql(self.current, 'SELECT value FROM marker'), '7')

    def test_legacy_completion_and_existing_previous_directory(self):
        shutil.copytree(self.source_data, self.current)
        (self.current / '.logical-restore-complete').write_text(f'{BACKUP}\n')
        self.assert_restored(self.restore(None))
        previous = self.previous()
        previous.mkdir()
        sentinel = previous / 'retained'
        sentinel.write_text('keep')
        self.assertNotEqual(self.restore().returncode, 0)
        self.assertEqual(sentinel.read_text(), 'keep')
        self.assertEqual((self.current / '.logical-restore-complete').read_text(), f'{BACKUP}\n')
        self.assert_restored(self.restore(NEXT_OPERATION))
        self.assertEqual(self.verify_sql(self.current, 'SELECT value FROM marker'), '7')
        self.assertEqual(sentinel.read_text(), 'keep')


if __name__ == '__main__':
    unittest.main()

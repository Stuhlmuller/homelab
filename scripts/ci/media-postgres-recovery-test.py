#!/usr/bin/env python3
"""Check media recovery manifests and run the manual restore against PostgreSQL 14."""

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


def render_app(name):
    overlay = ROOT / 'clusters/homelab/apps' / name
    rendered = subprocess.check_output(['kubectl', 'kustomize', str(overlay)], timeout=20)
    return json.loads(subprocess.check_output(['yq', 'ea', '-o=json', '[.]', '-'], input=rendered, timeout=15))


class MediaScheduledJobIdentityTests(unittest.TestCase):
    def test_scheduled_jobs_have_dedicated_tokenless_accounts_and_early_policies(self):
        app_label = 'app.kubernetes.io/name'
        wave = 'argocd.argoproj.io/sync-wave'
        backup_egress = [
            {
                'to': [{'podSelector': {'matchLabels': {app_label: 'media-postgres'}}}],
                'ports': [{'protocol': 'TCP', 'port': 5432}],
            },
            {
                'to': [{
                    'namespaceSelector': {'matchLabels': {'kubernetes.io/metadata.name': 'kube-system'}},
                    'podSelector': {'matchLabels': {'k8s-app': 'kube-dns'}},
                }],
                'ports': [{'protocol': 'UDP', 'port': 53}, {'protocol': 'TCP', 'port': 53}],
            },
        ]
        for app in ('media-postgres', 'media-postgres-recovery'):
            documents = render_app(app)
            resources = {(item['kind'], item['metadata']['name']): item for item in documents}
            for name, egress in (
                ('media-postgres-backup', backup_egress),
                ('media-postgres-restore-verification', []),
            ):
                with self.subTest(app=app, cronjob=name):
                    cronjob = resources[('CronJob', name)]
                    template = cronjob['spec']['jobTemplate']['spec']['template']
                    pod = template['spec']
                    account = resources[('ServiceAccount', name)]
                    policy = resources[('NetworkPolicy', name)]
                    self.assertEqual(pod['serviceAccountName'], name)
                    self.assertIs(pod['automountServiceAccountToken'], False)
                    self.assertIs(account['automountServiceAccountToken'], False)
                    self.assertFalse(account.get('secrets'))
                    self.assertFalse(account.get('imagePullSecrets'))
                    self.assertEqual(account['metadata']['namespace'], cronjob['metadata']['namespace'])
                    self.assertEqual(policy['metadata']['namespace'], cronjob['metadata']['namespace'])
                    self.assertEqual(template['metadata']['labels'][app_label], name)
                    self.assertEqual(policy['spec']['podSelector'], {'matchLabels': {app_label: name}})
                    self.assertCountEqual(policy['spec']['policyTypes'], ['Ingress', 'Egress'])
                    self.assertEqual(policy['spec'].get('ingress', []), [])
                    self.assertEqual(policy['spec'].get('egress', []), egress)
                    cronjob_wave = int(cronjob['metadata'].get('annotations', {}).get(wave, 0))
                    for prerequisite in (account, policy):
                        self.assertLess(int(prerequisite['metadata']['annotations'][wave]), cronjob_wave)
            self.assertFalse(any(kind in ('RoleBinding', 'ClusterRoleBinding') for kind, _ in resources))


class MediaRestoreTests(unittest.TestCase):
    writer_source = '10.1.0.2:/homelab/media-media-postgres-data-nfs41-pvc-01234567-abcd-4abc-8def-0123456789ab'
    @classmethod
    def setUpClass(cls):
        documents = render_app('media-postgres-recovery')
        job, = (document for document in documents if document['kind'] == 'Job')
        cls.recovery_resources = documents
        cls.restore_job = job
        cls.command = job['spec']['template']['spec']['containers'][0]['command']
        assert cls.command[:2] == ['/bin/sh', '-ec']
        assert any(item['name'] == 'RESTORE_ID' for item in job['spec']['template']['spec']['containers'][0]['env'])
        cls.app_resources = render_app('media-postgres')
        storage_render = subprocess.check_output(
            ['kubectl', 'kustomize', str(ROOT / 'clusters/homelab/platform/storage')], timeout=20
        )
        cls.storage_resources = json.loads(subprocess.check_output(
            ['yq', 'ea', '-o=json', '[.]', '-'], input=storage_render, timeout=15
        ))
        cls.verifier_script = (ROOT / 'clusters/homelab/apps/media-postgres/verify-restore.sh').read_text()
        cls.writer_validation_script = (ROOT / 'clusters/homelab/apps/media-postgres/validate-writer-data.sh').read_text()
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

    def test_scheduled_verifier_uses_retained_nfs41_target_only(self):
        resources = {(item['kind'], item['metadata']['name']): item for item in self.app_resources}
        cronjob = resources[('CronJob', 'media-postgres-restore-verification')]
        pod = cronjob['spec']['jobTemplate']['spec']['template']['spec']
        claims = {volume['name']: volume['persistentVolumeClaim']
                  for volume in pod['volumes'] if 'persistentVolumeClaim' in volume}
        self.assertEqual(claims['backup'], {
            'claimName': 'data-media-postgres-0', 'readOnly': True,
        })
        self.assertEqual(claims['target']['claimName'], 'media-postgres-restore-nfs41')
        self.assertIs(pod['automountServiceAccountToken'], False)
        restore_claim = resources[('PersistentVolumeClaim', 'media-postgres-restore-nfs41')]
        self.assertEqual(restore_claim['spec']['storageClassName'], 'qnap-nfs41-retain')
        self.assertEqual(restore_claim['spec']['resources']['requests']['storage'], '20Gi')
        self.assertIn('Prune=false,Delete=false', restore_claim['metadata']['annotations']
                      ['argocd.argoproj.io/sync-options'])
        preserved = resources[('PersistentVolumeClaim', 'media-postgres-qnap')]
        self.assertEqual(preserved['spec']['storageClassName'], 'nfs-default')
        self.assertEqual(preserved['spec']['resources']['requests']['storage'], '20Gi')
        writer_target = resources[('PersistentVolumeClaim', 'media-postgres-data-nfs41')]
        self.assertEqual(writer_target['spec']['storageClassName'], 'qnap-nfs41-retain')
        self.assertEqual(writer_target['spec']['accessModes'], ['ReadWriteOnce'])
        self.assertEqual(writer_target['spec']['resources']['requests']['storage'], '20Gi')
        self.assertEqual(writer_target['metadata']['labels'], preserved['metadata']['labels'])
        self.assertIn('Prune=false,Delete=false', writer_target['metadata']['annotations']
                      ['argocd.argoproj.io/sync-options'])
        self.assertEqual(writer_target['metadata']['annotations']['argocd.argoproj.io/sync-wave'], '-2')
        statefulset = resources[('StatefulSet', 'media-postgres-local')]
        statefulset_pod = statefulset['spec']['template']['spec']
        self.assertEqual(statefulset['metadata']['name'], 'media-postgres-local')
        self.assertEqual(statefulset['spec']['serviceName'], 'media-postgres')
        self.assertEqual(statefulset['spec']['selector']['matchLabels'], {
            'app.kubernetes.io/name': 'media-postgres', 'app.kubernetes.io/instance': 'local',
        })
        self.assertEqual(next(volume['persistentVolumeClaim']['claimName']
                              for volume in statefulset_pod['volumes'] if volume['name'] == 'qnap-data'),
                         writer_target['metadata']['name'])
        self.assertEqual([container['name'] for container in statefulset_pod['initContainers']],
                         ['require-real-password', 'validate-existing-data'])
        self.assertEqual(statefulset_pod['containers'][0]['command'], ['postgres'])
        self.assertFalse(any(container['name'] in {'import-stopped-database', 'initdb'}
                             for container in statefulset_pod['initContainers']))
        self.assertFalse(any(volume['name'] == 'retired-data' for volume in statefulset_pod['volumes']))
        self.assertNotIn('nodeSelector', statefulset_pod)
        writer_config = next(item for item in self.app_resources
                             if item['kind'] == 'ConfigMap'
                             and item['metadata']['name'].startswith('media-postgres-writer-validation-'))
        self.assertIn('validate-writer-data.sh', writer_config['data'])
        writer_script_volume = next(volume for volume in statefulset_pod['volumes']
                                    if volume['name'] == 'writer-validation')
        self.assertEqual(writer_script_volume['configMap']['name'], writer_config['metadata']['name'])
        self.assertEqual(statefulset_pod['initContainers'][1]['command'],
                         ['/bin/sh', '/startup/validate-writer-data.sh'])
        recovery_volumes = {volume['name']: volume for volume in
                            self.restore_job['spec']['template']['spec']['volumes']}
        self.assertEqual(recovery_volumes['qnap-data']['persistentVolumeClaim']['claimName'],
                         writer_target['metadata']['name'])
        self.assertEqual(recovery_volumes['backup']['persistentVolumeClaim'], {
            'claimName': 'data-media-postgres-0', 'readOnly': True,
        })
        restore_job_script = self.command[2]
        self.assertLess(restore_job_script.index('verify_nfs41_target /target'),
                        restore_job_script.index('> "$in_progress"'))
        for resource in self.app_resources + self.recovery_resources:
            spec = resource.get('spec', {})
            if resource['kind'] == 'CronJob':
                spec = spec['jobTemplate']['spec']
            pod_spec = spec.get('template', {}).get('spec', spec)
            claims_in_use = {v['persistentVolumeClaim']['claimName']
                             for v in pod_spec.get('volumes', []) if 'persistentVolumeClaim' in v}
            if resource['kind'] == 'StatefulSet' and resource['metadata']['name'] == 'media-postgres-local':
                self.assertIn(writer_target['metadata']['name'], claims_in_use)
            elif resource['kind'] == 'Job' and resource['metadata']['name'].startswith('media-postgres-restore-'):
                self.assertIn(writer_target['metadata']['name'], claims_in_use)
            else:
                self.assertNotIn(writer_target['metadata']['name'], claims_in_use, resource['metadata']['name'])
        storage_class = next(item for item in self.storage_resources
                             if item['kind'] == 'StorageClass'
                             and item['metadata']['name'] == 'qnap-nfs41-retain')
        self.assertEqual(storage_class['provisioner'], 'k8s-sigs.io/qnap-nfs')
        self.assertEqual(storage_class['mountOptions'], ['nfsvers=4.1', 'hard', 'local_lock=none'])
        self.assertEqual(storage_class['reclaimPolicy'], 'Retain')
        self.assertFalse(storage_class['allowVolumeExpansion'])
        self.assertIn('Prune=false,Delete=false', storage_class['metadata']['annotations']
                      ['argocd.argoproj.io/sync-options'])
        qualification = next(item for item in self.storage_resources
                             if item['kind'] == 'StorageClass'
                             and item['metadata']['name'] == 'qnap-nfs41-qualification')
        self.assertEqual(qualification['mountOptions'], ['nfsvers=4.1', 'hard'])
        guard = self.verifier_script.index('verify_nfs41_target /target')
        first_target_write = self.verifier_script.index('mktemp -d /target/rehearsal.')
        self.assertLess(guard, first_target_write)
        verifier_config = next(item for item in self.app_resources
                               if item['kind'] == 'ConfigMap'
                               and item['metadata']['name'].startswith('media-postgres-restore-verification-'))
        verifier_script_volume = next(volume for volume in pod['volumes'] if volume['name'] == 'script')
        self.assertEqual(verifier_script_volume['configMap']['name'], verifier_config['metadata']['name'])
        statefulset_volumes = statefulset['spec']['template']['spec']['volumes']
        self.assertFalse(any(volume.get('configMap', {}).get('name') == verifier_config['metadata']['name']
                             for volume in statefulset_volumes))

    def test_scheduled_restore_separates_scheduling_lag_from_transaction_time(self):
        config = next(item for item in self.app_resources if item['kind'] == 'ConfigMap'
                      and item['metadata']['name'].startswith('media-postgres-restore-verification-'))
        script = config['data']['transaction-times.awk']
        self.assertIn('-f /scripts/transaction-times.awk', config['data']['verify-restore.sh'])
        rows = '0 1 10000 0 1765000000 0 9000\n1 2 8000 0 1765000000 10 500\n'
        cmd = ('awk', '-v', 'count=2', script)
        result = run(*cmd, input=rows, check=True)
        self.assertEqual(result.stdout.splitlines(), [
            'scheduled_latency_average_ms=9.000', 'scheduled_latency_max_ms=10.000',
            'schedule_lag_average_ms=4.750', 'schedule_lag_max_ms=9.000',
            'transaction_average_ms=4.250', 'transaction_max_ms=7.500',
        ])
        for bad in ('', rows.splitlines()[0], rows + rows, rows.replace(' 9000', ''),
                    rows.replace('9000', '10001'), rows.replace('9000', 'bad'),
                    rows.replace('10000', 'skipped'), rows.replace('500\n', '-1\n')):
            with self.subTest(bad=bad):
                rejected = run(*cmd, input=bad)
                self.assertNotEqual(rejected.returncode, 0)
                self.assertEqual(rejected.stdout, '')

    def test_nfs41_mount_guard_requires_unique_effective_remote_locking_mount(self):
        function = self.verifier_script.split('# BEGIN NFSv4.1 mount contract\n', 1)[1]
        function = function.split('# END NFSv4.1 mount contract', 1)[0]
        command = function + '\nverify_nfs41_target "$1" "$2"'
        with tempfile.TemporaryDirectory(prefix='media-pg-mounts-') as directory:
            mounts = Path(directory) / 'mounts'
            valid = '10.1.0.2:/homelab /target nfs4 rw,vers=4.1,hard,local_lock=none 0 0\n'

            def check(contents):
                mounts.write_text(contents)
                return run('/bin/sh', '-c', command, 'mount-guard', '/target', str(mounts))

            self.assertEqual(check(valid).returncode, 0)
            rejected = (
                valid.replace('vers=4.1', 'vers=3'),
                valid.replace(',hard,', ',soft,'),
                valid.replace(',hard,', ',hard,softerr,'),
                valid.replace(',hard,', ',hard,softreval,'),
                valid.replace(',local_lock=none', ''),
                valid.replace('local_lock=none', 'local_lock=all'),
                valid.replace(',local_lock=none', ',local_lock=none,nolock'),
                valid.replace('rw,vers', 'ro,rw,vers'),
                valid.replace('rw,vers', 'ro,vers'),
                valid.replace('rw,vers', 'rw,rw,vers'),
                valid.replace('nfs4', 'ext4'),
                valid.replace('vers=4.1', 'vers=4.1,nfsvers=4.1'),
                valid + valid,
            )
            for contents in rejected:
                with self.subTest(mounts=contents):
                    result = check(contents)
                    self.assertNotEqual(result.returncode, 0)

    def test_writer_validation_accepts_existing_crash_recovery_state(self):
        with tempfile.TemporaryDirectory(prefix='media-pg-writer-valid-') as directory:
            root = Path(directory)
            volume = root / 'volume'
            shutil.copytree(self.source_data, volume / 'pgdata')
            mounts = root / 'mounts'
            mounts.write_text(
                f'{self.writer_source} {volume} '
                'nfs4 rw,vers=4.1,hard,local_lock=none 0 0\n'
            )
            script = self.writer_validation_script.replace('/var/lib/postgresql/data', str(volume))
            script = script.replace('/proc/mounts', str(mounts))
            actual = shutil.which('pg_controldata', path=self.environment['PATH'])
            shim_dir = root / 'bin'
            shim_dir.mkdir()
            shim = shim_dir / 'pg_controldata'
            shim.write_text(f'''#!/bin/sh
"{actual}" "$@" | sed 's/^Database cluster state:.*/Database cluster state: in production/'
''')
            shim.chmod(0o700)
            env = self.environment | {'PATH': f'{shim_dir}{os.pathsep}{self.environment["PATH"]}'}
            result = run('/bin/sh', '-c', script, env=env)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_writer_validation_rejects_bad_mount_data_and_restore_state(self):
        cases = (
            ('wrong-export', 'rw,vers=4.1,hard,local_lock=none', 'source'),
            ('base-export-only', 'rw,vers=4.1,hard,local_lock=none', 'base-source'),
            ('sibling-export-prefix', 'rw,vers=4.1,hard,local_lock=none', 'sibling-source'),
            ('malformed-claim-uid', 'rw,vers=4.1,hard,local_lock=none', 'malformed-uid'),
            ('same-length-wrong-prefix', 'rw,vers=4.1,hard,local_lock=none', 'wrong-prefix'),
            ('v3', 'rw,vers=3,hard,local_lock=none', None),
            ('soft', 'rw,vers=4.1,soft,local_lock=none', None),
            ('softerr', 'rw,vers=4.1,hard,softerr,local_lock=none', None),
            ('softreval', 'rw,vers=4.1,hard,softreval,local_lock=none', None),
            ('local-only-locks', 'rw,vers=4.1,hard,local_lock=all', None),
            ('missing-lock-contract', 'rw,vers=4.1,hard', None),
            ('duplicate-mode', 'rw,ro,vers=4.1,hard,local_lock=none', None),
            ('missing-data', 'rw,vers=4.1,hard,local_lock=none', 'missing'),
            ('wrong-version', 'rw,vers=4.1,hard,local_lock=none', 'version'),
            ('missing-control', 'rw,vers=4.1,hard,local_lock=none', 'control'),
            ('control-crc-warning', 'rw,vers=4.1,hard,local_lock=none', 'control-crc'),
            ('symlinked-pgdata', 'rw,vers=4.1,hard,local_lock=none', 'symlink'),
            ('symlink-in-datadir', 'rw,vers=4.1,hard,local_lock=none', 'nested-symlink'),
            ('symlinked-version', 'rw,vers=4.1,hard,local_lock=none', 'version-link'),
            ('restore-in-progress', 'rw,vers=4.1,hard,local_lock=none', 'restore'),
            ('partial-restore-directory', 'rw,vers=4.1,hard,local_lock=none', 'staging'),
        )
        for name, options, mutation in cases:
            with self.subTest(name=name), tempfile.TemporaryDirectory(prefix='media-pg-writer-invalid-') as directory:
                root = Path(directory)
                volume = root / 'volume'
                shutil.copytree(self.source_data, volume / 'pgdata')
                mounts = root / 'mounts'
                sources = {
                    'source': '10.1.0.3:/homelab/media-media-postgres-data-nfs41-pvc-01234567-abcd',
                    'base-source': '10.1.0.2:/homelab',
                    'sibling-source': '10.1.0.2:/homelab-other/media-media-postgres-data-nfs41-pvc-01234567-abcd',
                    'malformed-uid': '10.1.0.2:/homelab/media-media-postgres-data-nfs41-pvc-01234567-abcd',
                    'wrong-prefix': '10.1.0.2:/homelab/media-media-postgres-data-nfs41-pvc-01234567-abcd-4abc-8def-0123456789ax',
                }
                source = sources.get(
                    mutation, self.writer_source
                )
                mounts.write_text(f'{source} {volume} nfs4 {options} 0 0\n')
                if mutation == 'symlink':
                    shutil.rmtree(volume / 'pgdata')
                    (volume / 'pgdata').symlink_to(self.source_data, target_is_directory=True)
                elif mutation == 'restore':
                    (volume / '.logical-restore-in-progress').write_text('operation\n')
                elif mutation == 'missing':
                    shutil.rmtree(volume / 'pgdata')
                elif mutation == 'version':
                    (volume / 'pgdata/PG_VERSION').write_text('16\n')
                elif mutation == 'control':
                    (volume / 'pgdata/global/pg_control').unlink()
                elif mutation == 'control-crc':
                    control = volume / 'pgdata/global/pg_control'
                    contents = bytearray(control.read_bytes())
                    contents[16] ^= 0x40
                    control.write_bytes(contents)
                    result = run(
                        shutil.which('pg_controldata', path=self.environment['PATH']),
                        f'--pgdata={volume / "pgdata"}', env=self.environment,
                    )
                    self.assertEqual(result.returncode, 0)
                    self.assertIn('WARNING: Calculated CRC checksum does not match', result.stdout)
                elif mutation == 'nested-symlink':
                    (volume / 'pgdata/pg_tblspc/test-link').symlink_to(self.source_data, target_is_directory=True)
                elif mutation == 'version-link':
                    (volume / 'pgdata/PG_VERSION').unlink()
                    (volume / 'pgdata/PG_VERSION').symlink_to(self.source_data / 'PG_VERSION')
                elif mutation == 'staging':
                    (volume / 'pgdata.restoring-incomplete').mkdir()
                script = self.writer_validation_script.replace('/var/lib/postgresql/data', str(volume))
                script = script.replace('/proc/mounts', str(mounts))
                result = run('/bin/sh', '-c', script, env=self.environment)
                self.assertNotEqual(result.returncode, 0)

    def test_recovery_rejects_bad_writer_mount_before_creating_restore_journal(self):
        invalid = (
            f'{self.writer_source} {self.target} '
            'nfs4 rw,vers=4.1,soft,local_lock=none 0 0\n',
            f'{self.writer_source} {self.target} '
            'nfs4 rw,vers=4.1,hard 0 0\n',
            f'10.1.0.2:/homelab-other/media-media-postgres-data-nfs41-pvc-01234567-abcd {self.target} '
            'nfs4 rw,vers=4.1,hard,local_lock=none 0 0\n',
            f'{self.writer_source} {self.target} '
            'nfs4 rw,vers=4.1,hard,local_lock=none 0 0\n' * 2,
        )
        for record in invalid:
            with self.subTest(record=record):
                self.mounts.write_text(record)
                result = self.restore()
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse((self.target / '.logical-restore-in-progress').exists())
                self.assertFalse((self.target / f'pgdata.restoring-op-{OPERATION}').exists())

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
        self.mounts = self.root / 'mounts'
        for path in (self.work, self.target, self.backup, self.socket):
            path.mkdir(parents=True)
        self.mounts.write_text(
            f'{self.writer_source} {self.target} '
            'nfs4 rw,vers=4.1,hard,local_lock=none 0 0\n'
        )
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
            ('/target', self.target), ('/work', self.work), ('/proc/mounts', self.mounts),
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

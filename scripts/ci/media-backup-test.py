#!/usr/bin/env python3
"""Exercise failure handling at the Restic process boundary."""
import json
import importlib.util
import pathlib
import subprocess
import tempfile
import unittest
from unittest.mock import patch


ROOT = pathlib.Path(__file__).resolve().parents[2]
APP = ROOT / 'clusters/homelab/apps/media-backup'
SPEC = importlib.util.spec_from_file_location('backup_operator', ROOT / 'scripts/media-cloud-backup.py')
OPERATOR = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(OPERATOR)


class BackupTests(unittest.TestCase):
    def run_shell(self, code, replacements=None):
        source = (APP / 'backup.sh').read_text().rsplit('\nmain "$@"', 1)[0]
        for before, after in (replacements or {}).items():
            source = source.replace(before, after)
        # The image installs tools under /tools; the Nix test sandbox exposes
        # host fixtures through store paths instead of /usr/bin.
        script = 'test_path=$PATH\n' + source + '\nPATH=$test_path\n' + code
        return subprocess.run(['sh', '-c', script], text=True, capture_output=True)

    def test_only_missing_repository_can_initialize(self):
        for code in (1, 3, 11, 12, 130):
            result = self.run_shell(f'''
restic() {{
  if [ "$1" = init ]; then echo UNEXPECTED_INIT; exit 99; fi
  return {code}
}}
ensure_repository
''')
            self.assertEqual(result.returncode, code, result.stderr)
            self.assertNotIn('UNEXPECTED_INIT', result.stdout)

    def test_missing_repository_initializes_once_then_verifies(self):
        with tempfile.TemporaryDirectory() as directory:
            marker = pathlib.Path(directory) / 'initialized'
            result = self.run_shell(f'''
restic() {{
  if [ "$1" = init ]; then touch '{marker}'; echo initialized; return 0; fi
  [ -f '{marker}' ] || return 10
}}
ensure_repository
ensure_repository
''')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.count('initialized'), 1)

    def test_partial_backup_is_not_reported_as_success(self):
        result = self.run_shell('''
verify_source() { return 0; }
restic() { if [ "$1" = backup ]; then return 3; fi; }
run_backup
''')
        self.assertEqual(result.returncode, 3)
        self.assertNotIn('completed successfully', result.stdout)

    def test_missing_mount_prevents_repository_access(self):
        for operation in ('backup', 'probe'):
            result = self.run_shell('''
restic() { echo UNEXPECTED_REPOSITORY_ACCESS; exit 99; }
main ''' + operation + '\n')
            self.assertEqual(result.returncode, 1)
            self.assertNotIn('UNEXPECTED_REPOSITORY_ACCESS', result.stdout)

    def test_restore_mismatch_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            result = self.run_shell(
                'restic() { :; }\nverify_restore\n',
                {'/tmp/probe': directory + '/probe', '/tmp/restored': directory + '/restored'},
            )
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn('restore succeeded', result.stdout)

    def test_workload_mount_and_identity_boundaries(self):
        cron = json.loads(subprocess.check_output(['yq', '-o=json', '.', str(APP / 'backup-cronjob.yaml')], text=True))
        self.assertEqual(cron['spec']['concurrencyPolicy'], 'Forbid')
        pod = cron['spec']['jobTemplate']['spec']['template']['spec']
        self.assertFalse(pod['automountServiceAccountToken'])
        media = [v for v in pod['volumes'] if 'persistentVolumeClaim' in v]
        self.assertEqual({v['persistentVolumeClaim']['claimName'] for v in media}, {'media-movies', 'media-tv'})
        self.assertTrue(all(v['persistentVolumeClaim']['readOnly'] for v in media))
        mounts = pod['containers'][0]['volumeMounts']
        self.assertTrue(all(v['readOnly'] for v in mounts if v['name'] != 'tmp'))
        identity = next(v for v in mounts if v['name'] == 'identity')
        self.assertNotIn('subPath', identity, 'certificate rotation must propagate')
        self.assertNotIn('envFrom', pod['containers'][0])
        cert = json.loads(subprocess.check_output(['yq', 'ea', '-o=json', '[.]', str(APP / 'identity.yaml')], text=True))[1]
        self.assertEqual(cert['spec']['privateKey']['rotationPolicy'], 'Always')
        self.assertEqual(cert['spec']['duration'], '24h')

    def test_full_job_records_disruption_or_nonzero_exit_without_retries(self):
        cron = json.loads(subprocess.check_output(['yq', '-o=json', '.', str(APP / 'backup-cronjob.yaml')], text=True))
        spec = cron['spec']['jobTemplate']['spec']
        self.assertEqual(spec['backoffLimit'], 0)
        self.assertEqual(cron['spec']['failedJobsHistoryLimit'], 5)
        self.assertEqual(spec['template']['spec']['restartPolicy'], 'Never')
        self.assertEqual(spec['template']['spec']['tolerations'], [
            {'key': 'node.kubernetes.io/not-ready', 'operator': 'Exists',
             'effect': 'NoExecute', 'tolerationSeconds': 1800},
            {'key': 'node.kubernetes.io/unreachable', 'operator': 'Exists',
             'effect': 'NoExecute', 'tolerationSeconds': 1800},
        ])
        self.assertEqual(spec['podFailurePolicy']['rules'], [
            {'action': 'FailJob', 'onPodConditions': [{'type': 'DisruptionTarget', 'status': 'True'}]},
            {'action': 'FailJob', 'onExitCodes': {'operator': 'NotIn', 'values': [0]}},
        ])

    def test_operator_rejects_mutated_sources_and_command(self):
        cron = json.loads(subprocess.check_output(['yq', '-o=json', '.', str(APP / 'backup-cronjob.yaml')], text=True))
        job = OPERATOR.job_from_cronjob(cron, 'verify', '20261130000000')
        self.assertEqual(job['spec']['template']['spec']['containers'][0]['command'][-1], 'verify')
        self.assertFalse(any('persistentVolumeClaim' in v for v in job['spec']['template']['spec']['volumes']))
        pod = cron['spec']['jobTemplate']['spec']['template']['spec']
        claim = next(v['persistentVolumeClaim'] for v in pod['volumes'] if 'persistentVolumeClaim' in v)
        claim['readOnly'] = False
        with self.assertRaisesRegex(ValueError, 'read-only sources'):
            OPERATOR.job_from_cronjob(cron, 'backup', '20261130000000')
        claim['readOnly'] = True
        pod['containers'][0]['command'][-1] = 'prune'
        with self.assertRaisesRegex(ValueError, 'Unexpected backup command'):
            OPERATOR.job_from_cronjob(cron, 'backup', '20261130000000')

    def test_operator_rejects_stale_or_dirty_execution(self):
        head = 'a' * 40
        for answers in ([head, 'b' * 40], [head, head, ' M backup.sh']):
            with patch.object(OPERATOR, 'command', side_effect=answers):
                with self.assertRaises(ValueError):
                    OPERATOR.current_main(head)

    def test_manual_backup_requires_paused_schedule_and_tracks_only_full_backup_success(self):
        cron = json.loads(subprocess.check_output(['yq', '-o=json', '.', str(APP / 'backup-cronjob.yaml')], text=True))
        with self.assertRaisesRegex(ValueError, 'suspended CronJob'):
            OPERATOR.job_from_cronjob(cron, 'backup', '20261130000000')
        cron['spec']['suspend'] = True
        with self.assertRaisesRegex(ValueError, 'live CronJob UID'):
            OPERATOR.job_from_cronjob(cron, 'backup', '20261130000000')
        cron['metadata']['uid'] = 'ad193597-a530-4f58-a7ed-03cc0acb68d5'
        job = OPERATOR.job_from_cronjob(cron, 'backup', '20261130000000')
        owner = job['metadata']['ownerReferences'][0]
        self.assertEqual(owner['uid'], cron['metadata']['uid'])
        self.assertEqual(owner['name'], cron['metadata']['name'])
        self.assertEqual(owner['kind'], 'CronJob')
        self.assertTrue(owner['controller'])
        verification = OPERATOR.job_from_cronjob(cron, 'verify', '20261130000000')
        self.assertNotIn('ownerReferences', verification['metadata'])

    def test_source_probe_retains_read_only_media_and_never_advances_backup_freshness(self):
        cron = json.loads(subprocess.check_output(['yq', '-o=json', '.', str(APP / 'backup-cronjob.yaml')], text=True))
        probe = OPERATOR.job_from_cronjob(cron, 'probe', '20261130000000')
        self.assertNotIn('ownerReferences', probe['metadata'])
        self.assertEqual(probe['spec']['activeDeadlineSeconds'], 900)
        pod = probe['spec']['template']['spec']
        self.assertEqual(pod['containers'][0]['command'][-1], 'probe')
        claims = [v['persistentVolumeClaim'] for v in pod['volumes'] if 'persistentVolumeClaim' in v]
        self.assertEqual({c['claimName'] for c in claims}, {'media-movies', 'media-tv'})
        self.assertTrue(all(c['readOnly'] for c in claims))


if __name__ == '__main__':
    unittest.main()

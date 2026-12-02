#!/usr/bin/env python3
"""Exercise failure handling at the Restic process boundary."""
import json
import pathlib
import subprocess
import tempfile
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[2]
APP = ROOT / 'clusters/homelab/apps/media-backup'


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
        self.assertTrue(cron['spec']['suspend'])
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

if __name__ == '__main__':
    unittest.main()

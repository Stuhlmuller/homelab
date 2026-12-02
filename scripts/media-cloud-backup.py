#!/usr/bin/env python3
"""Start a reviewed backup/verification Job; preview is read-only by default."""
import sys

if __name__ == '__main__' and not sys.flags.isolated:
    raise SystemExit('Run this operator command with python3 -I')

import argparse
import copy
import datetime
import json
import re
import subprocess


def command(args, payload=None):
    return subprocess.check_output(args, input=payload, text=True)


def current_main(expected):
    if not re.fullmatch(r'[0-9a-f]{40}', expected or ''):
        raise ValueError('Execution requires an exact reviewed main SHA')
    head = command(['git', 'rev-parse', 'HEAD']).strip()
    remote = command(['git', 'ls-remote', '--exit-code', 'https://github.com/Stuhlmuller/homelab.git', 'refs/heads/main']).split()[0]
    if head != expected or remote != expected:
        raise ValueError('Checkout and current main must match the expected SHA')
    if command(['git', 'status', '--porcelain', '--untracked-files=all']).strip():
        raise ValueError('Execution requires a clean reviewed checkout')


def job_from_cronjob(cron, mode, stamp):
    if cron['metadata']['name'] != 'media-cloud-backup' or cron['metadata']['namespace'] != 'media':
        raise ValueError('Unexpected backup CronJob')
    spec = copy.deepcopy(cron['spec']['jobTemplate']['spec'])
    pod = spec['template']['spec']
    app = pod['containers'][0]
    if len(pod['containers']) != 1 or app['command'] != ['/tools/busybox', 'sh', '/script/backup.sh', 'backup']:
        raise ValueError('Unexpected backup command')
    media = [v['persistentVolumeClaim'] for v in pod['volumes'] if 'persistentVolumeClaim' in v]
    if {v['claimName'] for v in media} != {'media-movies', 'media-tv'} or not all(v.get('readOnly') for v in media):
        raise ValueError('Media claims must be the reviewed read-only sources')
    if any(not v.get('readOnly') for v in app['volumeMounts'] if v['name'] != 'tmp'):
        raise ValueError('Unexpected writable source or credential mount')
    if mode not in {'backup', 'verify', 'probe'}:
        raise ValueError('Unsupported operation')
    if mode == 'backup' and cron['spec'].get('suspend') is not True:
        raise ValueError('Manual full backups require a suspended CronJob; use the daily schedule')
    app['command'][-1] = mode
    if mode == 'probe':
        spec['activeDeadlineSeconds'] = 900
    if mode == 'verify':
        spec['activeDeadlineSeconds'] = 14400
        # Cloud restore verification must also work while the NAS is offline.
        media_names = {v['name'] for v in pod['volumes'] if 'persistentVolumeClaim' in v}
        pod['volumes'] = [v for v in pod['volumes'] if v['name'] not in media_names]
        app['volumeMounts'] = [v for v in app['volumeMounts'] if v['name'] not in media_names]
    metadata = {
        'name': f'media-{mode}-{stamp}', 'namespace': 'media',
        'labels': {'app.kubernetes.io/name': 'media-backup', 'app.kubernetes.io/part-of': 'homelab-media'},
    }
    if mode == 'backup':
        if not cron['metadata'].get('uid'):
            raise ValueError('Backup requires the live CronJob UID')
        # The controller records successful owned Jobs in lastSuccessfulTime,
        # but does not add manual Jobs to status.active for Forbid. Therefore
        # manual full uploads require a suspended schedule. Probe/verification
        # must never advance the full-library backup freshness signal.
        metadata['annotations'] = {'cronjob.kubernetes.io/instantiate': 'manual'}
        metadata['ownerReferences'] = [{
            'apiVersion': 'batch/v1', 'kind': 'CronJob',
            'name': cron['metadata']['name'], 'uid': cron['metadata']['uid'],
            'controller': True,
        }]
    return {
        'apiVersion': 'batch/v1', 'kind': 'Job',
        'metadata': metadata,
        'spec': spec,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('backup', 'verify', 'probe'))
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--expected-sha')
    parser.add_argument('--kubeconfig')
    args = parser.parse_args()
    kubectl = ['kubectl'] + (['--kubeconfig', args.kubeconfig] if args.kubeconfig else [])
    cron = json.loads(command(kubectl + ['-n', 'media', 'get', 'cronjob', 'media-cloud-backup', '-o', 'json']))
    jobs = json.loads(command(kubectl + ['-n', 'media', 'get', 'jobs', '-l', 'app.kubernetes.io/name=media-backup', '-o', 'json']))
    for job in jobs['items']:
        terminal = any(c['type'] in {'Complete', 'Failed'} and c['status'] == 'True'
                       for c in job.get('status', {}).get('conditions', []))
        if not terminal:
            raise ValueError('A media backup/initialization/verification Job is already running')
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d%H%M%S')
    job = job_from_cronjob(cron, args.operation, stamp)
    if not args.execute:
        print(json.dumps(job, indent=2))
        return
    current_main(args.expected_sha)
    result = command(kubectl + ['create', '-f', '-'], json.dumps(job))
    print(result.strip())


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, subprocess.CalledProcessError) as error:
        raise SystemExit(f'Media backup operator stopped: {error}') from error

#!/usr/bin/env python3
"""Prove the current writer is stopped before using the immutable legacy archive."""

import argparse
import importlib.util
from pathlib import Path
import re
import subprocess
import sys


spec = importlib.util.spec_from_file_location(
    'openclaw_retirement_status', Path(__file__).with_name('openclaw-retirement-status.py'))
legacy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(legacy)

MIRROR = 'harbor.stinkyboi.com/mirror/'
ASSISTANT_HASH = 'homelab.rst.io/openclaw-assistant-sha256'
REPLICA_FIELDS = ('replicas', 'readyReplicas', 'availableReplicas', 'updatedReplicas')


def stopped_generation(deployment):
    metadata, desired, observed = deployment['metadata'], deployment['spec'], deployment['status']
    generation = metadata['generation']
    if (desired.get('replicas') != 0 or observed.get('observedGeneration') != generation
            or any(observed.get(field, 0) != 0 for field in REPLICA_FIELDS)
            or metadata.get('deletionTimestamp')):
        raise ValueError('legacy Deployment has not observed the stopped generation')
    return metadata['uid'], generation


def stopped_archive_status(archive, query=legacy.kubectl):
    ns = archive['namespace']
    args = ('-n', ns, 'get', 'deployment', archive['deployment'], '-o', 'json')
    deployment = query(*args)
    uid, generation = stopped_generation(deployment)
    template = deployment['spec']['template']
    app = next(container for container in template['spec']['containers'] if container['name'] == 'app')
    assistant = template['metadata']['annotations'][ASSISTANT_HASH]
    if app['image'] not in (archive['image'], MIRROR + archive['image']) or not re.fullmatch(r'[0-9a-f]{64}', assistant):
        raise ValueError('legacy Deployment image or current template identity is unexpected')

    live_contract = {**archive, 'image': app['image'], 'assistantSha256': assistant}
    status = legacy.resources(live_contract, query)
    if (status['replicas'] != 0 or status['readyReplicas'] != 0 or status['pods'] != 0
            or status['activeJobs'] != 0 or not (status['cronJobSuspended'] or status['cronJobAbsent'])):
        raise ValueError('legacy gateway or backup writer is active')
    replica_sets = query('-n', ns, 'get', 'replicasets', '-o', 'json')['items']
    legacy_owners = {uid}
    for replica_set in replica_sets:
        owners = replica_set['metadata'].get('ownerReferences', [])
        if any(owner.get('kind') == 'Deployment' and owner.get('uid') == uid for owner in owners):
            legacy_owners.add(replica_set['metadata']['uid'])
            if (replica_set['spec'].get('replicas') != 0
                    or any(replica_set['status'].get(field, 0) != 0 for field in REPLICA_FIELDS)):
                raise ValueError('a legacy ReplicaSet still has replicas')
    pods = query('-n', ns, 'get', 'pods', '-o', 'json')['items']
    if any(owner.get('uid') in legacy_owners
           for pod in pods for owner in pod['metadata'].get('ownerReferences', [])):
        raise ValueError('a legacy writer Pod is still present')
    if stopped_generation(query(*args)) != (uid, generation):
        raise ValueError('stopped legacy Deployment changed during inspection')
    return {**status, 'deploymentUid': uid, 'deploymentGeneration': generation}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    try:
        status = stopped_archive_status(legacy.retirement.config_at(args.config))
        legacy.retirement.write_private(args.output, status)
        print('Private stopped legacy writer status captured')
        return 0
    except (OSError, ValueError, KeyError, StopIteration, TypeError, subprocess.TimeoutExpired):
        print('Stopped legacy archive status refused; inspect private diagnostics', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())

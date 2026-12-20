#!/usr/bin/env python3
"""Render a bounded Kubernetes rehearsal for an exact AdGuard Harbor image."""

import argparse
import importlib.util
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location('adguard_recovery', ROOT / 'adguard-recovery.py')
RECOVERY = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RECOVERY)
CHECK = RECOVERY.CHECK
SPEC = importlib.util.spec_from_file_location('adguard_fixture', ROOT / 'adguard-rehearsal-fixture.py')
FIXTURE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(FIXTURE)
NAME = 'adguard-rehearsal'
PULL_READER_NAME = 'harbor-proxy-dockerhub-pull'
LABELS = {'app.kubernetes.io/name': NAME}
RUN = r"""
umask 077
pid=
trap 'if [ -n "$pid" ]; then kill -TERM "$pid" 2>/dev/null || true; wait "$pid" || true; fi' EXIT
trap 'exit 1' HUP INT TERM
mkdir /state/config /state/work /state/fresh
cp /fixture/config.json /state/config.backup
# Write the exact image binary without its privileged-port file capability.
cat /opt/adguardhome/AdGuardHome > /state/AdGuardHome
chmod 500 /state/AdGuardHome
cmp /opt/adguardhome/AdGuardHome /state/AdGuardHome

for entry in initial:work replacement:work fresh:fresh; do
    phase=${entry%:*}
    work=${entry#*:}
    cp /state/config.backup /state/config/AdGuardHome.yaml
    cmp /state/config.backup /state/config/AdGuardHome.yaml
    printf '%s\n' "$phase" > /state/next
    mv /state/next /state/phase
    /state/AdGuardHome --no-check-update -c /state/config/AdGuardHome.yaml -w "/state/$work" &
    pid=$!
    for _ in $(seq 1 60); do
        test ! -e /observations/failed
        kill -0 "$pid"
        test ! -f "/observations/$phase.verified" || break
        sleep 1
    done
    test -f "/observations/$phase.verified"
    kill -TERM "$pid"
    wait "$pid"
    pid=
    printf '%s: graceful shutdown verified\n' "$phase"
done
"""


def object_for(api, kind, name, namespace, **fields):
    metadata = {'name': name}
    if namespace is not None:
        metadata['namespace'] = namespace
    return {'apiVersion': api, 'kind': kind, 'metadata': metadata, **fields}


def boundary(namespace):
    # Existing pull credentials stay with the kubelet. Restrict only this fixture.
    selector = {'matchLabels': LABELS}
    return [
        object_for('v1', 'ServiceAccount', NAME, namespace, automountServiceAccountToken=False),
        object_for('networking.k8s.io/v1', 'NetworkPolicy', NAME, namespace,
                   spec={'podSelector': selector, 'policyTypes': ['Ingress', 'Egress']}),
        object_for('cilium.io/v2', 'CiliumNetworkPolicy', NAME, namespace, spec={
            'endpointSelector': {'matchLabels': {'io.cilium.k8s.policy.serviceaccount': NAME}},
            'ingressDeny': [{'fromEntities': ['all']}],
            'egressDeny': [{'toEntities': ['all']}],
        }),
    ]


def fixture_inputs():
    docs = CHECK.source_documents()
    template = docs[('ExternalSecret', 'adguard-config')]['spec']['target']['template']['data']['config.json']
    config = RECOVERY.render_config(template, FIXTURE.PASSWORD)
    config['http']['address'] = f'{FIXTURE.LOOPBACK}:3000'
    config['dns'].update(bind_hosts=[FIXTURE.LOOPBACK], port=FIXTURE.DNS_PORT,
                         upstream_dns=[f'{FIXTURE.LOOPBACK}:1053'],
                         bootstrap_dns=[f'{FIXTURE.LOOPBACK}:1053'], local_ptr_upstreams=[], fallback_dns=[])
    config['filters'][0]['url'] = FIXTURE.FILTER_URL
    init, = docs[('Deployment', 'adguard')]['spec']['template']['spec']['initContainers']
    if not re.fullmatch(r'harbor[.]stinkyboi[.]com/proxy-dockerhub/library/python:[^@]+@sha256:[0-9a-f]{64}',
                        init['image']):
        raise ValueError('Require the reviewed immutable Python image from the AdGuard initializer')
    return config, init['image']


def job(namespace, image, version, config, fixture_image):
    fixture_config = object_for('v1', 'ConfigMap', NAME, namespace, data={
        'config.json': json.dumps(config),
        'fixture.py': (ROOT / 'adguard-rehearsal-fixture.py').read_text(),
    })
    fixture_mount = {'name': 'fixture', 'mountPath': '/fixture', 'readOnly': True}
    state_mount = {'name': 'state', 'mountPath': '/state'}
    observations_mount = {'name': 'observations', 'mountPath': '/observations'}
    runtime = {
        'allowPrivilegeEscalation': False, 'readOnlyRootFilesystem': True,
        'capabilities': {'drop': ['ALL']},
    }
    sidecar = {
        'name': 'fixture', 'image': fixture_image, 'imagePullPolicy': 'Always', 'restartPolicy': 'Always',
        'command': ['python3', '-I', '-B', '/fixture/fixture.py', version],
        'securityContext': runtime,
        'volumeMounts': [fixture_mount, {**state_mount, 'readOnly': True}, observations_mount],
        'resources': {'requests': {'cpu': '25m', 'memory': '32Mi'}, 'limits': {'cpu': '200m', 'memory': '96Mi'}},
        'startupProbe': {
            'exec': {'command': ['python3', '-I', '-c', 'import socket; socket.create_connection(("127.0.0.1", 8000), 1).close()']},
            'periodSeconds': 5, 'timeoutSeconds': 4, 'failureThreshold': 10,
        },
    }
    candidate = {
        'name': 'adguard', 'image': image, 'imagePullPolicy': 'Always', 'workingDir': '/state',
        'command': ['/bin/sh', '-ec', RUN],
        'securityContext': runtime,
        'volumeMounts': [fixture_mount, state_mount, {**observations_mount, 'readOnly': True}],
        'resources': {'requests': {'cpu': '100m', 'memory': '512Mi'}, 'limits': {'cpu': '500m', 'memory': '1Gi'}},
    }
    spec = {
        'serviceAccountName': NAME, 'automountServiceAccountToken': False,
        'imagePullSecrets': [{'name': PULL_READER_NAME}],
        'restartPolicy': 'Never', 'dnsPolicy': 'None', 'dnsConfig': {'nameservers': [FIXTURE.LOOPBACK]},
        'securityContext': {'runAsNonRoot': True, 'runAsUser': 65534, 'runAsGroup': 65534,
                            'fsGroup': 65534, 'seccompProfile': {'type': 'RuntimeDefault'}},
        'initContainers': [sidecar], 'containers': [candidate],
        'volumes': [{'name': 'fixture', 'configMap': {'name': NAME, 'defaultMode': 0o444}},
                    {'name': 'state', 'emptyDir': {'medium': 'Memory', 'sizeLimit': '128Mi'}},
                    {'name': 'observations', 'emptyDir': {'medium': 'Memory', 'sizeLimit': '1Mi'}}],
        'terminationGracePeriodSeconds': 20, 'enableServiceLinks': False,
    }
    rehearsal = object_for('batch/v1', 'Job', NAME, namespace, spec={
        'activeDeadlineSeconds': 360, 'backoffLimit': 0, 'ttlSecondsAfterFinished': 3600,
        'template': {'metadata': {'labels': {**LABELS, 'istio.io/dataplane-mode': 'none'}}, 'spec': spec},
    })
    return [fixture_config, rehearsal]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--namespace', required=True, choices=('automation',))
    parser.add_argument('--stage', required=True, choices=('boundary', 'job'))
    parser.add_argument('--image', help='Verified immutable AdGuard Harbor candidate')
    parser.add_argument('--version', help='Expected stable release version')
    args = parser.parse_args(argv)
    if args.stage == 'boundary':
        if args.image or args.version:
            parser.error('The boundary stage accepts only a namespace')
        items = boundary(args.namespace)
    else:
        if not args.image or not re.fullmatch(r'v?[0-9]+[.][0-9]+[.][0-9]+', args.version or ''):
            parser.error('Supply an immutable Harbor image and its expected stable release version')
        try:
            digest = CHECK.image_digest(args.image)
            config, fixture_image = fixture_inputs()
        except (CHECK.Failure, ValueError) as error:
            parser.error(str(error))
        items = job(args.namespace, f'{CHECK.IMAGE_REPOSITORY}@{digest}', args.version.removeprefix('v'),
                    config, fixture_image)
    print(json.dumps({'apiVersion': 'v1', 'kind': 'List', 'items': items}, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

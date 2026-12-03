#!/usr/bin/env python3
"""Reconcile a reviewed Cloudflare Tunnel DNS record from CI."""
import importlib.util
import json
import os
from pathlib import Path
import re
import sys
import urllib.parse
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[1]
ZONE = 'stinkyboi.com'
TOKEN_PARAMETER = '/homelab/cert-manager/cloudflare-api-token'
TUNNEL_PARAMETER = '/homelab/octelium/cloudflare-tunnel-id'
RETIRED_SITES = {'bazel-cache'}
spec = importlib.util.spec_from_file_location('credential', ROOT / 'scripts/mastodon-smtp-credential.py')
credential = importlib.util.module_from_spec(spec)
spec.loader.exec_module(credential)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise RuntimeError('Redirect rejected')


def api(token, method, path, payload=None):
    body = None if payload is None else json.dumps(payload).encode()
    request = urllib.request.Request('https://api.cloudflare.com/client/v4' + path,
                                    data=body, method=method,
                                    headers={'Authorization': 'Bearer ' + token,
                                             'Content-Type': 'application/json'})
    with urllib.request.build_opener(NoRedirect()).open(request, timeout=30) as response:
        data = json.loads(response.read(1048576))
    if data.get('success') is not True:
        raise RuntimeError('Cloudflare request failed')
    return data


def parameter(name):
    data = json.loads(credential.command(['aws', 'ssm', 'get-parameter', '--region', 'us-west-2',
                                         '--name', name, '--with-decryption', '--output', 'json']))['Parameter']
    if data.get('Name') != name or data.get('Type') != 'SecureString':
        raise RuntimeError('Unexpected parameter')
    value = data['Value']
    if not value or value == 'REPLACE_ME':
        raise RuntimeError('Missing credential')
    return value


def ready(site, sha):
    apps = ['octelium-public'] if site in RETIRED_SITES else [site, 'octelium-public']
    data = json.loads(credential.command(['kubectl', '-n', 'argocd', 'get', 'applications',
                                         *apps, '-o', 'json']))
    items = [data] if data.get('kind') == 'Application' else data.get('items', [])
    if len(items) != len(apps) or {item['metadata']['name'] for item in items} != set(apps):
        raise RuntimeError('Applications missing')
    for item in items:
        status = item.get('status', {})
        sync = status.get('sync', {})
        revisions = sync.get('revisions', [sync.get('revision')])
        if (sync.get('status') != 'Synced' or status.get('health', {}).get('status') != 'Healthy'
                or revisions != [sha]):
            raise RuntimeError('Reviewed rollout not ready')


def reconcile(token, tunnel, site, sha):
    host = f'{site}.{ZONE}'
    owner = f'homelab-{site}-public'
    tunnel = str(uuid.UUID(tunnel))
    zones = api(token, 'GET', '/zones?name=' + ZONE)['result']
    if len(zones) != 1 or zones[0].get('name') != ZONE or zones[0].get('status') != 'active':
        raise RuntimeError('Expected active zone')
    zone = zones[0]['id']
    if not re.fullmatch('[a-f0-9]{32}', zone):
        raise RuntimeError('Invalid zone identity')
    path = '/zones/' + zone + '/dns_records'
    data = api(token, 'GET', path + '?name=' + urllib.parse.quote(host) + '&per_page=100')
    records = data['result']
    count = data.get('result_info', {}).get('total_count')
    if not isinstance(records, list) or type(count) is not int or count != len(records) or len(records) > 1:
        raise RuntimeError('Incomplete or conflicting DNS records')
    desired = {'type': 'CNAME', 'name': host, 'content': tunnel + '.cfargotunnel.com',
               'proxied': True, 'ttl': 1, 'comment': owner}
    if records:
        record = records[0]
        if record.get('name') != host or record.get('type') != 'CNAME':
            raise RuntimeError('Conflicting record type')
        retired = site in RETIRED_SITES
        if not retired and all(record.get(key) == value for key, value in desired.items()):
            return
        if record.get('comment') != owner or not re.fullmatch('[a-f0-9]{32}', record.get('id', '')):
            raise RuntimeError('Refusing foreign record replacement')
        path += '/' + record['id']
        if retired:
            credential.validate_context(sha)
            if api(token, 'DELETE', path)['result'].get('id') != record['id']:
                raise RuntimeError('Uncertain DNS deletion')
            return
        method = 'PUT'
    else:
        if site in RETIRED_SITES:
            return
        method = 'POST'
    credential.validate_context(sha)
    record = api(token, method, path, desired)['result']
    if not all(record.get(key) == value for key, value in desired.items()):
        raise RuntimeError('Uncertain DNS write')


def main(args):
    try:
        if len(args) > 1 or (args and args[0] not in {'mastodon', 'openwiki'} | RETIRED_SITES):
            raise RuntimeError('Unsupported DNS site')
        site = args[0] if args else 'mastodon'
        sha = os.environ.get('VALIDATED_SHA', os.environ.get('GITHUB_SHA', ''))
        credential.validate_context(sha)
        ready(site, sha)
        reconcile(parameter(TOKEN_PARAMETER), parameter(TUNNEL_PARAMETER), site, sha)
        print(f'{site}.{ZONE} DNS reconciled. Verify the public endpoint before acceptance.')
        return 0
    except Exception:
        print('Tunnel DNS publication failed; private details withheld.', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))

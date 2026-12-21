#!/usr/bin/env python3
"""Reconcile Cleanuparr 2.11.3 through its API; never enable real deletion."""
import argparse
from contextlib import closing, contextmanager
import hashlib
import json
import os
from pathlib import Path
import secrets
import shlex
import shutil
import sqlite3
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

CONFIG = Path('/config')
ARR = Path('/arr')
CREDENTIALS = Path('/credentials')
BASE = 'http://cleanuparr.media.svc.cluster.local:11011'
SERVARR_APPS = (('sonarr', 4, 8989), ('radarr', 6, 7878))


def private_write(path, text, mode=0o600):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w') as stream:
        os.fchmod(stream.fileno(), mode)
        stream.write(text)


def xml_value(config, name):
    values = config.findall(name)
    if len(values) != 1 or not values[0].text:
        raise RuntimeError('Required Arr configuration field missing or ambiguous: ' + name)
    return values[0].text


def prepare_credentials(arr=ARR, destination=CREDENTIALS):
    """Read the active QNAP files before handing only needed credentials to each container."""
    configs = {app: ET.parse(arr / app / 'config.xml').getroot() for app, _, _ in SERVARR_APPS}
    api_keys = {app: xml_value(config, 'ApiKey') for app, config in configs.items()}
    values = [xml_value(configs['sonarr'], key) for key in
              ('PostgresHost', 'PostgresPort', 'PostgresMainDb', 'PostgresUser', 'PostgresPassword')]
    if any('\n' in v or '\r' in v for v in values):
        raise RuntimeError('Invalid PostgreSQL connection field')
    escaped = [v.replace('\\', '\\\\').replace(':', '\\:') for v in values]
    private_write(destination / 'pgpass', ':'.join(escaped) + '\n')
    # Quoted identifiers match Sonarr's PostgreSQL schema. A duplicate configuration
    # yields no password and fails closed in reconcile instead of choosing a client.
    query = '''SELECT min("Settings"::jsonb->>'password') FROM "DownloadClients" WHERE "Implementation" = 'Deluge' AND "Enable" = true HAVING count(*) = 1;'''
    args = ['psql', '-X', '-v', 'ON_ERROR_STOP=1', '-h', values[0], '-p', values[1],
            '-d', values[2], '-U', values[3], '-At', '-c', query]
    script = ('#!/bin/sh\nset -eu\numask 077\nexport PGPASSFILE=' + shlex.quote(str(destination / 'pgpass')) +
              '\nexport PGOPTIONS=' + shlex.quote('-c default_transaction_read_only=on -c statement_timeout=15000') +
              '\n' + shlex.join(args) + ' > ' + shlex.quote(str(destination / 'deluge-password')) + '\n')
    private_write(destination / 'query.sh', script)
    # The two init containers run as UID 65534. Only the derived results need
    # to be readable by the reconciler through their common GID 1000.
    for app, api_key in api_keys.items():
        private_write(destination / f'{app}-api-key', api_key, mode=0o640)
    private_write(destination / 'deluge-password', '', mode=0o640)


class Api:
    def __init__(self, base=BASE):
        self.base = base.rstrip('/')
        self.token = None
        # Internal Kubernetes services must not traverse inherited external proxies.
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def call(self, method, path, data=None):
        headers = {'Content-Type': 'application/json'}
        if self.token:
            headers['Authorization'] = 'Bearer ' + self.token
        request = urllib.request.Request(self.base + path,
            data=None if data is None else json.dumps(data).encode(), headers=headers, method=method)
        try:
            with self.opener.open(request, timeout=30) as response:
                body = response.read()
                return json.loads(body) if body else None
        except urllib.error.HTTPError as error:
            # Response bodies can contain credentials or signed tokens.
            raise RuntimeError(f'Cleanuparr API {method} {path}: HTTP {error.code}') from None
        except urllib.error.URLError:
            raise RuntimeError('Cleanuparr API connection failed') from None


def authenticate(api, config):
    path = config / 'bootstrap-admin.json'
    created_credentials = not path.exists()
    if created_credentials:
        if api.call('GET', '/api/auth/status')['setupCompleted']:
            raise RuntimeError('Existing account has no bootstrap credentials; refusing takeover')
        private_write(path, json.dumps({'username': 'homelab-admin', 'password': secrets.token_urlsafe(36)}))
    credentials = json.loads(path.read_text())
    status = api.call('GET', '/api/auth/status')
    if not status['setupCompleted']:
        try:
            api.call('POST', '/api/auth/setup/account', credentials)
        except RuntimeError as error:
            if not str(error).endswith('HTTP 409'):
                raise
            if created_credentials:
                path.unlink()
                raise RuntimeError('An existing incomplete account prevents bootstrap; refusing takeover') from None
        api.call('POST', '/api/auth/setup/complete', {})
    login = api.call('POST', '/api/auth/login', credentials)
    if login.get('requiresTwoFactor'):
        raise RuntimeError('Bootstrap account requires interactive two-factor authentication')
    api.token = login['tokens']['accessToken']


def update_config(api, name, **changes):
    path = '/api/configuration/' + name
    settings = api.call('GET', path)
    settings.update(changes)
    api.call('PUT', path, settings)


def upsert(api, path, existing, desired):
    matches = [item for item in existing if item['name'] == desired['name']]
    if len(matches) > 1:
        raise RuntimeError('Duplicate managed Cleanuparr configuration')
    if matches:
        api.call('PUT', path + '/' + matches[0]['id'], desired)
    else:
        api.call('POST', path, desired)


def reconcile(api=None, config=CONFIG, credentials=CREDENTIALS):
    api = api or Api()
    authenticate(api, config)
    # This is the first configuration mutation, including on repeated reconciliation.
    update_config(api, 'general', dryRun=True)
    if api.call('GET', '/api/configuration/general')['dryRun'] is not True:
        raise RuntimeError('Dry-run verification failed; refusing to enable jobs')
    for name in ('queue_cleaner', 'download_cleaner', 'malware_blocker', 'blacklist_sync'):
        update_config(api, name, enabled=False)
    update_config(api, 'seeker', searchEnabled=False, proactiveSearchEnabled=False)
    password = (credentials / 'deluge-password').read_text().rstrip('\n')
    if not password or password == '********' or '\n' in password:
        raise RuntimeError('Deluge password missing, ambiguous, or masked')
    for app, version, port in SERVARR_APPS:
        desired = {'name': 'homelab-' + app, 'enabled': True,
                   'url': f'http://{app}.media.svc.cluster.local:{port}', 'version': version,
                   'apiKey': (credentials / f'{app}-api-key').read_text()}
        path = '/api/configuration/' + app
        api.call('POST', path + '/instances/test', desired)
        upsert(api, path + '/instances', api.call('GET', path)['instances'], desired)
    desired = {'name': 'homelab-deluge', 'enabled': True, 'typeName': 'Deluge',
               'host': 'http://deluge.media.svc.cluster.local:8112', 'password': password}
    api.call('POST', '/api/configuration/download_client/test', desired)
    upsert(api, '/api/configuration/download_client',
           api.call('GET', '/api/configuration/download_client')['clients'], desired)
    rule = {'name': 'homelab-public-stalled-observe', 'enabled': True, 'maxStrikes': 168,
            'privacyType': 'Public', 'contentType': 'All', 'minCompletionPercentage': 0,
            'maxCompletionPercentage': 100, 'resetStrikesOnProgress': True,
            'deletePrivateTorrentsFromClient': False, 'changeCategory': False}
    upsert(api, '/api/queue-rules/stall', api.call('GET', '/api/queue-rules/stall'), rule)
    update_config(api, 'queue_cleaner', enabled=True, cronExpression='0 0 * * * ?',
                  useAdvancedScheduling=True, downloadingMetadataMaxStrikes=0,
                  failedImport={'maxStrikes': 0, 'ignorePrivate': True, 'deletePrivate': False,
                                'skipIfNotFoundInClient': True, 'forceImport': False},
                  errored={'maxStrikes': 0, 'ignorePrivate': True, 'deletePrivate': False},
                  processNoContentId=False)
    verify(api)
    print('Cleanuparr integrations verified; hourly public stalled-download observation enabled in dry-run mode.')


def verify(api):
    if api.call('GET', '/api/configuration/general')['dryRun'] is not True:
        raise RuntimeError('Dry-run is not enabled')
    for name in ('download_cleaner', 'malware_blocker', 'blacklist_sync'):
        if api.call('GET', '/api/configuration/' + name)['enabled']:
            raise RuntimeError('Unexpected enabled cleaner: ' + name)
    seeker = api.call('GET', '/api/configuration/seeker')
    if seeker['searchEnabled'] or seeker['proactiveSearchEnabled']:
        raise RuntimeError('Unexpected enabled search automation')


def sidecar_present(path):
    for suffix in ('-wal', '-shm', '-journal'):
        try:
            path.with_name(path.name + suffix).lstat()
        except FileNotFoundError:
            continue
        return True
    return False


def file_version(path):
    info = path.stat()
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def checksum(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.digest()


@contextmanager
def backup_source(path):
    # A clean WAL shutdown removes the sidecars. SQLite then needs a writable
    # directory just to open the DB. Only a private copy may create them.
    version = file_version(path)
    with path.open('rb') as stream:
        wal_format = stream.read(20)[18:] == bytes((2, 2))
    if not wal_format or sidecar_present(path):
        with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True, timeout=30)) as db:
            yield db
        return
    with tempfile.TemporaryDirectory(prefix='cleanuparr-source-') as temporary:
        copy = Path(temporary) / path.name
        shutil.copyfile(path, copy)
        if checksum(path) != checksum(copy) or file_version(path) != version or sidecar_present(path):
            raise RuntimeError('Database changed during the closed WAL copy')
        with closing(sqlite3.connect(copy.as_uri() + '?mode=rw', uri=True, timeout=30)) as db:
            yield db
        if file_version(path) != version or sidecar_present(path):
            raise RuntimeError('Database changed during the closed WAL backup')


def backup(config=CONFIG, destination=Path('/backup'), *, prune=True):
    destination.mkdir(parents=True, exist_ok=True)
    os.umask(0o077)
    stamp = time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())
    final = destination / (stamp + '.tar.gz')
    with tempfile.TemporaryDirectory(prefix='.cleanuparr-', dir=destination) as temporary:
        snapshots = Path(temporary)
        partial = snapshots / 'archive.partial'
        for name in ('cleanuparr.db', 'events.db', 'users.db'):
            with backup_source(config / name) as source:
                with closing(sqlite3.connect(snapshots / name)) as target:
                    source.backup(target, pages=256, sleep=0.1)
                    if target.execute('PRAGMA integrity_check').fetchone() != ('ok',):
                        raise RuntimeError('Database backup integrity check failed')
        with tarfile.open(partial, 'w:gz') as archive:
            for name in ('cleanuparr.db', 'events.db', 'users.db'):
                archive.add(snapshots / name, arcname=name)
            archive.add(config / 'bootstrap-admin.json', arcname='bootstrap-admin.json')
            for name in ('DataProtection-Keys', 'cleanuparr.json'):
                if (config / name).exists():
                    archive.add(config / name, arcname=name)
        with tarfile.open(partial) as archive:
            if not {'cleanuparr.db', 'events.db', 'users.db', 'bootstrap-admin.json'} <= set(archive.getnames()):
                raise RuntimeError('Backup archive incomplete')
        if not prune and os.path.lexists(final):
            raise RuntimeError('Initial backup archive already exists: ' + final.name)
        partial.replace(final)
    if prune:
        cutoff = time.time() - 14 * 86400
        for path in destination.glob('20??????T??????Z.tar.gz'):
            if path.stat().st_mtime < cutoff:
                path.unlink()
    print('Verified Cleanuparr SQLite/config backup: ' + final.name)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=('prepare-credentials', 'reconcile', 'backup', 'initial-backup', 'verify'))
    args = parser.parse_args()
    try:
        if args.command == 'prepare-credentials':
            prepare_credentials()
        elif args.command in ('backup', 'initial-backup'):
            backup(prune=args.command == 'backup')
        elif args.command == 'verify':
            api = Api()
            authenticate(api, CONFIG)
            verify(api)
            print('Cleanuparr dry-run safety settings verified.')
        else:
            reconcile()
    except Exception as error:
        # Avoid serialized API bodies, config values, or exception chains in pod logs.
        if isinstance(error, RuntimeError):
            print(str(error), flush=True)
        else:
            print('Cleanuparr bootstrap failed: ' + type(error).__name__, flush=True)
        raise SystemExit(1) from None


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Versioned application backup publication; never execute or delete archive data."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import uuid
from datetime import datetime, timezone

SHA256_RE = re.compile(r'[0-9a-f]{64}')

SPEC = importlib.util.spec_from_file_location('etcd_offsite', Path(__file__).with_name('etcd-offsite-backup.py'))
OFFSITE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(OFFSITE)
RSC_SPEC = importlib.util.spec_from_file_location('rscstore_capture', Path(__file__).with_name('octelium-rscstore-capture.py'))
RSC = importlib.util.module_from_spec(RSC_SPEC)
RSC_SPEC.loader.exec_module(RSC)
CONFIG = Path(__file__).resolve().parents[1] / 'IaC/homelab/us-west-2/operator/application-backup-storage.hcl'
CONTRACTS = {
    'octelium': ('globals.sql', 'octelium.dump'),
    'octelium-rscstore': (*RSC.PARTS, 'capture.json'),
    'multica': ('globals.sql', 'multica.dump', 'uploads.tar', 'capture.json'),
    'affine': ('globals.sql', 'affine.dump', 'blobs.tar', 'config.tar', 'capture.json'),
    'dispatcharr': ('globals.sql', 'dispatcharr.dump', 'data.tar', 'capture.json'),
    'kagent': ('globals.sql', 'kagent.dump'),
    'immich-valkey': ('dump.rdb', 'capture.json'),
    'media-postgres': ('globals.sql', 'sonarr-main.dump', 'sonarr-log.dump',
                       'radarr-main.dump', 'radarr-log.dump', 'prowlarr-main.dump', 'prowlarr-log.dump'),
    'home-assistant': ('config.tar', 'capture.json'),
    'nofx': ('data.tar', 'capture.json'),
    'prometheus-tsdb': ('prometheus-tsdb.part01', 'prometheus-tsdb.part02',
                        'prometheus-tsdb.part03', 'prometheus-tsdb.part04', 'capture.json'),
}
STOPPED_CONFIG_SOURCES = {
    'home-assistant': {'namespace': 'home-assistant', 'pvc': 'home-assistant-config'},
    'nofx': {'namespace': 'nofx', 'pvc': 'nofx-data'},
}
FENCED_APPS = {*STOPPED_CONFIG_SOURCES, 'prometheus-tsdb'}
CREATE_ONLY_APPS = {'kagent', 'octelium-rscstore', *FENCED_APPS}
MAX_SET_BYTES = dict.fromkeys(CONTRACTS, 5 * 1024**3)
# Two fixed halves keep each S3 PutObject below 5 GiB. A complete PVC archive
# can exceed 5 GiB once tar headers are included; the 10 GiB cap fails closed.
MAX_SET_BYTES['octelium-rscstore'] = RSC.MAX_ARCHIVE + 16384
PROMETHEUS_PART_BYTES = 4 * 1024**3
MAX_SET_BYTES['prometheus-tsdb'] = 4 * PROMETHEUS_PART_BYTES + 16384
PROMETHEUS_CAPTURE = {
    'format', 'app', 'namespace', 'pvc', 'pvc_uid', 'captured_at', 'writers_fenced',
    'approved_fence_reference', 'archive_bytes', 'archive_sha256',
}
PROMETHEUS_STS = 'prometheus-prometheus-kube-prometheus-prometheus'
PROMETHEUS_CLAIM = ('monitoring', f'{PROMETHEUS_STS}-db-{PROMETHEUS_STS}-0')
PROMETHEUS_LOCAL_CLAIM = ('monitoring', f'tsdb-acer-{PROMETHEUS_STS}-0')
PROMETHEUS_CLAIMS = (PROMETHEUS_CLAIM, PROMETHEUS_LOCAL_CLAIM)
MAX_AGE = 30 * 3600
ID = re.compile(r'[0-9]{8}T[0-9]{6}Z-[0-9a-f]{64}')


def target():
    value = OFFSITE.read_inputs(CONFIG)
    if (set(value) != {'account_id', 'region', 'bucket'}
            or not re.fullmatch(r'[0-9]{12}', value['account_id'])
            or value['region'] != 'us-east-1'
            or value['bucket'] != f"homelab-application-backups-{value['account_id']}-{value['region']}"):
        raise ValueError('invalid committed destination')
    return value


def now():
    return datetime.now(timezone.utc).timestamp()


def captured(stamp):
    return datetime.strptime(stamp, '%Y%m%dT%H%M%SZ').replace(tzinfo=timezone.utc).timestamp()


def fresh(stamp):
    age = now() - captured(stamp)
    if not -300 <= age <= MAX_AGE:
        raise ValueError('source recovery point is stale or in the future')


def validate_stopped_config_capture(app, source_id, capture):
    """Validate immutable source identity and operator fence for stopped PVC copies."""
    expected = STOPPED_CONFIG_SOURCES[app]
    fields = {'format', 'app', 'namespace', 'pvc', 'pvc_uid', 'captured_at',
              'writers_fenced', 'approved_fence_reference'}
    if (not isinstance(capture, dict) or set(capture) != fields
            or type(capture.get('format')) is not int or capture['format'] != 1
            or capture.get('app') != app
            or capture.get('namespace') != expected['namespace']
            or capture.get('pvc') != expected['pvc']
            or capture.get('captured_at') != source_id
            or capture.get('writers_fenced') is not True
            or not isinstance(capture.get('approved_fence_reference'), str)
            or not capture['approved_fence_reference'].strip()):
        raise ValueError('stopped config capture identity or reviewed writer fence is invalid')
    try:
        pvc_uid = uuid.UUID(capture['pvc_uid'])
        if str(pvc_uid) != capture['pvc_uid'].lower() or pvc_uid.int == 0:
            raise ValueError
    except (ValueError, AttributeError, TypeError):
        raise ValueError('stopped config capture requires the PVC UID') from None


def load_stopped_config_capture(app, source_id, path):
    if path.stat().st_size > 16384:
        raise ValueError('oversized capture record')
    validate_stopped_config_capture(app, source_id, json.loads(path.read_text()))


def validate_prometheus_capture(source_id, capture, objects, directory):
    """Bind ordered archive parts to the fenced Prometheus claim and stream digest."""
    if (not isinstance(capture, dict) or set(capture) != PROMETHEUS_CAPTURE
            or type(capture.get('format')) is not int or capture['format'] != 1
            or capture.get('app') != 'prometheus-tsdb'
            or (capture.get('namespace'), capture.get('pvc')) not in PROMETHEUS_CLAIMS
            or capture.get('captured_at') != source_id
            or capture.get('writers_fenced') is not True
            or not isinstance(capture.get('approved_fence_reference'), str)
            or not capture['approved_fence_reference'].strip()
            or type(capture.get('archive_bytes')) is not int
            or not 4 <= capture['archive_bytes'] <= 4 * PROMETHEUS_PART_BYTES
            or len(capture['approved_fence_reference']) > 1024
            or not isinstance(capture.get('archive_sha256'), str)
            or not SHA256_RE.fullmatch(capture['archive_sha256'])):
        raise ValueError('Prometheus capture identity, writer fence, or archive attestation is invalid')
    try:
        pvc_uid = uuid.UUID(capture['pvc_uid'])
        if str(pvc_uid) != capture['pvc_uid'].lower() or pvc_uid.int == 0:
            raise ValueError
    except (ValueError, AttributeError, TypeError):
        raise ValueError('Prometheus capture requires the source PVC UID') from None
    names = CONTRACTS['prometheus-tsdb'][:4]
    size, digest = 0, hashlib.sha256()
    part_sizes = []
    for name in names:
        item = objects[name]
        part_sizes.append(item['bytes'])
        size += item['bytes']
        path = directory / name
        if OFFSITE.digest(path, archive_digest=digest) != item:
            raise ValueError('Prometheus part checksum differs from manifest')
    if (size != capture['archive_bytes'] or digest.hexdigest() != capture['archive_sha256']
            or max(part_sizes) - min(part_sizes) > 1
            or any(not 0 < item <= PROMETHEUS_PART_BYTES for item in part_sizes)):
        raise ValueError('Prometheus ordered archive parts differ from capture attestation')


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode() + b'\n'


def write(path, data):
    with path.open('xb') as stream:
        os.chmod(path, 0o600)
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def safe_source(path):
    # No symlinks, special files, or multiply linked files, including ancestors.
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError('symlink in source path')
    info = path.lstat()
    if not path.is_file() or info.st_nlink != 1:
        raise ValueError('source must be an ordinary single-link file')


def prepare(source, workspace, app):
    """Copy only a completed recovery set's checksummed file allowlist."""
    if app not in CONTRACTS:
        raise ValueError('unsupported application')
    fresh(source.name)
    names = CONTRACTS[app]
    safe_source(source / 'SHA256SUMS')
    if (source / 'SHA256SUMS').stat().st_size > 16384:
        raise ValueError('oversized checksum manifest')
    lines = (source / 'SHA256SUMS').read_text().splitlines()
    hashes = {}
    for line in lines:
        match = re.fullmatch(r'([0-9a-f]{64})  (?:\./)?([a-z0-9.-]+)', line)
        if not match or match[2] not in names or match[2] in hashes:
            raise ValueError('invalid source checksum manifest')
        hashes[match[2]] = match[1]
    if set(hashes) != set(names):
        raise ValueError('incomplete application recovery set')
    workspace = OFFSITE.backup.private_directory(workspace)
    pending = Path(tempfile.mkdtemp(prefix='.partial-source-', dir=workspace))
    objects = {}
    for name in names:
        safe_source(source / name)
        descriptor = os.open(source / name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(descriptor, 'rb') as original:
            info = os.fstat(original.fileno())
            max_file = PROMETHEUS_PART_BYTES if app == 'prometheus-tsdb' else 5 * 1024**3
            if app == 'prometheus-tsdb' and name == 'capture.json':
                max_file = 16384
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not 0 < info.st_size <= max_file:
                raise ValueError('invalid source file')
            with (pending / name).open('xb') as output:
                os.chmod(pending / name, 0o600)
                remaining = info.st_size
                if sum(item['bytes'] for item in objects.values()) + remaining > MAX_SET_BYTES[app]:
                    raise ValueError('recovery set exceeds publication budget')
                while remaining:
                    chunk = original.read(min(remaining, 1024 * 1024))
                    if not chunk:
                        raise ValueError('source truncated during copy')
                    output.write(chunk)
                    remaining -= len(chunk)
                if original.read(1):
                    raise ValueError('source grew during copy')
        (pending / name).chmod(0o600)
        OFFSITE.sync_file(pending / name)
        objects[name] = OFFSITE.digest(pending / name)
        if objects[name]['sha256'] != hashes[name]:
            raise ValueError('source checksum failure')
    if sum(item['bytes'] for item in objects.values()) > MAX_SET_BYTES[app]:
        raise ValueError('recovery set exceeds publication budget')
    if app in ('multica', 'affine', 'dispatcharr', 'octelium-rscstore', 'immich-valkey'):
        if (pending / 'capture.json').stat().st_size > 16384:
            raise ValueError('oversized capture record')
        capture = json.loads((pending / 'capture.json').read_text())
        if (capture.get('captured_at') != source.name or capture.get('writers_fenced') is not True
                or not isinstance(capture.get('approved_fence_reference'), str)
                or not capture['approved_fence_reference'].strip()):
            raise ValueError('paired database/blob sets require a reviewed writer fence')
        if app == 'immich-valkey' and (
                capture.get('checked_rdb_sha256') != objects['dump.rdb']['sha256']
                or capture.get('isolated_restore_matches') is not True):
            raise ValueError('Valkey requires a checked RDB with an isolated restore comparison')
        if app == 'octelium-rscstore':
            RSC.validate_bundle(pending, capture)
    if app in STOPPED_CONFIG_SOURCES:
        load_stopped_config_capture(app, source.name, pending / 'capture.json')
    if app == 'prometheus-tsdb':
        if (pending / 'capture.json').stat().st_size > 16384:
            raise ValueError('oversized capture record')
        validate_prometheus_capture(source.name, json.loads((pending / 'capture.json').read_text()),
                                    objects, pending)
    return seal_preparation(pending, workspace, app, source.name, objects)


def seal_preparation(pending, workspace, app, stamp, objects):
    record = {'format': 1, 'app': app, 'captured_at': stamp, 'objects': objects}
    identifier = stamp + '-' + hashlib.sha256(canonical(record)).hexdigest()
    validate_record(record, identifier)
    write(pending / 'source.json', canonical(record))
    OFFSITE.backup.sync_directory(pending)
    complete = workspace / identifier
    if complete.exists():
        if load(complete) != record:
            raise ValueError('existing preparation differs')
        # Keep the duplicate working copy; no automated archive deletion.
        return complete
    pending.rename(complete)
    OFFSITE.backup.sync_directory(workspace)
    return complete


def prometheus_identity(stamp, pvc_uid, fence_reference, pvc):
    claim = ('monitoring', pvc)
    if claim not in PROMETHEUS_CLAIMS:
        raise ValueError('Prometheus source PVC is not allowlisted')
    if not re.fullmatch(r'[0-9]{8}T[0-9]{6}Z', stamp):
        raise ValueError('invalid Prometheus snapshot timestamp')
    fresh(stamp)
    if (not isinstance(fence_reference, str) or not fence_reference.strip()
            or len(fence_reference) > 1024):
        raise ValueError('approved writer-fence reference is required')
    try:
        parsed_uid = uuid.UUID(pvc_uid)
        if str(parsed_uid) != pvc_uid.lower() or parsed_uid.int == 0:
            raise ValueError
    except (ValueError, AttributeError, TypeError):
        raise ValueError('source PVC UID is invalid') from None
    return str(parsed_uid), claim


def split_prometheus(stream, pending, archive_bytes):
    part_names = CONTRACTS['prometheus-tsdb'][:4]
    base, remainder = divmod(archive_bytes, 4)
    overall = hashlib.sha256()
    objects = {}
    for index, name in enumerate(part_names):
        part_size = base + (index < remainder)
        remaining = part_size
        part_digest = hashlib.sha256()
        part = pending / name
        with part.open('xb') as output:
            os.chmod(part, 0o600)
            while remaining:
                chunk = stream.read(min(remaining, 1024 * 1024))
                if not chunk:
                    raise ValueError('Prometheus archive stream ended before measured byte count')
                output.write(chunk)
                overall.update(chunk)
                part_digest.update(chunk)
                remaining -= len(chunk)
            output.flush()
            os.fsync(output.fileno())
        objects[name] = {'bytes': part_size, 'sha256': part_digest.hexdigest()}
    if stream.read(1):
        raise ValueError('Prometheus archive stream exceeds measured byte count')
    return objects, overall.hexdigest()


def record_prometheus(pending, stamp, uid, fence_reference, archive_bytes, archive_sha256,
                      objects, claim):
    capture = {
        'format': 1, 'app': 'prometheus-tsdb', 'namespace': claim[0],
        'pvc': claim[1], 'pvc_uid': uid, 'captured_at': stamp,
        'writers_fenced': True, 'approved_fence_reference': fence_reference.strip(),
        'archive_bytes': archive_bytes, 'archive_sha256': archive_sha256,
    }
    capture_path = pending / 'capture.json'
    write(capture_path, canonical(capture))
    objects['capture.json'] = OFFSITE.digest(capture_path)
    sums = ''.join(f"{item['sha256']}  {name}\n" for name, item in objects.items())
    write(pending / 'SHA256SUMS', sums.encode())
    if (pending / 'SHA256SUMS').read_text() != sums:
        raise ValueError('Prometheus archive checksum manifest is invalid')
    for name in objects:
        safe_source(pending / name)
    validate_prometheus_capture(stamp, capture, objects, pending)


def capture_prometheus(source, workspace, stamp, pvc_uid, fence_reference, pvc):
    """Split a completed fenced TSDB snapshot into four streamed, ordered parts."""
    uid, claim = prometheus_identity(stamp, pvc_uid, fence_reference, pvc)
    source = Path(source)
    safe_source(source)
    OFFSITE.private_file(source)
    info = source.stat()
    if not 4 <= info.st_size <= 4 * PROMETHEUS_PART_BYTES:
        raise ValueError('Prometheus snapshot must contain 4 bytes through 16 GiB')
    workspace = OFFSITE.backup.private_directory(workspace)
    target = workspace / stamp
    if target.exists():
        raise ValueError('Prometheus capture destination already exists')
    pending = Path(tempfile.mkdtemp(prefix='.partial-prometheus-', dir=workspace))
    os.chmod(pending, 0o700)
    descriptor = os.open(source, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, 'rb') as original:
        opened = os.fstat(original.fileno())
        if (not stat.S_ISREG(opened.st_mode) or opened.st_nlink != 1
                or not os.path.samestat(opened, info) or opened.st_size != info.st_size
                or opened.st_mtime_ns != info.st_mtime_ns or opened.st_ctime_ns != info.st_ctime_ns):
            raise ValueError('Prometheus snapshot changed before splitting')
        objects, checksum = split_prometheus(original, pending, info.st_size)
        final_info = os.fstat(original.fileno())
        if (final_info.st_size != info.st_size
                or final_info.st_mtime_ns != opened.st_mtime_ns
                or final_info.st_ctime_ns != opened.st_ctime_ns):
            raise ValueError('Prometheus snapshot grew during split')
    record_prometheus(pending, stamp, uid, fence_reference, info.st_size, checksum, objects, claim)
    OFFSITE.backup.sync_directory(pending)
    if target.exists():
        raise ValueError('Prometheus capture destination already exists')
    pending.rename(target)
    OFFSITE.backup.sync_directory(workspace)
    return target


def capture_prometheus_stream(stream, workspace, stamp, pvc_uid, fence_reference,
                              archive_bytes, archive_sha256, pvc):
    """Write stdin directly as the final prepared multipart recovery set."""
    uid, claim = prometheus_identity(stamp, pvc_uid, fence_reference, pvc)
    if type(archive_bytes) is not int or not 4 <= archive_bytes <= 4 * PROMETHEUS_PART_BYTES:
        raise ValueError('Prometheus snapshot must contain 4 bytes through 16 GiB')
    if not isinstance(archive_sha256, str) or not SHA256_RE.fullmatch(archive_sha256):
        raise ValueError('independently measured archive SHA-256 is required')
    workspace = OFFSITE.backup.private_directory(workspace)
    pending = Path(tempfile.mkdtemp(prefix='.partial-prometheus-stream-', dir=workspace))
    os.chmod(pending, 0o700)
    objects, actual = split_prometheus(stream, pending, archive_bytes)
    if actual != archive_sha256:
        raise ValueError('Prometheus archive stream differs from independently measured SHA-256')
    record_prometheus(pending, stamp, uid, fence_reference, archive_bytes, actual, objects, claim)
    target = seal_preparation(pending, workspace, 'prometheus-tsdb', stamp, objects)
    load(target)
    return target


def validate_record(record, identifier, versions=False):
    if (not ID.fullmatch(identifier) or record.get('format') != 1
            or record.get('app') not in CONTRACTS
            or record.get('captured_at') != identifier[:16]
            or set(record.get('objects', {})) != set(CONTRACTS[record['app']])):
        raise ValueError('invalid application manifest')
    captured(record['captured_at'])
    unversioned = {}
    for name, item in record['objects'].items():
        digest = item.get('digest', {}) if versions else item
        if (set(digest) != {'bytes', 'sha256'} or type(digest['bytes']) is not int
                or not 0 < digest['bytes'] <= (PROMETHEUS_PART_BYTES if record.get('app') == 'prometheus-tsdb'
                                               else 5 * 1024**3)
                or not SHA256_RE.fullmatch(digest['sha256'])):
            raise ValueError('invalid object digest')
        if versions and (not isinstance(item.get('version_id'), str)
                         or item['version_id'] in ('', 'null')):
            raise ValueError('missing immutable object version')
        unversioned[name] = digest
    if sum(item['bytes'] for item in unversioned.values()) > MAX_SET_BYTES[record['app']]:
        raise ValueError('recovery set exceeds publication budget')
    if (record['app'] == 'prometheus-tsdb'
            and unversioned['capture.json']['bytes'] > 16384):
        raise ValueError('oversized Prometheus capture record')
    original = {'format': 1, 'app': record['app'], 'captured_at': record['captured_at'], 'objects': unversioned}
    if hashlib.sha256(canonical(original)).hexdigest() != identifier[17:]:
        raise ValueError('manifest identity mismatch')
    return original


def load(directory):
    directory = OFFSITE.backup.private_directory(directory)
    OFFSITE.private_file(directory / 'source.json')
    record = json.loads((directory / 'source.json').read_text())
    validate_record(record, directory.name)
    prometheus = record['app'] == 'prometheus-tsdb'
    for name, digest in record['objects'].items():
        if prometheus and name in CONTRACTS['prometheus-tsdb'][:4]:
            continue  # Check each part and the ordered archive together below.
        if OFFSITE.digest(directory / name) != digest:
            raise ValueError('prepared source changed')
    if prometheus:
        validate_prometheus_capture(record['captured_at'], json.loads((directory / 'capture.json').read_text()),
                                    record['objects'], directory)
    return record


def upload(aws, key, path, digest, *, create_only=False, recover_existing=False):
    if recover_existing and not create_only:
        raise ValueError('Existing-object recovery requires conditional creation')
    args = ['--key', key, '--checksum-mode', 'ENABLED']
    # Scoped CI cannot probe a missing key with an unversioned HEAD. A fresh
    # publication uses a conditional PUT and verifies only the returned version.
    metadata = None if create_only else aws.call('s3api', 'head-object', args, missing=True)
    if metadata is None:
        arguments = [
            '--key', key, '--body', str(path), '--if-none-match', '*',
            '--checksum-algorithm', 'SHA256', '--checksum-sha256', OFFSITE.checksum(digest),
            '--server-side-encryption', 'aws:kms', '--ssekms-key-id',
            f"arn:aws:kms:{aws.target['region']}:{aws.target['account_id']}:alias/aws/s3",
            '--bucket-key-enabled']
        try:
            if recover_existing:
                response = aws.call('s3api', 'put-object', arguments, conditional_conflicts=True)
            else:
                response = aws.call('s3api', 'put-object', arguments)
        except OFFSITE.ConditionalPutConflict:
            if not recover_existing:
                raise
            # Only a definitive 412 permits discovery. Pin and independently
            # recheck that version; publish() then downloads and hashes its bytes.
            metadata = aws.call('s3api', 'head-object', args)
            version = OFFSITE.object_metadata(metadata, digest)
            pinned = aws.call('s3api', 'head-object', [*args, '--version-id', version])
            return OFFSITE.object_metadata(pinned, digest, version)
        version = response.get('VersionId')
        if not version or version == 'null':
            raise ValueError('unversioned upload')
        metadata = aws.call('s3api', 'head-object', [*args, '--version-id', version])
        return OFFSITE.object_metadata(metadata, digest, version)
    return OFFSITE.object_metadata(metadata, digest)


def download(aws, key, item, path):
    metadata = aws.call('s3api', 'get-object', [
        '--key', key, '--version-id', item['version_id'], '--checksum-mode', 'ENABLED', str(path)])
    path.chmod(0o600)
    OFFSITE.sync_file(path)
    OFFSITE.object_metadata(metadata, item['digest'], item['version_id'])
    if OFFSITE.digest(path) != item['digest']:
        raise ValueError('downloaded bytes failed checksum')


def publish(directory, workspace, aws, *, create_only=False, expected_app=None):
    record = load(directory)
    if expected_app is not None and record['app'] != expected_app:
        raise ValueError('application differs from preparation')
    prometheus = record['app'] == 'prometheus-tsdb'
    if prometheus and not create_only:
        raise ValueError('Prometheus publication requires create-only mode')
    if record['app'] in STOPPED_CONFIG_SOURCES:
        if not create_only:
            raise ValueError('stopped config publication requires create-only mode')
        load_stopped_config_capture(record['app'], record['captured_at'], directory / 'capture.json')
    fresh(record['captured_at'])
    aws.check()
    prefix = f"applications/{record['app']}/{directory.name}"
    recover_existing = create_only and record['app'] in {'kagent', *FENCED_APPS}
    manifest = {'format': 1, 'app': record['app'], 'captured_at': record['captured_at'], 'objects': {}}
    scratch = Path(tempfile.mkdtemp(prefix='.partial-verification-', dir=workspace))
    for name, digest in record['objects'].items():
        if prometheus:
            # The complete archive is checked before uploading and again before
            # committing. Only check the object about to be uploaded here.
            if OFFSITE.digest(directory / name) != digest:
                raise ValueError('source changed during publication')
        elif load(directory) != record:
            raise ValueError('source changed during publication')
        version = upload(aws, f'{prefix}/{name}', directory / name, digest, create_only=create_only,
                         recover_existing=recover_existing)
        item = {'digest': digest, 'version_id': version}
        download(aws, f'{prefix}/{name}', item, scratch / name)
        manifest['objects'][name] = item
        if prometheus and name in CONTRACTS['prometheus-tsdb'][:4]:
            # Keep only tiny publication receipts; full retrieval follows separately.
            (scratch / name).unlink()
    fresh(record['captured_at'])
    if load(directory) != record:
        raise ValueError('source changed before completion')
    # A remote completion marker exists only after every version was downloaded
    # and its actual bytes checked. Content is deterministic for resumable PUTs.
    write(scratch / 'complete.json', canonical(manifest))
    digest = OFFSITE.digest(scratch / 'complete.json')
    version = upload(aws, f'{prefix}/complete.json', scratch / 'complete.json', digest,
                     create_only=create_only, recover_existing=recover_existing)
    download(aws, f'{prefix}/complete.json', {'digest': digest, 'version_id': version}, scratch / 'marker-check.json')
    OFFSITE.save(directory / 'publication.json', {'destination': aws.target, 'id': directory.name,
                 'marker_version': version, 'verified_at': now(), 'application_restore_tested': False})
    return directory.name


def retrieve(app, identifier, workspace, aws):
    if app not in CONTRACTS or not ID.fullmatch(identifier):
        raise ValueError('invalid application or recovery ID')
    workspace = OFFSITE.backup.private_directory(workspace)
    aws.check()
    prefix = f'applications/{app}/{identifier}'
    scratch = Path(tempfile.mkdtemp(prefix='.partial-retrieval-', dir=workspace))
    meta = aws.call('s3api', 'head-object', ['--key', f'{prefix}/complete.json', '--checksum-mode', 'ENABLED'])
    if not 0 < meta.get('ContentLength', 0) <= 16384:
        raise ValueError('invalid completion marker size')
    # Resolve the immutable marker version before reading any content.
    version = meta.get('VersionId')
    if not version or version == 'null':
        raise ValueError('unversioned completion marker')
    response = aws.call('s3api', 'get-object', ['--key', f'{prefix}/complete.json', '--version-id', version,
                        '--checksum-mode', 'ENABLED', str(scratch / 'complete.json')])
    (scratch / 'complete.json').chmod(0o600)
    OFFSITE.sync_file(scratch / 'complete.json')
    digest = OFFSITE.digest(scratch / 'complete.json')
    OFFSITE.object_metadata(meta, digest, version)
    OFFSITE.object_metadata(response, digest, version)
    record = json.loads((scratch / 'complete.json').read_text())
    validate_record(record, identifier, versions=True)
    if record['app'] != app:
        raise ValueError('wrong application')
    for name, item in record['objects'].items():
        download(aws, f'{prefix}/{name}', item, scratch / name)
    if app == 'prometheus-tsdb':
        validate_prometheus_capture(identifier[:16], json.loads((scratch / 'capture.json').read_text()),
                                    {name: item['digest'] for name, item in record['objects'].items()}, scratch)
    if app in STOPPED_CONFIG_SOURCES:
        load_stopped_config_capture(app, identifier[:16], scratch / 'capture.json')
    OFFSITE.save(scratch / 'retrieval.json', {'id': identifier, 'marker_version': version,
                 'destination': aws.target, 'verified_at': now(), 'application_restore_tested': False})
    complete = scratch.with_name(scratch.name.replace('.partial-', '', 1))
    scratch.rename(complete)
    OFFSITE.backup.sync_directory(workspace)
    return complete


def completed(aws, app):
    if app not in CONTRACTS:
        raise ValueError('unsupported application')
    aws.check()
    prefix = f'applications/{app}/'
    response = aws.call('s3api', 'list-objects-v2', ['--prefix', prefix])
    # AWS CLI JSON pagination aggregates Contents. Partial object prefixes are
    # never candidates. Invalid completion IDs fail closed.
    result = []
    for item in response.get('Contents', []):
        key = item['Key']
        if key.endswith('/complete.json'):
            identifier = key.removeprefix(prefix).removesuffix('/complete.json')
            if not ID.fullmatch(identifier):
                raise ValueError('unexpected completion marker')
            result.append(identifier)
    return sorted(result)


def retention_plan(identifiers, current=None):
    """Advisory only: retain all; protect newest seven and all under 30 days."""
    current = now() if current is None else current
    identifiers = sorted(set(identifiers))
    if any(not ID.fullmatch(item) for item in identifiers):
        raise ValueError('invalid retention inventory')
    protected = set(identifiers[-7:])
    return [item for item in identifiers if item not in protected
            and current - captured(item[:16]) > 30 * 86400]


def metrics(path, app, success, stamp=0):
    data = (f'homelab_application_backup_check_success{{app="{app}"}} {int(success)}\n'
            f'homelab_application_backup_capture_timestamp_seconds{{app="{app}"}} {stamp}\n'
            f'homelab_application_backup_check_timestamp_seconds{{app="{app}"}} {now()}\n')
    with tempfile.TemporaryDirectory(prefix='.' + path.name + '-', dir=path.parent) as directory:
        temporary = Path(directory) / path.name
        write(temporary, data.encode())
        temporary.replace(path)
    OFFSITE.backup.sync_directory(path.parent)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['capture-prometheus', 'capture-prometheus-stream',
                                            'prepare', 'publish', 'retrieve', 'check', 'retention-plan'])
    parser.add_argument('--app', choices=CONTRACTS, required=True)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--source', type=Path)
    parser.add_argument('--source-id', help='UTC snapshot ID YYYYMMDDTHHMMSSZ')
    parser.add_argument('--archive-bytes', type=int, help='independently measured raw archive byte count')
    parser.add_argument('--archive-sha256', help='independently measured raw archive SHA-256')
    parser.add_argument('--source-pvc', choices=sorted(name for _, name in PROMETHEUS_CLAIMS),
                        help='exact allowlisted claim name read from the fenced Prometheus source')
    parser.add_argument('--pvc-uid', help='UID read from the fenced Prometheus source PVC')
    parser.add_argument('--fence-reference', help='reviewed writer-fence evidence reference')
    parser.add_argument('--id')
    parser.add_argument('--aws-cli', type=Path)
    parser.add_argument('--profile', default='application-backup')
    parser.add_argument('--metrics', type=Path)
    parser.add_argument('--create-only', action='store_true',
                        help='publish a supported recovery set using conditional PUTs')
    args = parser.parse_args()
    if args.create_only and (args.command != 'publish' or args.app not in CREATE_ONLY_APPS):
        parser.error('--create-only requires publish with a supported create-only application')
    capturing = args.command in ('capture-prometheus', 'capture-prometheus-stream')
    if args.source_pvc and not capturing:
        parser.error('--source-pvc is only valid for Prometheus capture')
    if capturing and args.app != 'prometheus-tsdb':
        parser.error(f'{args.command} requires --app prometheus-tsdb')
    os.umask(0o077)
    success, stamp = False, 0
    try:
        workspace = OFFSITE.backup.private_directory(args.workspace)
        if args.command == 'capture-prometheus-stream':
            if (args.source is not None or not args.source_id or not args.source_pvc
                    or not args.pvc_uid or not args.fence_reference
                    or args.archive_bytes is None or not args.archive_sha256):
                parser.error('capture-prometheus-stream requires stdin, --source-id, --source-pvc, '
                             '--pvc-uid, --fence-reference, --archive-bytes and --archive-sha256 '
                             'without --source')
            print(capture_prometheus_stream(
                sys.stdin.buffer, workspace, args.source_id, args.pvc_uid, args.fence_reference,
                args.archive_bytes, args.archive_sha256, args.source_pvc).name)
            return 0
        if args.command == 'capture-prometheus':
            if (not args.source or not args.source_id or not args.source_pvc
                    or not args.pvc_uid or not args.fence_reference):
                parser.error('capture-prometheus requires --source, --source-id, --source-pvc, '
                             '--pvc-uid and --fence-reference')
            print(capture_prometheus(args.source, workspace, args.source_id, args.pvc_uid,
                                     args.fence_reference, args.source_pvc))
            return 0
        if args.command == 'prepare':
            print(prepare(args.source, workspace, args.app).name)
            return 0
        aws = OFFSITE.AWS(args.aws_cli, args.profile, target())
        if args.command == 'publish':
            if not args.id or not ID.fullmatch(args.id):
                raise ValueError('explicit prepared recovery ID required')
            print(publish(workspace / args.id, workspace, aws, create_only=args.create_only, expected_app=args.app))
        elif args.command == 'retrieve':
            print(retrieve(args.app, args.id or '', workspace, aws).name)
        else:
            identifiers = completed(aws, args.app)
            if args.command == 'retention-plan':
                print(json.dumps({'delete_authorized': False, 'actual_retention': 'indefinite',
                                  'review_candidates': retention_plan(identifiers)}))
            else:
                if not identifiers:
                    raise ValueError('no independently completed backup')
                identifier = identifiers[-1]
                fresh(identifier[:16])
                retrieve(args.app, identifier, workspace, aws)
                fresh(identifier[:16])
                success, stamp = True, captured(identifier[:16])
        return 0
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError):
        print('Application backup failed; retain private scratch. No cleanup or restore was attempted.', file=sys.stderr)
        return 1
    finally:
        if args.command == 'check' and args.metrics:
            metrics(args.metrics, args.app, success, stamp)


if __name__ == '__main__':
    sys.exit(main())

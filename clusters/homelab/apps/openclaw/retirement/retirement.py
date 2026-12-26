#!/usr/bin/env python3
"""Inventory and independently restore-verify retained legacy OpenClaw state."""

import argparse
import errno
import gzip
import hashlib
import importlib.util
import json
import os
import re
import posixpath
import shutil
import sqlite3
import stat
import sys
import tarfile
import tempfile
import threading
import time
from contextlib import closing, contextmanager
from pathlib import Path, PurePosixPath


STORAGE = Path(__file__).with_name('runtime-storage.py')
if not STORAGE.exists():
    STORAGE = Path(__file__).parent.parent / 'assistant/runtime-storage.py'
spec = importlib.util.spec_from_file_location('openclaw_runtime_storage', STORAGE)
runtime_storage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runtime_storage)

KEEPALIVE_SECONDS = 30


def keepalive(stop):
    while not stop.wait(KEEPALIVE_SECONDS):
        print('Legacy retention operation active', file=sys.stderr, flush=True)


def private_dir(path, owner=None):
    path = Path(path)
    if not path.is_absolute() or path.is_symlink():
        raise ValueError('private destination must be an absolute, non-symlink directory')
    path = path.resolve(strict=True)
    info = path.stat()
    if not path.is_dir() or info.st_uid != (os.getuid() if owner is None else owner) \
            or stat.S_IMODE(info.st_mode) != 0o700:
        raise ValueError('private destination must be owned by this user with mode 0700')
    if any((part / '.git').exists() for part in (path, *path.parents)):
        raise ValueError('private destination must be outside Git')
    return path


def private_file(path, owner=None):
    path = Path(path)
    if path.is_symlink():
        raise ValueError('private file cannot be a symlink')
    info = path.stat()
    if not path.is_file() or info.st_uid != (os.getuid() if owner is None else owner) \
            or stat.S_IMODE(info.st_mode) != 0o600:
        raise ValueError('private file must be owned by this user with mode 0600')
    private_dir(path.parent, owner)
    return path


@contextmanager
def sqlite_phase(phase):
    try:
        yield
    except sqlite3.Error as error:
        error.retirement_phase = phase
        raise


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def content_identity(value):
    return json.dumps({key: value[key] for key in ('path', 'type', 'sha256', 'target')
                       if key in value}, sort_keys=True).encode() + b'\n'


def tree_paths(root):
    """Visit paths in Path order without holding the whole retained tree in RAM."""
    pending = [iter((root,))]
    while pending:
        try:
            path = next(pending[-1])
        except StopIteration:
            pending.pop()
            continue
        info = path.lstat()
        yield path, info
        if stat.S_ISDIR(info.st_mode):
            pending.append(iter(sorted(path.iterdir())))


def tree(root):
    """Bind every retained byte and permission, including historical archives."""
    record, content = hashlib.sha256(), hashlib.sha256()
    count = total = 0
    for path, info in tree_paths(root):
        if not (stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode)
                or stat.S_ISLNK(info.st_mode)):
            raise ValueError('unsupported special file in legacy state')
        value = {
            'path': str(path.relative_to(root)), 'mode': stat.S_IMODE(info.st_mode),
            'uid': info.st_uid, 'gid': info.st_gid, 'size': info.st_size,
            'mtimeNs': info.st_mtime_ns,
            'type': 'file' if stat.S_ISREG(info.st_mode) else
                    'link' if stat.S_ISLNK(info.st_mode) else 'directory',
        }
        if stat.S_ISREG(info.st_mode):
            # Zero-byte, unreadable NAS files still have exact known content.
            value['sha256'] = (hashlib.sha256(b'').hexdigest()
                               if info.st_size == 0 and not (info.st_mode & 0o444)
                               else digest(path))
            total += info.st_size
        elif stat.S_ISLNK(info.st_mode):
            value['target'] = os.readlink(path)
        record.update(json.dumps(value, sort_keys=True).encode() + b'\n')
        content.update(content_identity(value))
        count += 1
    return {'entries': count, 'bytes': total, 'sha256': record.hexdigest(),
            'contentSha256': content.hexdigest()}


def write_private(path, value, owner=None):
    private_dir(path.parent, owner)
    with path.open('x', encoding='utf-8') as output:
        os.fchmod(output.fileno(), 0o600)
        json.dump(value, output, sort_keys=True, indent=2)
        output.write('\n')
        output.flush()
        os.fsync(output.fileno())


def config_at(path):
    config = json.loads(Path(path).read_text())['legacyRetention']
    for key in ('requiredLocal', 'requiredNas'):
        for name in config[key]:
            item = PurePosixPath(name)
            if item.is_absolute() or '..' in item.parts or str(item) in ('', '.'):
                raise ValueError('unsafe committed required path')
    return config


def verify_read_only_database(path, config, expected_uid=None):
    # SQLite must rebuild WAL shared memory; the retained source mount is read-only.
    with tempfile.TemporaryDirectory(prefix='sqlite-', dir=private_dir(
            Path(config['scratchRoot']))) as directory:
        copy = Path(directory) / path.name
        for source, target, required in ((path, copy, True),
                                         (Path(str(path) + '-wal'), Path(str(copy) + '-wal'), False)):
            try:
                descriptor = os.open(source, os.O_RDONLY | os.O_NOFOLLOW)
            except FileNotFoundError:
                if required:
                    raise
                continue
            except OSError as error:
                if error.errno == errno.ELOOP:
                    raise ValueError('untrusted legacy SQLite source') from error
                raise
            with os.fdopen(descriptor, 'rb') as original:
                info = os.fstat(original.fileno())
                if (not stat.S_ISREG(info.st_mode) or info.st_uid != (
                        config['localUid'] if expected_uid is None else expected_uid)
                        or info.st_nlink != 1):
                    raise ValueError('untrusted legacy SQLite source')
                with target.open('xb') as writable:
                    os.fchmod(writable.fileno(), 0o600)
                    shutil.copyfileobj(original, writable)
        runtime_storage.verify_database(copy, private_copy=True)


def roots(config):
    local, nas = Path(config['localRoot']), Path(config['nasRoot'])
    for root, uid in ((local, config['localUid']), (nas, config['nasUid'])):
        if root.is_symlink() or not root.is_dir() or root.stat().st_uid != uid:
            raise ValueError('legacy root missing or ownership changed')
    if local.resolve() == nas.resolve() or local.resolve().is_relative_to(nas.resolve()):
        raise ValueError('local and NAS roots overlap')
    for relative in config['requiredLocal']:
        file = local / relative
        if not file.is_file() or file.is_symlink() or file.stat().st_uid != config['localUid']:
            raise ValueError('required local database missing or ownership changed')
        verify_read_only_database(file, config)
    for relative in config['requiredNas']:
        item = nas / relative
        if not item.is_dir() or item.is_symlink() or not any(item.iterdir()):
            raise ValueError('required NAS state or historical checkpoint missing')
    for relative, mount in (
        (config['requiredLocal'][0], config['stateMount']),
        (config['requiredLocal'][1], config['agentMount']),
    ):
        target = Path(mount) / Path(relative).name
        if not target.is_file() or not (local / relative).samefile(target):
            raise ValueError('overlapping local PV mount identity changed')
    return local, nas


def volume_identity(status, config):
    checked = status.get('checkedAt')
    if (type(checked) is not int or not 0 <= time.time() - checked <= 120
            or status.get('namespace') != config['namespace']
            or status.get('deployment') != config['deployment']
            or status.get('nodeReady') is not True):
        raise ValueError('legacy Kubernetes inventory is stale or uncertain')
    claims = {name: config[name] for name in ('localClaim', 'stateClaim', 'agentClaim', 'nasClaim')}
    volumes = status.get('volumes')
    if not isinstance(volumes, dict) or set(volumes) != set(claims.values()):
        raise ValueError('legacy volume identity is incomplete')
    for claim, item in volumes.items():
        if (not isinstance(item, dict) or set(item) != {'pvcUid', 'pvName', 'pvUid'}
                or any(not isinstance(value, str) or len(value) < 8 for value in item.values())
                or claim != config['nasClaim'] and item['pvName'] != claim):
            raise ValueError('legacy PVC/PV identity is incomplete or unexpected')
    if (status.get('image') != config['image']
            or status.get('assistantSha256') != config['assistantSha256']
            or status.get('claims') != claims or status.get('node') != config['node']):
        raise ValueError('legacy deployment or claim identity changed')
    return {'image': status['image'], 'assistantSha256': status['assistantSha256'],
            'volumes': volumes}


def inventory(config, status=None):
    identity = volume_identity(status, config) if status is not None else None
    local, nas = roots(config)
    result = {
        'format': 1,
        'node': config['node'],
        'claims': {name: config[name] for name in ('localClaim', 'stateClaim', 'agentClaim', 'nasClaim')},
        'roots': {
            'local': {'device': local.stat().st_dev, 'inode': local.stat().st_ino,
                      'uid': local.stat().st_uid, 'tree': tree(local)},
            'nas': {'device': nas.stat().st_dev, 'inode': nas.stat().st_ino,
                    'uid': nas.stat().st_uid, 'tree': tree(nas)},
        },
        'databases': {name: {'bytes': (local / name).stat().st_size,
                             'sha256': digest(local / name)} for name in config['requiredLocal']},
        'requiredNas': config['requiredNas'],
    }
    if status is not None:
        result['kubernetes'] = identity
        if not all(status.get('roots', {}).get(name) == {
            key: result['roots'][name][key] for key in ('device', 'inode', 'uid')
        } for name in ('local', 'nas')):
            raise ValueError('legacy mounted root identity changed')
    return result


def stopped(status, config, observed, baseline):
    checked = status.get('checkedAt')
    roots_match = all(status.get('roots', {}).get(name) == {
        key: observed['roots'][name][key] for key in ('device', 'inode', 'uid')
    } for name in ('local', 'nas'))
    if (type(checked) is not int or not 0 <= time.time() - checked <= 120
            or status.get('namespace') != config['namespace']
            or status.get('node') != config['node']
            or status.get('nodeReady') is not True
            or status.get('deployment') != config['deployment']
            or status.get('image') != config['image']
            or status.get('assistantSha256') != config['assistantSha256']
            or status.get('replicas') != 0 or status.get('readyReplicas') != 0
            or status.get('pods') != 0 or status.get('cronJob') != config['cronJob']
            or not (status.get('cronJobSuspended') is True
                    or status.get('cronJobAbsent') is True)
            or status.get('activeJobs') != 0
            or status.get('claims') != observed['claims']
            or volume_identity(status, config) != observed.get('kubernetes')
            or observed.get('kubernetes') != baseline.get('kubernetes')
            or {name: {key: item[key] for key in ('device', 'inode', 'uid')}
                for name, item in observed['roots'].items()} != baseline.get('rootIdentity')
            or not roots_match):
        raise ValueError('legacy writer or source identity is active, missing, or uncertain')


class DiskInodes:
    """Keep tarfile's hardlink lookup on private disk, not in the Python heap."""

    def __init__(self, db):
        self.db = db
        db.execute('CREATE TABLE inodes (id TEXT PRIMARY KEY, name TEXT NOT NULL) WITHOUT ROWID')

    @staticmethod
    def key(inode):
        return f'{inode[0]}:{inode[1]}'

    def __contains__(self, inode):
        return self.db.execute('SELECT 1 FROM inodes WHERE id = ?',
                               (self.key(inode),)).fetchone() is not None

    def __getitem__(self, inode):
        row = self.db.execute('SELECT name FROM inodes WHERE id = ?',
                              (self.key(inode),)).fetchone()
        if row is None:
            raise KeyError(inode)
        return row[0]

    def __setitem__(self, inode, name):
        self.db.execute('INSERT OR REPLACE INTO inodes VALUES (?, ?)',
                        (self.key(inode), name))


def add_tree(tar, root, label):
    def check(member):
        if not (member.isfile() or member.isdir() or member.issym() or member.islnk()):
            raise ValueError('unsupported special file in legacy state')
        # Python 3.11 retains every written header unless the cache is cleared.
        tar.members.clear()
        # Retain raw link targets; independent restore creates links only after data verification.
        if member.isfile() and member.size == 0 and not (member.mode & 0o444):
            tar.addfile(member)
            return None
        return member

    tar.add(root, arcname=label, recursive=True, filter=check)


def member_kind(member):
    for predicate, kind in ((member.isfile, 'file'), (member.isdir, 'directory'),
                            (member.issym, 'symlink'), (member.islnk, 'hardlink')):
        if predicate():
            return kind
    raise ValueError('archive contains unsafe or duplicate member')


def index_bundle(bundle, index):
    """Validate all headers before extraction, with membership stored on disk."""
    with tarfile.open(bundle, 'r|gz') as tar:
        for member in tar:
            # Python 3.11 also caches headers in stream mode; SQLite is the index.
            tar.members.clear()
            name = PurePosixPath(member.name)
            if (not name.parts or name.is_absolute() or name.parts[0] not in ('local', 'nas')
                    or '..' in name.parts or member.name != str(name)):
                raise ValueError('archive contains unsafe or duplicate member')
            kind = member_kind(member)
            parent = str(name.parent)
            if parent != '.':
                row = index.execute('SELECT kind FROM members WHERE name = ?', (parent,)).fetchone()
                if row != ('directory',):
                    raise ValueError('archive contains unsafe member path')
            elif kind != 'directory':
                raise ValueError('archive contains unsafe member path')
            if kind == 'hardlink':
                target = PurePosixPath(member.linkname)
                if (not target.parts or target.is_absolute() or '..' in target.parts
                        or member.linkname != str(target) or target.parts[0] != name.parts[0]
                        or index.execute('SELECT kind FROM members WHERE name = ?',
                                         (str(target),)).fetchone() != ('file',)):
                    raise ValueError('archive contains unsafe hardlink')
            try:
                index.execute('INSERT INTO members VALUES (?, ?, ?, ?, ?, 0)',
                              (member.name, kind, member.linkname, member.size, member.mode))
            except sqlite3.IntegrityError as error:
                raise ValueError('archive contains unsafe or duplicate member') from error
    if any(index.execute('SELECT kind FROM members WHERE name = ?', (root,)).fetchone()
           != ('directory',) for root in ('local', 'nas')):
        raise ValueError('archive is missing a retained root')
    index.commit()


def unverified_link_path(index, roots, source, target):
    """Find path components that an archive cannot prove safe to traverse."""
    raw = target if target.startswith('/') else posixpath.join(posixpath.dirname(source), target)
    parts = [part for part in raw.split('/') if part not in ('', '.')]
    walked = []
    entered_root = False
    for position, part in enumerate(parts):
        if part == '..':
            if walked:
                walked.pop()
        else:
            walked.append(part)
        prefix = '/' + '/'.join(walked)
        match = next(((label, root) for label, root in roots.items()
                      if prefix == root or prefix.startswith(root + '/')), None)
        if match:
            entered_root = True
            label, root = match
            if prefix != root:
                member = label + '/' + prefix[len(root):].lstrip('/')
                row = index.execute('SELECT kind FROM members WHERE name = ?',
                                    (member,)).fetchone()
                if row is None:
                    return 'missing-in-archive'
                if position < len(parts) - 1:
                    if row[0] == 'symlink':
                        return 'link-chain'
                    if row[0] != 'directory':
                        return 'missing-in-archive'
        elif entered_root or not any(root.startswith(prefix.rstrip('/') + '/')
                                     for root in roots.values()):
            return 'external'
    return None


def classify_links(index, config):
    """Describe link dependencies without dereferencing private source paths."""
    roots = {label: posixpath.normpath(config[key]) for label, key in
             (('local', 'localRoot'), ('nas', 'nasRoot'))}
    for name, target in index.execute('SELECT name, link FROM members '
                                      "WHERE kind = 'symlink' ORDER BY name"):
        label, _, relative = name.partition('/')
        source = posixpath.join(roots[label], relative)
        resolved = posixpath.normpath(target if target.startswith('/') else
                                      posixpath.join(posixpath.dirname(source), target))
        entry = {'member': name, 'target': target, 'lexicalPath': resolved,
                 'absolute': target.startswith('/')}
        issue = unverified_link_path(index, roots, source, target)
        if issue:
            entry['class'] = issue
            yield entry
            continue
        for target_label, root in roots.items():
            if resolved == root or resolved.startswith(root + '/'):
                suffix = resolved[len(root):].lstrip('/')
                member = target_label + ('/' + suffix if suffix else '')
                row = index.execute('SELECT kind FROM members WHERE name = ?',
                                    (member,)).fetchone()
                entry['targetMember'] = member
                entry['class'] = ('missing-in-archive' if row is None else
                                  'link-chain' if row[0] == 'symlink' else 'contained')
                break
        else:
            entry['class'] = 'external'
        yield entry


def write_link_report(path, index, config, archive_sha):
    private_dir(path.parent, config['nasUid'])
    with path.open('x', encoding='utf-8') as output:
        os.fchmod(output.fileno(), 0o600)
        output.write('{"archiveSha256":' + json.dumps(archive_sha) + ',"format":1,"links":[')
        count = 0
        for entry in classify_links(index, config):
            if count:
                output.write(',')
            json.dump(entry, output, sort_keys=True)
            count += 1
        output.write(']}\n')
        output.flush()
        os.fsync(output.fileno())
    return count


def verified_restore_destination(destination, bundle, config):
    destination = Path(destination)
    if not destination.is_absolute() or destination.exists() or destination.is_symlink():
        raise ValueError('isolated restore destination must be new and absolute')
    parent = private_dir(destination.parent, config['nasUid'])
    destination = parent / destination.name
    sources = [Path(config[key]).resolve() for key in
               ('localRoot', 'nasRoot', 'stateMount', 'agentMount')]
    if any(destination == source or destination.is_relative_to(source)
           or source.is_relative_to(destination) for source in sources):
        raise ValueError('isolated restore destination overlaps retained source')
    bundle_parent = private_dir(bundle.parent, config['nasUid'])
    if destination == bundle_parent or destination.is_relative_to(bundle_parent):
        raise ValueError('isolated restore destination overlaps downloaded archive')
    return destination


def verify_bundle(bundle, expected, config, expected_roots, restore_at=None,
                  expected_databases=None):
    private_file(bundle, config['nasUid'])
    if digest(bundle) != expected:
        raise ValueError('archive checksum mismatch')
    if restore_at is not None:
        restore_at = verified_restore_destination(restore_at, bundle, config)
    with (tempfile.TemporaryDirectory(prefix='oce-legacy-restore-',
                                      dir=private_dir(bundle.parent, config['nasUid'])) as scratch,
          tempfile.TemporaryDirectory(prefix='restore-index-', dir=private_dir(
              Path(config['scratchRoot']))) as index_dir):
        index_path = Path(index_dir) / 'members.sqlite'
        with sqlite_phase('member-index'), closing(sqlite3.connect(index_path)) as index:
            index_path.chmod(0o600)
            index.execute('PRAGMA journal_mode = OFF')
            index.execute('PRAGMA cache_size = -1024')
            index.execute('CREATE TABLE members (name TEXT PRIMARY KEY, kind TEXT NOT NULL, '
                          'link TEXT NOT NULL, size INTEGER NOT NULL, mode INTEGER NOT NULL, '
                          'extracted INTEGER NOT NULL) WITHOUT ROWID')
            index_bundle(bundle, index)
            with tarfile.open(bundle, 'r|gz') as tar:
                for member in tar:
                    tar.members.clear()
                    kind = member_kind(member)
                    row = index.execute('SELECT kind, link, size, mode, extracted FROM members '
                                        'WHERE name = ?', (member.name,)).fetchone()
                    if row != (kind, member.linkname, member.size, member.mode, 0):
                        raise ValueError('archive changed during restore')
                    index.execute('UPDATE members SET extracted = 1 WHERE name = ?',
                                  (member.name,))
                    if kind == 'symlink':
                        continue
                    if kind == 'hardlink':
                        os.link(Path(scratch) / member.linkname, Path(scratch) / member.name)
                    else:
                        # Headers and parent kinds were checked before extraction; links are separate.
                        tar.extract(member, path=scratch, set_attrs=False)
                        if kind == 'file':
                            (Path(scratch) / member.name).chmod(member.mode & 0o777)
            if index.execute('SELECT 1 FROM members WHERE extracted = 0 LIMIT 1').fetchone():
                raise ValueError('archive changed during restore')
            for name, target in index.execute('SELECT name, link FROM members '
                                              "WHERE kind = 'symlink' ORDER BY name"):
                path = Path(scratch) / name
                parent = path.parent
                while parent != Path(scratch):
                    if parent.is_symlink() or not parent.is_dir():
                        raise ValueError('archive symlink has unsafe parent')
                    parent = parent.parent
                if path.is_symlink() or path.exists():
                    raise ValueError('archive symlink replaces restored data')
                os.symlink(target, path)
                if not stat.S_ISLNK(path.lstat().st_mode) or os.readlink(path) != target:
                    raise ValueError('archive symlink differs from source metadata')
            for name, mode in index.execute("SELECT name, mode FROM members WHERE kind = 'directory' "
                                            'ORDER BY length(name) DESC'):
                (Path(scratch) / name).chmod(mode & 0o777)
            link_count = (write_link_report(Path(scratch) / 'link-classification.json',
                                            index, config, expected)
                          if restore_at is not None else None)
        local, nas = Path(scratch) / 'local', Path(scratch) / 'nas'
        for label in ('local', 'nas'):
            if tree(Path(scratch) / label)['contentSha256'] != expected_roots[label]['tree'].get('contentSha256'):
                raise ValueError('archive content differs from stopped source')
        with sqlite_phase('restored-database'):
            for relative in config['requiredLocal']:
                verify_read_only_database(local / relative, config, config['nasUid'])
        for relative in config['requiredNas']:
            item = nas / relative
            if (item.is_symlink() or not item.is_dir()
                    or not any(item.iterdir())):
                raise ValueError('archive restore omitted required NAS state')
        restored = {name: digest(local / name) for name in config['requiredLocal']}
        if expected_databases is not None and restored != expected_databases:
            raise ValueError('restored database differs from archive receipt')
        if restore_at is not None:
            restore_at.mkdir(mode=0o700)
            os.rename(scratch, restore_at / 'tree')
            write_private(restore_at / 'completed.json',
                          {'format': 1, 'archiveSha256': expected,
                           'restoredDatabases': restored, 'linkCount': link_count},
                          config['nasUid'])
        return restored


def archive(config, status_path, baseline_path, observed_path, destination):
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        raise ValueError('archive runs only in the protected workflow')
    status = json.loads(private_file(status_path).read_text())
    baseline = json.loads(private_file(baseline_path, config['nasUid']).read_text())
    observed = json.loads(private_file(observed_path).read_text())
    if observed.get('format') != 1 or observed.get('requiredNas') != config['requiredNas']:
        raise ValueError('legacy inventory is incomplete or mismatched')
    stopped(status, config, observed, baseline)
    destination = private_dir(destination, config['nasUid'])
    if any(destination.is_relative_to(root.resolve()) for root in roots(config)):
        raise ValueError('archive destination cannot share a source root')
    scratch = Path(tempfile.mkdtemp(prefix='.partial-oce-legacy-', dir=destination))
    bundle = scratch / 'legacy.tar.gz'
    with tempfile.TemporaryDirectory(prefix='tar-inodes-', dir=private_dir(
            Path(config['scratchRoot']))) as index_dir:
        index_path = Path(index_dir) / 'inodes.sqlite'
        with sqlite_phase('writer-index'), closing(sqlite3.connect(index_path)) as index:
            index_path.chmod(0o600)
            index.execute('PRAGMA journal_mode = OFF')
            index.execute('PRAGMA cache_size = -1024')
            with bundle.open('xb') as output:
                with gzip.GzipFile(fileobj=output, mode='wb', mtime=0, filename='') as compressed:
                    with tarfile.open(fileobj=compressed, mode='w', dereference=False) as tar:
                        tar.inodes = DiskInodes(index)
                        local, nas = roots(config)
                        add_tree(tar, local, 'local')
                        add_tree(tar, nas, 'nas')
            del tar  # Release the writer before independent restore.
    bundle.chmod(0o600)
    restored = verify_bundle(bundle, digest(bundle), config, observed['roots'])
    if restored != {name: item['sha256'] for name, item in observed['databases'].items()}:
        raise ValueError('restored database differs from stopped source')
    if inventory(config) != {key: value for key, value in observed.items()
                             if key not in ('kubernetes', 'rootIdentity')}:
        raise ValueError('legacy source changed during archive')
    receipt = {'format': 1, 'inventory': observed, 'sha256': digest(bundle),
               'restoredDatabases': restored}
    completed = destination / ('legacy-' + receipt['sha256'])
    if completed.exists():
        existing = completed / 'receipt.json'
        if verify_archive(config, existing) != receipt:
            raise ValueError('existing archive with this identity differs')
        shutil.rmtree(scratch)
        return existing
    write_private(scratch / 'receipt.json', receipt, config['nasUid'])
    os.rename(scratch, completed)
    return completed / 'receipt.json'


def verify_archive(config, receipt_path, restore_at=None):
    receipt_path = private_file(receipt_path, config['nasUid'])
    record = json.loads(receipt_path.read_text())
    identity = record.get('inventory', {})
    if (record.get('format') != 1
            or identity.get('node') != config['node']
            or identity.get('requiredNas') != config['requiredNas']
            or set(identity.get('databases', {})) != set(config['requiredLocal'])
            or identity.get('claims') != {name: config[name] for name in (
                'localClaim', 'stateClaim', 'agentClaim', 'nasClaim')}):
        raise ValueError('archive receipt does not match the committed recovery contract')
    database_hashes = {name: item['sha256'] for name, item in identity['databases'].items()}
    if record['restoredDatabases'] != database_hashes:
        raise ValueError('archive receipt database hashes disagree')
    restored = verify_bundle(receipt_path.parent / 'legacy.tar.gz', record['sha256'], config,
                             identity['roots'], restore_at, database_hashes)
    if restored != database_hashes:
        raise ValueError('archive restore differs from receipt')
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('inventory', 'archive', 'verify-archive',
                                              'prepare-restore'))
    parser.add_argument('--config', required=True, type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--status', type=Path)
    parser.add_argument('--baseline', type=Path)
    parser.add_argument('--observed', type=Path)
    parser.add_argument('--destination', type=Path)
    parser.add_argument('--receipt', type=Path)
    args = parser.parse_args()
    stop = threading.Event()
    heartbeat = threading.Thread(target=keepalive, args=(stop,), daemon=True)
    heartbeat.start()
    try:
        config = config_at(args.config)
        if args.operation == 'inventory' and args.output and args.status:
            status = json.loads(private_file(args.status).read_text())
            observed = inventory(config, status)
            observed['rootIdentity'] = {name: {key: item[key] for key in ('device', 'inode', 'uid')}
                                        for name, item in observed['roots'].items()}
            write_private(args.output, observed)
        elif args.operation == 'archive' and args.status and args.baseline and args.observed and args.destination:
            receipt = archive(config, args.status, args.baseline, args.observed, args.destination)
            if args.output:
                write_private(args.output, {'receipt': str(receipt)})
            print('Verified private legacy archive')
        elif args.operation == 'verify-archive' and args.receipt:
            verify_archive(config, args.receipt)
            print('Verified independent legacy restore')
        elif args.operation == 'prepare-restore' and args.receipt and args.destination:
            if os.environ.get('GITHUB_ACTIONS') != 'true':
                raise ValueError('isolated restore preparation runs only in the protected workflow')
            verify_archive(config, args.receipt, args.destination)
            print('Prepared private isolated legacy restore; gateway boot remains unverified')
        else:
            parser.error('operation-specific private output, status, destination, or receipt required')
        return 0
    except (OSError, ValueError, RuntimeError, KeyError, sqlite3.Error, tarfile.TarError) as error:
        detail = ''
        if isinstance(error, sqlite3.Error):
            code = getattr(error, 'sqlite_errorname', None)
            if not isinstance(code, str) or not re.fullmatch(r'SQLITE_[A-Z0-9_]+', code):
                code = 'UNKNOWN'
            phase = getattr(error, 'retirement_phase', args.operation)
            if phase not in ('member-index', 'restored-database', 'writer-index'):
                phase = args.operation
            detail = f' phase={phase} sqlite_errorname={code}'
        print(f'Legacy retirement refused: {type(error).__name__}{detail}', file=sys.stderr)
        return 1
    finally:
        stop.set()
        heartbeat.join()


if __name__ == '__main__':
    sys.exit(main())

"""Exercise the recovery path boundary without Deluge or libtorrent installed."""
import importlib.util
import io
import json
import os
import pickle
import stat
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[2] / 'clusters/homelab/apps/deluge/recover-torrent-catalog.py'
SPEC = importlib.util.spec_from_file_location('catalog_recovery', SCRIPT)
RECOVERY = importlib.util.module_from_spec(SPEC)
with patch.dict(sys.modules, {
    'libtorrent': SimpleNamespace(), 'deluge': SimpleNamespace(),
    'deluge.core': SimpleNamespace(),
    'deluge.core.torrentmanager': SimpleNamespace(TorrentManagerState=object, TorrentState=object),
}):
    SPEC.loader.exec_module(RECOVERY)


class PathTests(unittest.TestCase):
    def test_download_roots_and_nested_paths(self):
        for path in ('/downloads', '/downloads/complete/series', '/downloads/series name'):
            self.assertEqual(RECOVERY.validated_download_path(path.encode()), path)

    def test_parent_traversal_and_outside_paths_are_rejected(self):
        for path in ('/downloads/../../config', '/downloads/a/../b', '/downloads/..',
                     '/downloads-other/file', '/config', 'downloads/file', ''):
            with self.subTest(path=path), self.assertRaises(ValueError):
                RECOVERY.validated_download_path(path.encode())


class ResumeTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.current = self.root / 'torrents.fastresume'
        for name, value in (('FASTRESUME', self.current), ('ARCHIVE_DIR', self.root),
                            ('decode_resume_data', json.loads)):
            patcher = patch.object(RECOVERY, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def archive(self, name, data, modified):
        path = self.root / name
        with tarfile.open(path, 'w:xz') as archive:
            member = tarfile.TarInfo('state/torrents.fastresume')
            member.size = len(data)
            archive.addfile(member, io.BytesIO(data))
        os.utime(path, (modified, modified))
        return path

    def test_complete_current_source_never_opens_archives(self):
        data = b'{"abc": "resume"}'
        self.current.write_bytes(data)
        self.archive('old.tar.xz', b'invalid', 1)
        with patch.object(RECOVERY.tarfile, 'open', side_effect=AssertionError('archive opened')):
            self.assertEqual(RECOVERY.load_complete_resume_data({'abc'}), ({'abc': 'resume'}, data))

    def test_truncated_newest_archive_falls_back_to_complete_older_source(self):
        data = b'{"abc": "resume"}'
        self.current.write_bytes(b'invalid')
        self.archive('older.tar.xz', data, 1)
        newer = json.dumps({'abc': bytes(range(256)).hex()}).encode()
        newest = self.archive('newest.tar.xz', newer, 2)
        with newest.open('r+b') as stream:
            stream.truncate(newest.stat().st_size // 2)
        os.utime(newest, (2, 2))
        self.assertEqual(RECOVERY.load_complete_resume_data({'abc'}), ({'abc': 'resume'}, data))

    def test_incomplete_sources_fail_without_changing_current_data(self):
        data = b'{"other": "resume"}'
        self.current.write_bytes(data)
        self.archive('old.tar.xz', b'invalid', 1)
        with self.assertRaisesRegex(ValueError, 'refusing partial recovery'):
            RECOVERY.load_complete_resume_data({'abc'})
        self.assertEqual(self.current.read_bytes(), data)


class TorrentState:
    pass


class TorrentManagerState:
    pass


TorrentState.__module__ = TorrentManagerState.__module__ = 'deluge.core.torrentmanager'


class PortableWriterTests(unittest.TestCase):
    torrent_id = '1234567890abcdef1234567890abcdef12345678'
    different_id = 'a' * 40

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.catalog = self.root / 'torrents.state'
        self.fastresume = self.root / 'torrents.fastresume'
        self.metadata = self.root / (self.torrent_id + '.torrent')
        self.metadata.write_bytes(b'metadata')
        self.decoded = {b'metadata': self.torrent_id}
        self.catalog.write_bytes(self.catalog_bytes([self.torrent_id]))
        self.fastresume.write_bytes(self.resume_bytes())
        for name, value in (
            ('STATE_DIR', self.root), ('CATALOG', self.catalog), ('FASTRESUME', self.fastresume),
            ('TorrentManagerState', TorrentManagerState), ('TorrentState', TorrentState),
            ('lt', SimpleNamespace(bdecode=self.decoded.get, bencode=self.encode,
                                   torrent_info=lambda metadata: SimpleNamespace(info_hash=lambda: metadata))),
        ):
            patcher = patch.object(RECOVERY, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def catalog_bytes(self, ids, *, path="/downloads"):
        state = TorrentManagerState()
        state.torrents = []
        for torrent_id in ids:
            torrent = TorrentState()
            torrent.torrent_id = torrent_id
            torrent.save_path = path
            state.torrents.append(torrent)
        with patch.dict(sys.modules, {
            'deluge': SimpleNamespace(), 'deluge.core': SimpleNamespace(),
            'deluge.core.torrentmanager': SimpleNamespace(
                TorrentManagerState=TorrentManagerState, TorrentState=TorrentState),
        }):
            return pickle.dumps(state, protocol=2)

    def encode(self, value):
        return next(key for key, known in self.decoded.items() if known == value)

    def resume_bytes(self, *, index=None, embedded=None, path=b'/downloads/complete'):
        index = index or self.torrent_id
        embedded = embedded or self.torrent_id
        self.decoded[b'resume-index'] = {index.encode('ascii'): b'resume-entry'}
        self.decoded[b'resume-entry'] = {b'info-hash': bytes.fromhex(embedded), b'save_path': path}
        return b'resume-index'

    def interrupt(self, primary):
        mode = 0o640
        primary.chmod(mode)
        backup = primary.rename(primary.with_suffix(primary.suffix + '.bak'))
        interrupted = primary.with_suffix(primary.suffix + '.tmp')
        interrupted.write_bytes(b'partial; do not decode')
        interrupted.chmod(0o600)
        return backup, interrupted

    def evidence(self):
        return sorted(self.root.glob('.rename-recovery-*'))

    def assert_no_publication(self, primary):
        self.assertFalse(primary.exists())
        self.assertEqual(self.evidence(), [])

    def test_healthy_config_performs_no_writes(self):
        original = {path.name: (path.stat().st_ino, path.stat().st_mtime_ns, path.read_bytes())
                    for path in self.root.iterdir()}
        RECOVERY.recover_portable_writer()
        self.assertEqual(original, {path.name: (path.stat().st_ino, path.stat().st_mtime_ns, path.read_bytes())
                                    for path in self.root.iterdir()})

    def test_recovers_each_primary_and_keeps_independent_evidence(self):
        for primary in (self.catalog, self.fastresume):
            with self.subTest(primary=primary.name):
                backup, interrupted = self.interrupt(primary)
                previous = set(self.evidence())
                RECOVERY.recover_portable_writer()
                evidence, = set(self.evidence()) - previous
                original = backup.read_bytes()
                self.assertEqual(primary.read_bytes(), original)
                self.assertEqual(stat.S_IMODE(primary.stat().st_mode), 0o640)
                self.assertEqual((evidence / backup.name).read_bytes(), original)
                self.assertEqual((evidence / interrupted.name).read_bytes(), interrupted.read_bytes())
                self.assertEqual(stat.S_IMODE((evidence / interrupted.name).stat().st_mode), 0o600)
                primary.write_bytes(b'changed by subsequent save')
                self.assertEqual((evidence / backup.name).read_bytes(), original)
                primary.write_bytes(original)

    def test_rejects_invalid_catalog_structure_and_ids(self):
        backup, _ = self.interrupt(self.catalog)
        for payload in (
            self.catalog_bytes([self.different_id]),
            self.catalog_bytes([self.torrent_id, self.torrent_id]),
            self.catalog_bytes([self.torrent_id]) + b'trailing data',
        ):
            with self.subTest(payload=payload), self.assertRaisesRegex(ValueError, 'catalog'):
                backup.write_bytes(payload)
                RECOVERY.recover_portable_writer()
            self.assert_no_publication(self.catalog)
        backup.write_bytes(self.catalog_bytes([self.torrent_id], path="/config"))
        with self.assertRaisesRegex(ValueError, "outside /downloads"):
            RECOVERY.recover_portable_writer()
        self.assert_no_publication(self.catalog)
        backup.write_bytes(pickle.dumps(object(), protocol=2))
        with self.assertRaisesRegex(pickle.UnpicklingError, 'unexpected object type'):
            RECOVERY.recover_portable_writer()
        self.assert_no_publication(self.catalog)

    def test_rejects_bad_resume_index_inner_id_and_path(self):
        backup, _ = self.interrupt(self.fastresume)
        for arguments in ({'index': self.different_id}, {'embedded': self.different_id}, {'path': b'/config'}):
            with self.subTest(arguments=arguments), self.assertRaisesRegex(ValueError, 'resume data|fast-resume'):
                backup.write_bytes(self.resume_bytes(**arguments))
                RECOVERY.recover_portable_writer()
            self.assert_no_publication(self.fastresume)

    def test_no_promotion_without_exact_regular_interrupted_file(self):
        _, interrupted = self.interrupt(self.catalog)
        interrupted.unlink()
        with self.assertRaisesRegex(ValueError, 'without interrupted-save evidence'):
            RECOVERY.recover_portable_writer()
        self.assert_no_publication(self.catalog)
        interrupted.symlink_to(self.fastresume)
        with self.assertRaisesRegex(ValueError, 'not a regular file'):
            RECOVERY.recover_portable_writer()
        self.assert_no_publication(self.catalog)

    def test_rejects_symlinked_backup_and_metadata(self):
        backup, _ = self.interrupt(self.catalog)
        real_backup = backup.rename(self.root / 'real-backup')
        backup.symlink_to(real_backup)
        with self.assertRaisesRegex(ValueError, 'not a regular file'):
            RECOVERY.recover_portable_writer()
        self.assert_no_publication(self.catalog)
        backup.unlink()
        real_backup.rename(backup)
        self.metadata.unlink()
        self.metadata.symlink_to(backup)
        with self.assertRaises(OSError):
            RECOVERY.recover_portable_writer()
        self.assert_no_publication(self.catalog)

    def test_bad_present_primary_cannot_be_replaced(self):
        self.catalog.write_bytes(b'corrupt')
        self.catalog.with_suffix('.state.bak').write_bytes(self.catalog_bytes([self.torrent_id]))
        self.catalog.with_suffix('.state.tmp').write_bytes(b'interrupted')
        with self.assertRaises(pickle.UnpicklingError):
            RECOVERY.recover_portable_writer()
        self.assertEqual(self.catalog.read_bytes(), b'corrupt')
        self.assertEqual(self.evidence(), [])

    def test_interrupted_promotion_never_overwrites_or_reuses_stale_temp(self):
        backup, interrupted = self.interrupt(self.catalog)
        stale = self.root / '.torrents.state.recovery.tmp'
        stale.symlink_to(backup)
        real_link = os.link

        def competing_publication(staged, primary, **kwargs):
            Path(primary).write_bytes(b'appeared during recovery')
            real_link(staged, primary, **kwargs)

        with patch.object(RECOVERY.os, 'link', side_effect=competing_publication):
            with self.assertRaises(FileExistsError):
                RECOVERY.recover_portable_writer()
        self.assertEqual(self.catalog.read_bytes(), b'appeared during recovery')
        self.assertEqual(interrupted.read_bytes(), b'partial; do not decode')
        self.assertEqual(backup.read_bytes(), self.catalog_bytes([self.torrent_id]))
        self.assertTrue(stale.is_symlink())
        self.assertEqual(len(self.evidence()), 1)

    def test_can_retry_after_only_one_primary_was_published(self):
        self.interrupt(self.catalog)
        self.interrupt(self.fastresume)
        real_link = os.link

        def interrupted_publication(staged, primary, **kwargs):
            if Path(primary) == self.fastresume:
                raise OSError('simulated interruption')
            real_link(staged, primary, **kwargs)

        with patch.object(RECOVERY.os, 'link', side_effect=interrupted_publication):
            with self.assertRaisesRegex(OSError, 'simulated interruption'):
                RECOVERY.recover_portable_writer()
        original_inode = self.catalog.stat().st_ino
        self.assertFalse(self.fastresume.exists())
        RECOVERY.recover_portable_writer()
        self.assertEqual(self.catalog.stat().st_ino, original_inode)
        self.assertEqual(self.fastresume.read_bytes(), self.resume_bytes())


if __name__ == '__main__':
    unittest.main()

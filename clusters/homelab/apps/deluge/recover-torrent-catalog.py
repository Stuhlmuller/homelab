#!/usr/bin/env python3
"""Recover Deluge's torrent catalog from intact metadata and fast-resume data."""

import datetime
import io
import lzma
import os
import pickle
import re
import shutil
import stat
import sys
import tarfile
import tempfile
from pathlib import Path, PurePosixPath

import libtorrent as lt
from deluge.core.torrentmanager import TorrentManagerState, TorrentState


STATE_DIR = Path(os.environ.get("DELUGE_STATE_DIR", "/config/state"))
ARCHIVE_DIR = Path(os.environ.get("DELUGE_ARCHIVE_DIR", "/config/archive"))
CATALOG = STATE_DIR / "torrents.state"
CATALOG_BACKUP = STATE_DIR / "torrents.state.bak"
FASTRESUME = STATE_DIR / "torrents.fastresume"


def read_catalog(path):
    with path.open("rb") as state_file:
        state = pickle.load(state_file)
    torrents = list(state.torrents)
    torrent_ids = [torrent.torrent_id for torrent in torrents]
    if len(torrent_ids) != len(set(torrent_ids)):
        raise ValueError(f"{path} contains duplicate torrent IDs")
    metadata_ids = {torrent_file.stem for torrent_file in STATE_DIR.glob("*.torrent")}
    if set(torrent_ids) != metadata_ids:
        raise ValueError(
            f"{path} has {len(torrent_ids)} entries for "
            f"{len(metadata_ids)} torrent metadata files"
        )
    return state


def inspect_catalog(path):
    if not path.is_file():
        return None
    try:
        return read_catalog(path)
    except Exception as error:
        print(f"Torrent catalog {path} is invalid: {error}")
        return None


def atomic_write(source, destination):
    temporary = destination.with_name(f".{destination.name}.recovery.tmp")
    with temporary.open("wb") as output:
        if isinstance(source, Path):
            with source.open("rb") as input_file:
                shutil.copyfileobj(input_file, output)
        elif isinstance(source, bytes):
            output.write(source)
        else:
            pickle.dump(source, output, protocol=2)
        output.flush()
        os.fsync(output.fileno())
    os.replace(temporary, destination)
    directory = os.open(str(destination.parent), os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def archive_catalogs():
    timestamp = datetime.datetime.now(datetime.timezone.utc).strftime(
        "%Y%m%dT%H%M%SZ"
    )
    archive = ARCHIVE_DIR / f"torrent-catalog-recovery-{timestamp}"
    archive.mkdir(parents=True, exist_ok=True)
    for path in (CATALOG, CATALOG_BACKUP, FASTRESUME):
        if path.is_file():
            shutil.copy2(path, archive / path.name)
    print(f"Archived pre-recovery torrent catalogs at {archive}")


def decode_text(value, field):
    if isinstance(value, bytes):
        value = value.decode("utf-8")
    if not isinstance(value, str) or not value:
        raise ValueError(f"resume data has an invalid {field}")
    return value


def validated_download_path(value):
    path = PurePosixPath(decode_text(value, "save_path"))
    downloads = PurePosixPath("/downloads")
    if (not path.is_absolute() or '..' in path.parts
            or (path != downloads and downloads not in path.parents)):
        raise ValueError(f"resume data save_path is outside /downloads: {path}")
    return str(path)


def decode_resume_data(data):
    encoded_resume = lt.bdecode(data)
    if not isinstance(encoded_resume, dict):
        raise ValueError("torrents.fastresume is not a dictionary")

    return {
        key.decode("ascii") if isinstance(key, bytes) else str(key): value
        for key, value in encoded_resume.items()
    }


def resume_sources():
    if FASTRESUME.is_file():
        yield str(FASTRESUME), FASTRESUME.read_bytes()

    archives = sorted(
        ARCHIVE_DIR.glob("*.tar.xz"), key=lambda path: path.stat().st_mtime, reverse=True
    )
    for archive_path in archives:
        try:
            with tarfile.open(archive_path, "r:xz") as archive:
                member = next(
                    (
                        item
                        for item in archive.getmembers()
                        if Path(item.name).name == "torrents.fastresume"
                    ),
                    None,
                )
                if member is not None:
                    yield str(archive_path), archive.extractfile(member).read()
        except (OSError, EOFError, lzma.LZMAError, tarfile.TarError) as error:
            print(f"Skipping unreadable recovery archive {archive_path}: {error}")


def load_complete_resume_data(torrent_ids):
    for source, data in resume_sources():
        try:
            resume_by_id = decode_resume_data(data)
        except Exception as error:
            print(f"Skipping invalid fast-resume source {source}: {error}")
            continue
        if set(resume_by_id) == torrent_ids:
            print(f"Using complete fast-resume data from {source}")
            return resume_by_id, data

    raise ValueError(
        "torrent metadata has no complete fast-resume source; refusing partial recovery"
    )


def rebuild_catalog(torrent_files):
    torrent_ids = {path.stem for path in torrent_files}
    resume_by_id, resume_data = load_complete_resume_data(torrent_ids)

    recovered = []
    for queue, torrent_file in enumerate(torrent_files):
        torrent_id = torrent_file.stem
        metadata = lt.torrent_info(lt.bdecode(torrent_file.read_bytes()))
        if str(metadata.info_hash()) != torrent_id:
            raise ValueError(f"{torrent_file} does not match its info hash")

        resume = lt.bdecode(resume_by_id[torrent_id])
        resume_hash = resume.get(b"info-hash")
        if not isinstance(resume_hash, bytes) or resume_hash.hex() != torrent_id:
            raise ValueError(f"fast-resume data does not match {torrent_file}")

        recovered.append(
            TorrentState(
                torrent_id=torrent_id,
                filename=torrent_file.name,
                paused=bool(resume.get(b"paused", 0)),
                save_path=validated_download_path(resume.get(b"save_path")),
                sequential_download=bool(resume.get(b"sequential_download", 0)),
                file_priorities=[
                    int(priority) for priority in resume.get(b"file_priority", [])
                ],
                queue=queue,
                auto_managed=bool(resume.get(b"auto_managed", 1)),
                is_finished=bool(resume.get(b"completed_time", 0)),
                super_seeding=bool(resume.get(b"super_seeding", 0)),
            )
        )

    state = TorrentManagerState()
    state.torrents = recovered
    return state, resume_data



class PortableCatalogUnpickler(pickle.Unpickler):
    def find_class(self, module, name):
        if module == "deluge.core.torrentmanager":
            if name == "TorrentManagerState":
                return TorrentManagerState
            if name == "TorrentState":
                return TorrentState
        raise pickle.UnpicklingError("unexpected object type in portable torrent catalog")


def read_regular(path, *, allow_empty=False):
    fd = os.open(str(path), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as source:
        info = os.fstat(source.fileno())
        if not stat.S_ISREG(info.st_mode) or (not allow_empty and info.st_size == 0):
            raise ValueError("{} is not a complete regular file".format(path.name))
        return source.read(), info


def is_regular_if_present(path):
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        return False
    if not stat.S_ISREG(mode):
        raise ValueError("{} is not a regular file".format(path.name))
    return True


def validate_portable_state(catalog, fastresume, torrent_ids):
    serialized = io.BytesIO(catalog)
    state = PortableCatalogUnpickler(serialized).load()
    if (type(state) is not TorrentManagerState or type(state.torrents) is not list
            or serialized.read(1)):
        raise ValueError("invalid portable torrent catalog")
    ids = []
    for torrent in state.torrents:
        if (type(torrent) is not TorrentState or not isinstance(torrent.torrent_id, str)
                or torrent.torrent_id not in torrent_ids):
            raise ValueError("invalid portable torrent catalog entry")
        validated_download_path(torrent.save_path)
        ids.append(torrent.torrent_id)
    if len(ids) != len(torrent_ids) or set(ids) != torrent_ids:
        raise ValueError("portable torrent catalog does not match the torrent metadata")

    resume = lt.bdecode(fastresume)
    if (not isinstance(resume, dict) or lt.bencode(resume) != fastresume
            or set(resume) != {torrent_id.encode("ascii") for torrent_id in torrent_ids}):
        raise ValueError("portable fast-resume index does not match the torrent metadata")
    for key, value in resume.items():
        if not isinstance(value, bytes):
            raise ValueError("invalid portable fast-resume entry")
        entry = lt.bdecode(value)
        if (not isinstance(entry, dict) or lt.bencode(entry) != value
                or entry.get(b"info-hash") != bytes.fromhex(key.decode("ascii"))):
            raise ValueError("portable fast-resume entry has an invalid info hash")
        validated_download_path(entry.get(b"save_path"))


def sync_directory(directory):
    fd = os.open(str(directory), os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_snapshot(path, snapshot):
    contents, original = snapshot
    with path.open("xb") as output:
        staged = os.fstat(output.fileno())
        if (staged.st_uid, staged.st_gid) != (original.st_uid, original.st_gid):
            raise ValueError("cannot preserve Deluge state file ownership")
        output.write(contents)
        os.fchmod(output.fileno(), stat.S_IMODE(original.st_mode))
        output.flush()
        os.fsync(output.fileno())


def recover_portable_writer():
    if STATE_DIR.is_symlink() or not STATE_DIR.is_dir():
        raise ValueError("unsafe portable Deluge state directory")

    torrent_ids = set()
    for path in sorted(STATE_DIR.glob("*.torrent")):
        metadata, _ = read_regular(path)
        if (not re.fullmatch(r"[0-9a-f]{40}", path.stem)
                or str(lt.torrent_info(lt.bdecode(metadata)).info_hash()) != path.stem):
            raise ValueError("torrent metadata does not match its filename")
        torrent_ids.add(path.stem)

    selected = []
    recoveries = []
    for primary in (CATALOG, FASTRESUME):
        primary_present = is_regular_if_present(primary)
        backup = primary.with_suffix(primary.suffix + ".bak")
        interrupted = primary.with_suffix(primary.suffix + ".tmp")
        backup_present = is_regular_if_present(backup)
        interrupted_present = is_regular_if_present(interrupted)
        if primary_present:
            selected.append(read_regular(primary)[0])
            continue
        if not backup_present or not interrupted_present:
            raise ValueError("missing Deluge primary without interrupted-save evidence")
        snapshot = read_regular(backup)
        selected.append(snapshot[0])
        recoveries.append((primary, backup.name, snapshot, interrupted.name,
                           read_regular(interrupted, allow_empty=True)))

    validate_portable_state(*selected, torrent_ids)
    if not recoveries:
        return

    # Deluge can overwrite its package .bak and .tmp on the next save. Preserve
    # independent copies and stage each new primary before publishing any.
    evidence = Path(tempfile.mkdtemp(prefix=".rename-recovery-", dir=str(STATE_DIR)))
    for primary, backup_name, snapshot, interrupted_name, pending in recoveries:
        write_snapshot(evidence / backup_name, snapshot)
        write_snapshot(evidence / interrupted_name, pending)
        write_snapshot(evidence / (primary.name + ".publish"), snapshot)
    sync_directory(evidence)
    sync_directory(STATE_DIR)

    for primary, _, _, _, _ in recoveries:
        # A hard link is atomic and fails if a primary appeared. No fixed
        # staging pathname is reopened, and no existing file is replaced.
        staged = evidence / (primary.name + ".publish")
        os.link(str(staged), str(primary), follow_symlinks=False)
        sync_directory(STATE_DIR)
        staged.unlink()
        sync_directory(evidence)
        print("Restored {} from its verified interrupted-save backup".format(primary.name))

def main():
    current = inspect_catalog(CATALOG)
    if current is not None and current.torrents:
        print(f"Validated torrent catalog with {len(current.torrents)} entries")
        return

    torrent_files = sorted(STATE_DIR.glob("*.torrent"))
    if not torrent_files:
        if CATALOG.is_file() and current is None:
            raise ValueError("torrent catalog is invalid without recoverable metadata")
        print("No torrent metadata found; allowing Deluge to initialize its catalog")
        return

    backup = inspect_catalog(CATALOG_BACKUP)
    if backup is not None and backup.torrents:
        archive_catalogs()
        atomic_write(CATALOG_BACKUP, CATALOG)
        print(f"Restored torrent catalog backup with {len(backup.torrents)} entries")
        return

    rebuilt, resume_data = rebuild_catalog(torrent_files)
    archive_catalogs()
    atomic_write(resume_data, FASTRESUME)
    atomic_write(rebuilt, CATALOG)
    print(f"Rebuilt torrent catalog with {len(rebuilt.torrents)} entries")


if __name__ == "__main__":
    if sys.argv[1:] == ["--portable-writer"]:
        recover_portable_writer()
    elif len(sys.argv) == 1:
        main()
    else:
        raise SystemExit("unknown Deluge catalog recovery mode")

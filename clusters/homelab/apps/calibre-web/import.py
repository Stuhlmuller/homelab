"""Stage stable Shelfmark EPUBs for Calibre's importer without writing to Shelfmark."""

import hashlib
import os
import shutil
import time
from pathlib import Path
from tempfile import NamedTemporaryFile

SOURCE = Path("/shelfmark")
SPOOL = Path("/spool")
MARKERS = SPOOL / ".shelfmark-imported"
SCAN_SECONDS = 30


def scan(previous):
    observed = {}
    for path in SOURCE.rglob("*"):
        if path.suffix.lower() != ".epub" or path.is_symlink() or not path.is_file():
            continue

        try:
            stats = path.stat()
            relative = str(path.relative_to(SOURCE))
            signature = (stats.st_size, stats.st_mtime_ns)
            observed[relative] = signature
            if previous.get(relative) != signature:
                continue

            source_id = (relative, *signature)
            digest = hashlib.sha256(repr(source_id).encode()).hexdigest()[:24]
            marker = MARKERS / digest
            if marker.exists():
                continue

            # Publish a complete copy in one rename. Calibre may remove the staged
            # file as soon as it sees it, so the original remains on Shelfmark.
            destination = SPOOL / f"{digest}-{path.stem[:48]}.epub"
            with NamedTemporaryFile(dir=SPOOL, delete=False) as temporary:
                staged = Path(temporary.name)
            try:
                shutil.copyfile(path, staged)
                final_stats = path.stat()
                if (final_stats.st_size, final_stats.st_mtime_ns) != signature:
                    continue
                os.replace(staged, destination)
            finally:
                staged.unlink(missing_ok=True)
            marker.touch(exist_ok=True)
        except OSError:
            # Shelfmark can move a file while the scan is in progress. Retry on
            # subsequent scans and leave the source and existing library intact.
            continue
    return observed


def main():
    MARKERS.mkdir(exist_ok=True)
    previous = {}
    while True:
        previous = scan(previous)
        time.sleep(SCAN_SECONDS)


if __name__ == "__main__":
    main()

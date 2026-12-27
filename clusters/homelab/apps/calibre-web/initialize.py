"""Prepare the local volumes and replace the upstream first-login password."""

import os
import shutil
import sqlite3
from pathlib import Path

from werkzeug.security import generate_password_hash

data = Path("/data")
for name in ("config", "library", "spool", "spool/ingest"):
    directory = data / name
    directory.mkdir(exist_ok=True)

config = data / "config"
database = config / "app.db"
if not database.exists():
    password = Path("/credentials/password").read_text().strip()
    if len(password) < 32:
        raise SystemExit("Calibre-Web requires a generated administrator password")

    template = "/app/calibre-web-automated/empty_library/app.db"
    temporary = config / ".initial-app.db"
    shutil.copyfile(template, temporary)
    with sqlite3.connect(temporary) as connection:
        result = connection.execute(
            "UPDATE user SET password = ? WHERE name = 'admin'",
            (generate_password_hash(password),),
        )
        if result.rowcount != 1:
            raise RuntimeError("Expected one administrator in the upstream database")
        connection.execute(
            "UPDATE settings SET config_calibre_dir = ?, config_anonbrowse = 0",
            ("/calibre-library",),
        )
    temporary.chmod(0o600)
    os.replace(temporary, database)

# The importer and the image's web process share the spool.
for directory in (data / "spool", data / "spool/ingest"):
    os.chown(directory, 911, 911)

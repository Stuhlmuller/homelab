"""Initialize local data and guard the initial administrator login."""

import os
import shutil
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from werkzeug.security import check_password_hash, generate_password_hash

DEFAULT_PASSWORD = "admin123"
TEMPLATE = Path("/app/calibre-web-automated/empty_library/app.db")


def has_default_admin(connection):
    row = connection.execute(
        "SELECT password FROM user WHERE name = 'admin'"
    ).fetchone()
    return row is not None and check_password_hash(row[0], DEFAULT_PASSWORD)


def initialize_login(config):
    database = config / "app.db"
    fresh = not database.exists()
    candidate = config / ".initial-app.db" if fresh else database
    if fresh:
        shutil.copyfile(TEMPLATE, candidate)

    # SQLite may keep a journal until the connection closes. Close it before
    # publishing the initial database at the name used by the web process.
    with closing(sqlite3.connect(candidate)) as connection, connection:
        if fresh or has_default_admin(connection):
            password = Path("/credentials/password").read_text().strip()
            if len(password) < 32:
                raise SystemExit("Calibre-Web requires a generated administrator password")
            result = connection.execute(
                "UPDATE user SET password = ? WHERE name = 'admin'",
                (generate_password_hash(password),),
            )
            if result.rowcount != 1:
                raise RuntimeError("Expected one administrator in the upstream database")
        if fresh:
            connection.execute(
                "UPDATE settings SET config_calibre_dir = ?, config_anonbrowse = 0",
                ("/calibre-library",),
            )
        # Envoy verifies the issuer and client before setting the subject.
        # Give a newly seen subject download and browser-reading privileges.
        columns = {row[1] for row in connection.execute("PRAGMA table_info(settings)")}
        if "config_reverse_proxy_auto_create_users" not in columns:
            connection.execute(
                "ALTER TABLE settings ADD COLUMN "
                "config_reverse_proxy_auto_create_users BOOLEAN DEFAULT 0"
            )
        connection.execute(
            "UPDATE settings SET config_allow_reverse_proxy_header_login = 1, "
            "config_reverse_proxy_login_header_name = ?, "
            "config_reverse_proxy_auto_create_users = 1, config_default_role = ?",
            ("X-Calibre-Subject", 2 | 256),
        )
    if fresh:
        candidate.chmod(0o600)
        os.replace(candidate, database)



def prepare_storage():
    data = Path("/data")
    for name in ("config", "library", "spool", "spool/ingest"):
        (data / name).mkdir(exist_ok=True)
    for directory in (data / "spool", data / "spool/ingest"):
        os.chown(directory, 911, 911)


def check():
    # Use exactly the mount the web process will use. A missing database
    # must fail here so the stock entrypoint cannot create a default login.
    with closing(sqlite3.connect("file:/config/app.db?mode=ro", uri=True)) as connection:
        if has_default_admin(connection):
            raise SystemExit("Calibre-Web cannot start with the upstream default login")


if __name__ == "__main__":
    if sys.argv[1:] == ["--serve"]:
        initialize_login(Path("/config"))
        check()
        os.execv("/init", ["/init"])
    else:
        prepare_storage()

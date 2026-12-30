"""Reconcile Kubernetes-owned settings before Shelfmark starts."""

import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

CONFIG = Path("/config")
SECRETS = Path("/integration")


def secret(name):
    try:
        value = (SECRETS / name).read_text().rstrip("\r\n")
    except FileNotFoundError:
        return ""
    return "" if value == "REPLACE_ME" else value


def configure(relative_path, managed, defaults=None):
    path = CONFIG / relative_path
    path.parent.mkdir(mode=0o700, exist_ok=True)
    settings = json.loads(path.read_text()) if path.exists() else {}
    desired = {**(defaults or {}), **settings, **managed}

    # Replace atomically and leave credentials readable only by the app UID.
    with NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as temp:
        json.dump(desired, temp, indent=2)
        temp.write("\n")
    os.replace(temp.name, path)


def main():
    prowlarr_key = secret("prowlarr-api-key")
    deluge_password = secret("deluge-web-password")
    hardcover_token = secret("hardcover-api-token").strip()
    hardcover_enabled = bool(hardcover_token)
    auto_download = bool(hardcover_token and prowlarr_key and deluge_password)
    configure(
        "settings.json",
        {
            "SEARCH_MODE": "universal",
            "METADATA_PROVIDER": "hardcover" if hardcover_enabled else "openlibrary",
            "DEFAULT_RELEASE_SOURCE": "prowlarr",
            "SUPPORTED_FORMATS": ["epub"],
        },
    )
    configure("plugins/openlibrary.json", {"OPENLIBRARY_ENABLED": True})
    configure(
        "plugins/hardcover.json",
        {"HARDCOVER_ENABLED": hardcover_enabled, "HARDCOVER_API_KEY": hardcover_token},
    )
    configure(
        "plugins/hardcover_sync.json",
        {
            "HARDCOVER_SYNC_ENABLED": False,
            "HARDCOVER_SYNC_TOKEN": "",
            "HARDCOVER_SYNC_INTERVAL": 5,
            "HARDCOVER_SYNC_INTERVAL_UNIT": "minutes",
            "AUTO_DOWNLOAD_ENABLED": auto_download,
            "AUTO_DOWNLOAD_FULFIL_BOOK_REQUESTS": auto_download,
            "AUTO_DOWNLOAD_EBOOK_SOURCE_PRIORITY": [{"id": "prowlarr", "enabled": True}],
            "AUTO_DOWNLOAD_SOURCE_PRIORITY": [{"id": "prowlarr", "enabled": False}],
        },
    )
    configure(
        "plugins/users.json",
        {
            "REQUESTS_ENABLED": True,
            "REQUESTS_ALLOW_BOOK_REQUEST_WITH_DOWNLOAD": True,
            "REQUEST_POLICY_DEFAULT_EBOOK": "request_book",
        },
    )
    configure("plugins/download_sources.json", {"DIRECT_DOWNLOAD_ENABLED": False})
    configure(
        "plugins/prowlarr_config.json",
        {
            "PROWLARR_ENABLED": bool(prowlarr_key and deluge_password),
            "PROWLARR_URL": "http://prowlarr.media.svc.cluster.local:9696",
            "PROWLARR_API_KEY": prowlarr_key,
        },
    )
    configure(
        "plugins/prowlarr_clients.json",
        {
            "PROWLARR_TORRENT_CLIENT": "deluge",
            "DELUGE_HOST": "deluge.media.svc.cluster.local",
            "DELUGE_PORT": "8112",
            "DELUGE_PASSWORD": deluge_password,
            # Start at Deluge's final path so completion cannot race the import.
            "DELUGE_SEPARATE_DOWNLOAD_DIRS": False,
            "DELUGE_DOWNLOAD_DIR": "/downloads/complete",
            "PROWLARR_TORRENT_ACTION": "keep",
        },
    )
    configure(
        "plugins/downloads.json",
        {
            "HARDLINK_TORRENTS": False,
            "EMAIL_SMTP_HOST": "smtp.gmail.com",
            "EMAIL_SMTP_PORT": 587,
            "EMAIL_SMTP_SECURITY": "starttls",
            "EMAIL_SMTP_USERNAME": "rodman@stuhlmuller.net",
            "EMAIL_SMTP_PASSWORD": secret("smtp-password"),
            "EMAIL_FROM": "rodman@stuhlmuller.net",
        },
        {"BOOKS_OUTPUT_MODE": "folder"},
    )


if __name__ == "__main__":
    main()

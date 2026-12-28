"""Register restricted native clients using Pocket ID v3.3's admin API."""

import argparse
import base64
import json
import subprocess
from uuid import UUID

SEERR_CALLBACKS = [
    "https://seerr.stinkyboi.com/login",
    "https://seerr.stinkyboi.com/profile/settings/linked-accounts",
]

NATIVE_CLIENTS = {
    "argocd": ["https://argocd.stinkyboi.com/api/dex/callback"],
    "shelfmark": ["https://shelfmark.stinkyboi.com/api/auth/oidc/callback"],
    "harbor": ["https://harbor.stinkyboi.com/c/oidc/callback"],
    "opengym": ["https://gym.stinkyboi.com/api/oidc/callback"],
    "home-assistant": ["https://home.stinkyboi.com/auth/oidc/callback"],
    "grafana": ["https://grafana.stinkyboi.com/login/generic_oauth"],
    "affine": ["https://affine.stinkyboi.com/oauth/callback"],
    "langfuse": ["https://langfuse.stinkyboi.com/api/auth/callback/custom"],
    "immich": [
        "https://immich.stinkyboi.com/auth/login",
        "https://immich.stinkyboi.com/user-settings",
        "https://immich.stinkyboi.com/api/oauth/mobile-redirect",
    ],
}

MEDIA = ("radarr", "sonarr", "prowlarr", "deluge")
ACCESS = {
    **dict.fromkeys(("argocd", "harbor", "grafana", "langfuse", "adguard-admin", "uptime-kuma"),
                    ("infrastructure-admins",)),
    **dict.fromkeys((*MEDIA, "maintainerr", "pinchflat", "bazarr", "cleanuparr"), ("media-admins",)),
    **dict.fromkeys(("seerr", "shelfmark", "calibre-web", "plex"), ("media-admins", "homelab-users")),
    **dict.fromkeys(("immich", "home-assistant", "affine", "opengym", "dawarich", "compass"),
                    ("homelab-users",)),
}

# Existing clients and groups store this exact ownership marker.
MARKER = "Managed by homelab scripts/pocket-id-pilot.py"


def password(namespace, name, key="password"):
    raw = subprocess.check_output([
        "kubectl", "-n", namespace, "get", "secret", name, "-o", "jsonpath={.data." + key + "}"
    ])
    value = base64.b64decode(raw, validate=True).decode("ascii")
    if len(value) != 48 or not value.isalnum():
        raise ValueError("Unexpected generator output")
    return value


def register(api, app, expected, secret, *, media=False):
    if media and app not in MEDIA:
        raise ValueError("Unsupported media client")
    if not media and app not in NATIVE_CLIENTS:
        raise ValueError("Unsupported native client")
    names = ACCESS[app]
    callbacks = [f"https://{app}.stinkyboi.com/oauth2/callback"] if media else NATIVE_CLIENTS[app]
    provision_client(api, app, secret, expected, names, callbacks)


def register_maintainerr(api, expected):
    provision_client(api, "maintainerr", password("media", "maintainerr.oidc", "client-secret"),
                     expected, ACCESS["maintainerr"], ["https://maintainerr.stinkyboi.com/oauth2/callback"])


def register_calibre_web(api, expected):
    secret = password("media", "calibre-web.oidc", "client-secret")
    provision_client(api, "calibre-web", secret, expected, ACCESS["calibre-web"],
                     ["https://calibre-web.stinkyboi.com/oauth2/callback"])


def register_adguard(api, expected):
    provision_client(api, "adguard-admin", password("automation", "adguard-admin.oidc", "client-secret"),
                     expected, ACCESS["adguard-admin"], ["https://adguard.stinkyboi.com/oauth2/callback"])


def provision_client(api, app, secret, expected, names, callbacks):
    groups = api("user-groups?limit=100")["data"]
    group_ids = []
    for name in names:
        matches = [g["id"] for g in groups if g["name"] == name]
        if len(matches) != 1:
            raise ValueError("Expected one existing access group")
        group = api("user-groups/" + matches[0])
        if group["name"] != name or group["notes"] != MARKER:
            raise ValueError("Unmanaged group")
        members = {u["id"] for u in group["users"] or []}
        if not members or members != expected[name]:
            raise ValueError("Unexpected group membership")
        group_ids.append(matches[0])

    client_id = "homelab-" + app
    path = "clients/" + client_id
    desired = {
        "id": client_id, "name": app.title(), "notes": MARKER,
        "callbackURLs": callbacks, "isPublic": False, "isGroupRestricted": True,
        "pkceEnabled": True, "deviceCodeEnabled": False, "skipConsent": False,
    }
    if app != "grafana":
        desired["tokenSigningAlg"] = "RS256"
    if not any(c["id"] == client_id for c in api("clients")["data"]):
        created = api("clients", "POST", desired)
        initial = created.get("createdSecret")
        if initial:
            api(path + "/secrets/" + initial["id"], "DELETE")
    client = api(path)
    if any(client.get(k) != v for k, v in desired.items()):
        raise ValueError("Unexpected client configuration")
    if not client.get("allowedUserGroups"):
        api(path + "/allowed-user-groups", "PUT", {"userGroupIds": group_ids})
    if sorted(g["id"] for g in api(path)["allowedUserGroups"]) != sorted(group_ids):
        raise ValueError("Unexpected group assignment")
    if not api(path + "/secrets"):
        api(path + "/secrets", "POST", {"secret": secret})
    keys = api(path + "/secrets")
    if len(keys) != 1 or not keys[0]["isActive"] or not keys[0]["prefix"] or not secret.startswith(keys[0]["prefix"]):
        raise ValueError("Unexpected client secret metadata")
    print(app, "restricted client and group verified")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--approved-user", action="append", type=UUID, default=[])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--seerr", action="store_true")
    mode.add_argument("--adguard", action="store_true")
    mode.add_argument("--uptime-kuma", action="store_true")
    mode.add_argument("--maintainerr", action="store_true")
    mode.add_argument("--calibre-web", action="store_true")
    mode.add_argument("--media-admins", action="store_true")
    mode.add_argument("--app", choices=sorted(NATIVE_CLIENTS), action="append")
    args = parser.parse_args()
    key = password("pocket-id", "pilot-bootstrap")

    def api(path, method="GET", payload=None):
        # Use stdin for the key and body. Never follow redirects with the key.
        config = f'header = "X-API-Key: {key}"\n'
        if payload is not None:
            config += "json = " + json.dumps(json.dumps(payload)) + "\n"
        result = subprocess.run([
            "curl", "-q", "-sS", "--max-time", "20", "-K", "-", "-X", method,
            "-w", "\\n%{http_code}", "https://id.stinkyboi.com/api/admin/" + path
        ], input=config, text=True, capture_output=True, check=True)
        body, code = result.stdout.rsplit("\n", 1)
        if code not in ("200", "201", "204"):
            raise ValueError(f"{method} {path.split('/')[0]} failed with HTTP {code}")
        return json.loads(body) if body else None

    # Bind to the original setup subject even if other admins are added.
    owner = subprocess.check_output([
        "kubectl", "-n", "pocket-id", "exec", "pocket-id-postgres-0", "--",
        "psql", "-U", "postgres", "-d", "pocketid", "-Atc",
        """SELECT u.id FROM users u JOIN audit_logs a ON a.user_id=u.id
           WHERE a.event='ACCOUNT_CREATED' AND a.data::jsonb->>'method'='initial_setup'
           AND u.is_admin AND (SELECT count(DISTINCT credential_id)
           FROM webauthn_credentials WHERE user_id=u.id) >= 2"""
    ], text=True).strip()
    users = [u for u in api("users")["data"] if u["id"] == owner]
    if len(users) != 1 or not users[0]["isAdmin"] or users[0].get("disabled"):
        raise ValueError("Expected the original enrolled administrator")
    expected = {
        "infrastructure-admins": {owner},
        "media-admins": {owner},
        "homelab-users": {owner},
    }
    for member in map(str, args.approved_user):
        user = api("users/" + member)
        if user["id"] != member or user["isAdmin"] or user.get("disabled"):
            raise ValueError("Expected an active non-admin user")
        expected["homelab-users"].add(member)

    if args.seerr:
        provision_client(api, "seerr", password("media", "seerr-oidc"),
                         expected, ACCESS["seerr"], SEERR_CALLBACKS)
        return
    if args.uptime_kuma:
        provision_client(api, "uptime-kuma", password("monitoring", "uptime-kuma.oidc", "client-secret"),
                         expected, ACCESS["uptime-kuma"], ["https://uptime-kuma.stinkyboi.com/oauth2/callback"])
        return
    if args.adguard:
        register_adguard(api, expected)
        return
    if args.calibre_web:
        register_calibre_web(api, expected)
        return
    if args.maintainerr:
        register_maintainerr(api, expected)
        return
    if args.media_admins:
        for app in MEDIA:
            register(api, app, expected, password("media", app + ".oidc", "client-secret"), media=True)
        return
    for app in args.app or ["grafana"]:
        namespace = {"grafana": "monitoring", "shelfmark": "media"}.get(app, app)
        register(api, app, expected, password(namespace, app + "-oidc"))


if __name__ == "__main__":
    main()

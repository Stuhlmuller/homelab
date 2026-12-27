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

NATIVE_GROUPS = {
    "argocd": ("infrastructure-admins",),
    "shelfmark": ("media-admins",),
    "harbor": ("infrastructure-admins",),
    "opengym": ("gym-users",),
    "home-assistant": ("home-users",),
    "grafana": ("monitoring-users", "monitoring-admins"),
    "immich": ("photos-users",),
    "affine": ("productivity-users",),
    "langfuse": ("ai-admins",),
}

MEDIA = ("radarr", "sonarr", "prowlarr", "deluge")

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


def register(api, app, owner, secret, *, media=False):
    if media and app not in MEDIA:
        raise ValueError("Unsupported media client")
    if not media and app not in NATIVE_CLIENTS:
        raise ValueError("Unsupported native client")
    names = ("media-admins",) if media else NATIVE_GROUPS[app]
    callbacks = [f"https://{app}.stinkyboi.com/oauth2/callback"] if media else NATIVE_CLIENTS[app]
    provision_client(api, app, secret, owner, names, callbacks)


def register_maintainerr(api, owner):
    provision_client(api, "maintainerr", password("media", "maintainerr.oidc", "client-secret"),
                     owner, ("media-admins",), ["https://maintainerr.stinkyboi.com/oauth2/callback"])


def register_calibre_web(api, owner):
    secret = password("media", "calibre-web.oidc", "client-secret")
    provision_client(api, "calibre-web", secret, owner, ("media-admins",),
                     ["https://calibre-web.stinkyboi.com/oauth2/callback"])


def register_adguard(api, owner):
    provision_client(api, "adguard-admin", password("automation", "adguard-admin.oidc", "client-secret"),
                     owner, ("infrastructure-admins",), ["https://adguard.stinkyboi.com/oauth2/callback"])


def grant_shelfmark_requester(api, member_id):
    """Extend the existing Shelfmark client to one non-admin requester."""
    member = api("users/" + member_id)
    if member["id"] != member_id or member["isAdmin"] or member.get("disabled"):
        raise ValueError("Expected an active non-admin requester")

    path = "clients/homelab-shelfmark"
    client = api(path)
    allowed = {group["name"]: group["id"] for group in client["allowedUserGroups"]}
    if (
        client["id"] != "homelab-shelfmark"
        or client["notes"] != MARKER
        or client["callbackURLs"] != NATIVE_CLIENTS["shelfmark"]
        or client["isPublic"]
        or not client["isGroupRestricted"]
        or not client["pkceEnabled"]
        or client["tokenSigningAlg"] != "RS256"
        or set(allowed) not in ({"media-admins"}, {"media-admins", "shelfmark-requesters"})
    ):
        raise ValueError("Unexpected Shelfmark client configuration")

    groups = api("user-groups?limit=100")["data"]
    matches = [group["id"] for group in groups if group["name"] == "shelfmark-requesters"]
    if len(matches) > 1 or (not matches and "shelfmark-requesters" in allowed):
        raise ValueError("Unexpected Shelfmark requester group")
    if matches:
        group_id = matches[0]
    else:
        group_id = api("user-groups", "POST", {
            "name": "shelfmark-requesters",
            "friendlyName": "Shelfmark requesters",
            "notes": MARKER,
        })["id"]
    group_path = "user-groups/" + group_id
    group = api(group_path)
    members = {user["id"] for user in group["users"] or []}
    linked = {entry["id"] for entry in group["allowedClients"] or []}
    if (
        group["name"] != "shelfmark-requesters"
        or group["notes"] != MARKER
        or linked - {"homelab-shelfmark"}
        or allowed.get("shelfmark-requesters", group_id) != group_id
        or members - {member_id}
    ):
        raise ValueError("Unexpected Shelfmark requester group")
    if not members:
        api(group_path + "/users", "PUT", {"userIds": [member_id]})
    expected = {allowed["media-admins"], group_id}
    if set(allowed.values()) != expected:
        api(path + "/allowed-user-groups", "PUT", {"userGroupIds": sorted(expected)})
    if {entry["id"] for entry in api(path)["allowedUserGroups"]} != expected:
        raise ValueError("Unexpected Shelfmark group assignment")
    if {user["id"] for user in api(group_path)["users"] or []} != {member_id}:
        raise ValueError("Unexpected Shelfmark requester membership")
    print("Shelfmark requester and restricted client verified")


def provision_client(api, app, secret, owner, names, callbacks):
    groups = api("user-groups?limit=100")["data"]
    group_ids = []
    for name in names:
        matches = [g["id"] for g in groups if g["name"] == name]
        if len(matches) != 1:
            raise ValueError("Expected one existing access group")
        group = api("user-groups/" + matches[0])
        if group["name"] != name or group["notes"] != MARKER:
            raise ValueError("Unmanaged group")
        if {u["id"] for u in group["users"] or []} != {owner}:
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
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--seerr", action="store_true")
    mode.add_argument("--adguard", action="store_true")
    mode.add_argument("--uptime-kuma", action="store_true")
    mode.add_argument("--maintainerr", action="store_true")
    mode.add_argument("--calibre-web", action="store_true")
    mode.add_argument("--shelfmark-requester", type=UUID, metavar="USER_ID")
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
    if args.seerr:
        provision_client(api, "seerr", password("media", "seerr-oidc"),
                         owner, ("media-users",), SEERR_CALLBACKS)
        return
    if args.uptime_kuma:
        provision_client(api, "uptime-kuma", password("monitoring", "uptime-kuma.oidc", "client-secret"),
                         owner, ("monitoring-admins",), ["https://uptime-kuma.stinkyboi.com/oauth2/callback"])
        return
    if args.adguard:
        register_adguard(api, owner)
        return
    if args.calibre_web:
        register_calibre_web(api, owner)
        return
    if args.shelfmark_requester:
        grant_shelfmark_requester(api, str(args.shelfmark_requester))
        return
    if args.maintainerr:
        register_maintainerr(api, owner)
        return
    if args.media_admins:
        for app in MEDIA:
            register(api, app, owner, password("media", app + ".oidc", "client-secret"), media=True)
        return
    for app in args.app or ["grafana"]:
        namespace = {"grafana": "monitoring", "shelfmark": "media"}.get(app, app)
        register(api, app, users[0]["id"], password(namespace, app + "-oidc"))


if __name__ == "__main__":
    main()

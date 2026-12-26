"""Register restricted native clients using Pocket ID v3.3's admin API."""

import argparse
import base64
import json
import subprocess

PILOTS = {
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
    if not media and app not in PILOTS:
        raise ValueError("Unsupported native client")
    name = "media-admins" if media else app + "-pilot"
    groups = [g for g in api("user-groups")["data"] if g["name"] == name]
    if not groups:
        groups = [api("user-groups", "POST", {
            "name": name, "friendlyName": "Media administrators" if media else app.title() + " pilot", "notes": MARKER
        })]
    group_path = "user-groups/" + groups[0]["id"]
    group = api(group_path)
    if group["notes"] != MARKER or group["name"] != name:
        raise ValueError("Unmanaged group")
    members = {u["id"] for u in group["users"] or []}
    if not members:
        api(group_path + "/users", "PUT", {"userIds": [owner]})
        group = api(group_path)
    if {u["id"] for u in group["users"] or []} != {owner}:
        raise ValueError("Unexpected pilot membership")

    callbacks = [f"https://{app}.stinkyboi.com/oauth2/callback"] if media else PILOTS[app]
    provision_client(api, app, secret, group, callbacks)


def register_adguard(api, owner):
    groups = [g for g in api("user-groups?limit=100")["data"]
              if g["name"] == "infrastructure-admins"]
    if len(groups) != 1:
        raise ValueError("Expected infrastructure administrators group")
    group = api("user-groups/" + groups[0]["id"])
    if (group["name"] != "infrastructure-admins" or group["notes"] != MARKER
            or {u["id"] for u in group["users"] or []} != {owner}):
        raise ValueError("Unexpected infrastructure administrators")
    provision_client(api, "adguard-admin", password("automation", "adguard-admin.oidc", "client-secret"),
                     group, ["https://adguard.stinkyboi.com/oauth2/callback"])


def provision_client(api, app, secret, group, callbacks):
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
        api(path + "/allowed-user-groups", "PUT", {"userGroupIds": [group["id"]]})
    if [g["id"] for g in api(path)["allowedUserGroups"]] != [group["id"]]:
        raise ValueError("Unexpected group assignment")
    if not api(path + "/secrets"):
        api(path + "/secrets", "POST", {"secret": secret})
    keys = api(path + "/secrets")
    if len(keys) != 1 or not keys[0]["isActive"] or not keys[0]["prefix"] or not secret.startswith(keys[0]["prefix"]):
        raise ValueError("Unexpected client secret metadata")
    print(app, "restricted client and pilot group verified")


# Assignment is separate from client enablement. Never reconcile UI changes.
ACCESS_GROUPS = (
    "homelab-admins", "homelab-users", "media-admins", "media-users",
    "photos-users", "productivity-users", "automation-admins",
    "monitoring-users", "monitoring-admins", "ai-users", "ai-admins",
    "infrastructure-admins", "home-users", "gym-users", "finance-users",
    "social-users", "trading-admins",
)


def bootstrap_groups(api, owner):
    existing = {g["name"] for g in api("user-groups?limit=100")["data"]}
    for name in ACCESS_GROUPS:
        if name in existing:
            # In particular, do not undo a deliberate owner revocation.
            continue
        created = api("user-groups", "POST", {
            "name": name, "friendlyName": name.replace("-", " ").title(),
            "notes": MARKER,
        })
        path = "user-groups/" + created["id"]
        group = api(path)
        if (group["name"] != name or group["notes"] != MARKER
                or group["users"] or group["allowedClients"]):
            raise ValueError("Unexpected assignment on new group")
        api(path + "/users", "PUT", {"userIds": [owner]})
        if [u["id"] for u in api(path)["users"] or []] != [owner]:
            raise ValueError("Unexpected initial group membership")
        print(name, "created with enrolled owner")


NATIVE_GROUPS = {
    "grafana": ("monitoring-users", "monitoring-admins"),
    "immich": ("photos-users",),
    "affine": ("productivity-users",),
    "langfuse": ("ai-admins",),
}


def migrate_groups(api, app, owner, rollback=False):
    """Change only the allowed groups on one restricted, owner-only pilot."""
    source = (app + "-pilot",)
    target = NATIVE_GROUPS[app]
    if rollback:
        source, target = target, source
    path = "clients/homelab-" + app

    def bindings():
        client = api(path)
        if (client["notes"] != MARKER or client["disabled"] or client["isPublic"]
                or not client["pkceEnabled"] or not client["isGroupRestricted"]
                or sorted(client["callbackURLs"]) != sorted(PILOTS[app])):
            raise ValueError("Unexpected native client configuration")
        return {g["id"] for g in client["allowedUserGroups"]}

    groups = {g["name"]: g["id"] for g in api("user-groups?limit=100")["data"]}
    old = {groups[name] for name in source}
    new = {groups[name] for name in target}
    current = bindings()
    if current == new:
        print(app, "already assigned")
        return
    if current != old:
        raise ValueError("Unexpected current group binding")
    for name in source + target:
        group = api("user-groups/" + groups[name])
        if (group["name"] != name or group["notes"] != MARKER
                or {u["id"] for u in group["users"] or []} != {owner}):
            raise ValueError("Unexpected membership or unmanaged group")
    if bindings() != old:
        raise ValueError("Concurrent client change")
    api(path + "/allowed-user-groups", "PUT", {"userGroupIds": sorted(new)})
    if bindings() != new:
        raise ValueError("Group assignment was not persisted")
    print(app, "verified", *target)


def retire_compass(api):
    path = "clients/homelab-compass"
    client = api(path)
    if client["notes"] != MARKER or client["callbackURLs"] != [
        "https://compass.stinkyboi.com/api/auth/callback/homepage-oidc"
    ]:
        raise ValueError("Unexpected Compass registration")
    if not client["disabled"]:
        api(path, "PATCH", {"disabled": True})
    if not api(path)["disabled"]:
        raise ValueError("Compass client still active")
    for key in api(path + "/secrets") or []:
        api(path + "/secrets/" + key["id"], "DELETE")
    if api(path + "/secrets"):
        raise ValueError("Compass still has credentials")
    print("Compass client disabled and credentials retired")


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--migrate-groups", choices=sorted(NATIVE_GROUPS))
    mode.add_argument("--restore-pilot", choices=sorted(NATIVE_GROUPS))
    mode.add_argument("--bootstrap-groups", action="store_true")
    mode.add_argument("--adguard", action="store_true")
    mode.add_argument("--media-admins", action="store_true")
    mode.add_argument("--retire-compass", action="store_true")
    mode.add_argument("--app", choices=sorted(PILOTS), action="append")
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

    if args.retire_compass:
        return retire_compass(api)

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
    if args.migrate_groups or args.restore_pilot:
        return migrate_groups(api, args.migrate_groups or args.restore_pilot, owner, bool(args.restore_pilot))
    if args.bootstrap_groups:
        return bootstrap_groups(api, owner)
    if args.adguard:
        return register_adguard(api, owner)
    if args.media_admins:
        for app in MEDIA:
            register(api, app, owner, password("media", app + ".oidc", "client-secret"), media=True)
        return
    for app in args.app or ["grafana"]:
        namespace = "monitoring" if app == "grafana" else app
        register(api, app, users[0]["id"], password(namespace, app + "-oidc"))


if __name__ == "__main__":
    main()

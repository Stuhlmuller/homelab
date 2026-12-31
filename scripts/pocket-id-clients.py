"""Register restricted native clients using Pocket ID v3.3's admin API."""

import argparse
import base64
import json
import re
import subprocess
from functools import cache
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit
from uuid import UUID

SEERR_CALLBACKS = [
    "https://seerr.stinkyboi.com/login",
    "https://seerr.stinkyboi.com/profile/settings/linked-accounts",
]

NATIVE_CLIENTS = {
    "adventurelog": ["https://adventurelog.stinkyboi.com/accounts/oidc/homelab-adventurelog/login/callback/"],
    "compass": ["https://compass.stinkyboi.com/api/auth/callback/homepage-oidc"],
    "argocd": ["https://argocd.stinkyboi.com/api/dex/callback"],
    "shelfmark": ["https://shelfmark.stinkyboi.com/api/auth/oidc/callback"],
    "harbor": ["https://harbor.stinkyboi.com/c/oidc/callback"],
    "matrix": ["https://matrix.stinkyboi.com/_synapse/client/oidc/callback"],
    "rackula": ["https://rackula.stinkyboi.com/auth/callback"],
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
POLICY = Path(__file__).resolve().parents[1] / "clusters/homelab/apps/homepage/access.json"
ACCESS = {}
if POLICY.exists():
    ACCESS = {app: tuple(groups) for app, groups in json.loads(POLICY.read_text()).items()}

# Existing clients and groups store this exact ownership marker.
MARKER = "Managed by homelab scripts/pocket-id-pilot.py"


def ingress_hosts():
    routes = json.loads(subprocess.check_output([
        "kubectl", "get", "httproutes,ingresses,virtualservices", "-A", "-o", "json"
    ]))
    hosts = set()
    for route in routes["items"]:
        spec = route["spec"]
        if route["kind"] == "HTTPRoute":
            for parent in route.get("status", {}).get("parents", []):
                if parent["parentRef"].get("sectionName") == "https" and any(
                    c["type"] == "Accepted" and c["status"] == "True" for c in parent["conditions"]
                ):
                    hosts.update(spec.get("hostnames", []))
        elif route["kind"] == "Ingress":
            for tls in spec.get("tls", []):
                hosts.update(tls.get("hosts", []))
        elif "istio-system/tailnet-gateway" in spec.get("gateways", []) and spec.get("http"):
            hosts.update(spec["hosts"])
    return {host for host in hosts if re.fullmatch(r"[a-z0-9-]+\.stinkyboi\.com", host)} - {"id.stinkyboi.com"}


def download(url):
    result = subprocess.run([
        "curl", "-q", "-fs", "--max-time", "10", "--max-filesize", "2097152", url
    ], capture_output=True)
    return b"" if result.returncode else result.stdout


@cache
def icon_catalog():
    data = download("https://cdn.jsdelivr.net/gh/selfhst/icons@main/index.json")
    return {item["Reference"] for item in json.loads(data or b"[]") if item["PNG"] == "Yes"}


def upload_icon(api, path, name, origin):
    slug = re.sub("[^a-z0-9]+", "-", name.lower()).strip("-")
    slug = {"adguard-admin": "adguard-home", "argocd": "argo-cd",
            "compass": "compass-dashboard"}.get(slug, slug)
    urls = []
    if slug in icon_catalog():
        urls.append(f"https://cdn.jsdelivr.net/gh/selfhst/icons@main/png/{slug}.png")
    if origin:
        urls.extend([origin + "/favicon.png", origin + "/apple-touch-icon.png", origin + "/favicon.ico"])
    for url in urls:
        data = download(url)
        if data.startswith(b"\x89PNG\r\n\x1a\n"):
            with NamedTemporaryFile(suffix=".png") as image:
                image.write(data)
                image.flush()
                api(path + "/logo", "POST", image=image.name)
            return
    print(name, "no matching PNG, retaining placeholder")


def sync_launcher(api):
    hosts = ingress_hosts()
    for client in api("clients")["data"]:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", client["id"]):
            print(client["name"], "unsupported client ID")
            continue
        path = "clients/" + client["id"]
        matches = hosts.intersection(urlsplit(url).netloc for url in client["callbackURLs"] or []
                                     if url.startswith("https://"))
        origin = "https://" + next(iter(matches)) if len(matches) == 1 else None
        if client["id"] == "homelab-matrix" and "element.stinkyboi.com" in hosts:
            origin = "https://element.stinkyboi.com"
        current = client["launchURL"] or ""
        retired = re.fullmatch(r"https://[a-z0-9-]+\.stinkyboi\.com", current) and urlsplit(current).netloc not in hosts
        if not current or retired:
            if origin:
                api(path, "PATCH", {"launchURL": origin})
            else:
                print(client["name"], "no unique HTTPS ingress")
        if not client["hasLogo"] and not client["hasDarkLogo"]:
            upload_icon(api, path, client["name"], origin)


def collection(request, path):
    page = request(path + "?pagination%5Blimit%5D=100")
    for number in range(2, page["pagination"]["totalPages"] + 1):
        page["data"].extend(request(f"{path}?pagination%5Blimit%5D=100&pagination%5Bpage%5D={number}")["data"])
    return page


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
    if client_id not in {c["id"] for c in api("clients")["data"]}:
        created = api("clients", "POST", desired)
        initial = created.get("createdSecret")
        if initial:
            api(path + "/secrets/" + initial["id"], "DELETE")
    client = api(path)
    if not desired.items() <= client.items():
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
    mode.add_argument("--sync-launcher", action="store_true")
    mode.add_argument("--seerr", action="store_true")
    mode.add_argument("--adguard", action="store_true")
    mode.add_argument("--uptime-kuma", action="store_true")
    mode.add_argument("--openwiki", action="store_true")
    mode.add_argument("--maintainerr", action="store_true")
    mode.add_argument("--media-admins", action="store_true")
    mode.add_argument("--app", choices=sorted(NATIVE_CLIENTS), action="append")
    args = parser.parse_args()
    key = password("pocket-id", "pilot-bootstrap")

    def request(path, method="GET", payload=None, *, image=None):
        # Use stdin for the key and body. Never follow redirects with the key.
        config = f'header = "X-API-Key: {key}"\n'
        if image:
            config += "form = " + json.dumps("file=@" + image + ";type=image/png") + "\n"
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

    def api(path, method="GET", payload=None, *, image=None):
        if method == "GET" and path in ("clients", "users", "user-groups?limit=100"):
            return collection(request, path.partition("?")[0])
        return request(path, method, payload, image=image)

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
    if not args.sync_launcher:
        if not ACCESS:
            raise ValueError("Registration requires the client access policy")
        register_selected(api, args, owner)
    sync_launcher(api)


def register_selected(api, args, owner):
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
    if args.openwiki:
        provision_client(api, "openwiki", password("openwiki", "openwiki.oidc", "client-secret"),
                         expected, ACCESS["openwiki"], ["https://openwiki.stinkyboi.com/oauth2/callback"])
        return
    if args.maintainerr:
        register_maintainerr(api, expected)
        return
    if args.media_admins:
        for app in MEDIA:
            register(api, app, expected, password("media", app + ".oidc", "client-secret"), media=True)
        return
    for app in args.app or ["grafana"]:
        namespace = {"compass": "monitoring", "grafana": "monitoring", "shelfmark": "media"}.get(app, app)
        register(api, app, expected, password(namespace, app + "-oidc"))


if __name__ == "__main__":
    main()

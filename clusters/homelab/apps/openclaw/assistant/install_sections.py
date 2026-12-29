#!/usr/bin/env python3
"""Install repository-owned assistant sections while the gateway is stopped."""
import argparse
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path

START = "<!-- homelab-assistant:managed:start -->"
END = "<!-- homelab-assistant:managed:end -->"
FILES = ("SOUL.md", "AGENTS.md", "HEARTBEAT.md")


def merge(current, patch):
    for key, value in patch.items():
        if isinstance(value, dict):
            if not isinstance(current.get(key), dict):
                current[key] = {}
            merge(current[key], value)
        else:
            current[key] = value


def section(original, managed):
    if START in original or END in original:
        if original.count(START) != 1 or original.count(END) != 1:
            raise ValueError("ambiguous managed section; preserve original and stop")
        before, rest = original.split(START)
        _, after = rest.split(END)
        original = (before + after).strip()
    block = f"{START}\n{managed.strip()}\n{END}\n"
    return block + ("\n" + original.strip() + "\n" if original.strip() else "")


def atomic_write(path, content):
    if path.is_symlink():
        raise ValueError("refusing to replace a symlink")
    data = content.encode()
    if path.exists() and path.read_bytes() == data:
        return
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(prefix=".assistant-", dir=path.parent)
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def discord_owner(config):
    discord = config.get("channels", {}).get("discord", {})
    if discord.get("enabled") is not True:
        raise ValueError("Discord must be enabled before scheduling owner messages")
    explicit = config.get("commands", {}).get("ownerAllowFrom", [])
    candidates = explicit or discord.get("allowFrom", [])
    owners = set()
    for candidate in candidates:
        match = re.fullmatch(r"(?:discord:)?(?:user:)?([0-9]{15,22})", str(candidate))
        if match:
            owners.add(match[1])
    if len(owners) != 1:
        raise ValueError("configure one explicit Discord owner; never guess a delivery destination")
    return owners.pop()


def configure_direct_chats(config):
    # Only inbound chats need an override. The scheduler inherits the free primary.
    channels = config["channels"]
    routes = channels.setdefault("modelByChannel", {})
    model = "openai/" + config["models"]["providers"]["openai"]["models"][0]["id"]
    for channel in ("matrix", "discord"):
        # Remove only our previous routes when a channel or its owner changes.
        if channel in routes:
            routes[channel] = {key: value for key, value in routes[channel].items() if value != model}
            if not routes[channel]:
                del routes[channel]
    matrix = channels.get("matrix", {})
    if matrix.get("enabled") and matrix.get("groupPolicy") == "disabled":
        routes.setdefault("matrix", {})["*"] = model
    try:
        owner = discord_owner(config)
    except ValueError:
        return  # Never use a wildcard on the shared Discord channel.
    routes.setdefault("discord", {})[owner] = model


def install(bundle, state, config_path):
    config = json.loads(config_path.read_text())
    defaults = config.setdefault("agents", {}).setdefault("defaults", {})
    main = config["agents"].get("entries", {}).get("main", {})
    workspace = Path(main.get("workspace", defaults.get("workspace", state / "workspace")))
    if not workspace.is_absolute() or not workspace.resolve().is_relative_to(state.resolve()):
        raise ValueError("main workspace must be inside persistent OpenClaw state")
    patch = json.loads((bundle / "config.json").read_text())
    model = patch["agents"]["defaults"]["model"]["primary"]
    catalog = patch["agents"]["defaults"]["models"]
    for agent in [defaults, *config["agents"].get("entries", {}).values()]:
        agent["model"] = {"primary": model, "fallbacks": []}
        agent["models"] = catalog
        # OpenClaw also checks channel defaults against the agent allowlist.
        agent.setdefault("modelPolicy", {})["allow"] = list(catalog) if agent is defaults or agent is main else [model]
        agent.pop("agentRuntime", None)
        if "heartbeat" in agent:
            agent["heartbeat"]["model"] = model
    config.setdefault("models", {})["providers"] = {}
    plugins = config.setdefault("plugins", {})
    entries = plugins.setdefault("entries", {})
    entries["openai"] = {"enabled": True}
    entries["codex"] = {"enabled": False}
    allowed = plugins.get("allow")
    if isinstance(allowed, list) and allowed and "openai" not in allowed:
        allowed.append("openai")
    if "heartbeat" in main:
        main["heartbeat"] = patch["agents"]["defaults"]["heartbeat"]
    existing_tools = config.get("tools", {}).get("alsoAllow", [])
    patch["tools"]["alsoAllow"] = list(dict.fromkeys(existing_tools + patch["tools"]["alsoAllow"]))
    # Preserve restricted skill lists while admitting the managed Calendar skill.
    bundled = config.get("skills", {}).get("allowBundled")
    if isinstance(bundled, list) and "gog" not in bundled:
        bundled.append("gog")
    merge(config, patch)
    configure_matrix(config, os.environ.get("OPENCLAW_MATRIX_TOKEN", ""))
    configure_direct_chats(config)
    updates = []
    for name in FILES:
        path = workspace / name
        if path.is_symlink():
            raise ValueError("managed workspace files must not be symlinks")
        original = path.read_text() if path.exists() else ""
        updates.append((path, original, section(original, (bundle / name).read_text())))
    # Validate every section before making any change; retain the first originals.
    backup = state / "assistant-backups" / "v1"
    first_install = not (backup / "openclaw.json").exists()
    for path, original, updated in updates:
        saved = backup / path.name
        if first_install and path.exists() and not saved.exists():
            atomic_write(saved, original)
        atomic_write(path, updated)
    saved_config = backup / "openclaw.json"
    if not saved_config.exists():
        atomic_write(saved_config, config_path.read_text())
    atomic_write(config_path, json.dumps(config, indent=2) + "\n")
    digest = hashlib.sha256((bundle / "config.json").read_bytes()).hexdigest()
    print(f"Assistant workspace sections and model configured ({digest[:12]})")


def configure_matrix(config, token):
    channels = config.setdefault("channels", {})
    plugins = config.setdefault("plugins", {})
    entries = plugins.setdefault("entries", {})
    # Retire the previous private channel even when Matrix is still provisioning.
    if "telegram" in channels or "telegram" in entries:
        channels["telegram"] = {"enabled": False}
        entries["telegram"] = {"enabled": False}
    if not token.strip() or token.strip() == "REPLACE_ME":
        if "matrix" in channels:
            channels["matrix"] = {"enabled": False}
            entries["matrix"] = {"enabled": False}
        return

    allowed = plugins.get("allow")
    if isinstance(allowed, list) and allowed and "matrix" not in allowed:
        allowed.append("matrix")
    entries["matrix"] = {"enabled": True}
    channels["matrix"] = {
        "enabled": True,
        "homeserver": "http://matrix.matrix.svc.cluster.local",
        "network": {"dangerouslyAllowPrivateNetwork": True},
        # Token-only login discovers both user and device via whoami before encryption.
        "accessToken": {"source": "env", "provider": "default", "id": "OPENCLAW_MATRIX_TOKEN"},
        "encryption": True,
        "dm": {"policy": "pairing"},
        # Invites arrive before DM classification on this non-federated server.
        "autoJoin": "always",
        "joinIntro": False,
        "groupPolicy": "disabled",
        "configWrites": False,
    }
    config.setdefault("session", {})["dmScope"] = "per-channel-peer"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", type=Path, default=Path("/etc/openclaw-assistant"))
    parser.add_argument("--state", type=Path, default=Path("/data/openclaw"))
    parser.add_argument("--config", type=Path, default=Path("/data/openclaw/config/openclaw.json"))
    args = parser.parse_args()
    install(args.bundle, args.state, args.config)

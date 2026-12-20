"""Local SSO and revision checks shared by fixed-target SSM writers."""

import os
from pathlib import Path
import runpy
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def output(*args):
    return subprocess.run(args, cwd=ROOT, text=True, capture_output=True,
                          check=True, timeout=60).stdout.strip()


def check():
    if not sys.flags.isolated or os.environ.get("GITHUB_ACTIONS"):
        raise RuntimeError("Use python3 -I on the operator workstation")
    if output("git", "status", "--porcelain"):
        raise RuntimeError("Use a clean checkout")
    sha = output("git", "rev-parse", "HEAD")
    remote = output("git", "ls-remote", "https://github.com/Stuhlmuller/homelab.git", "refs/heads/main")
    if remote.split() != [sha, "refs/heads/main"]:
        raise RuntimeError("Use current main")
    for name in list(os.environ):
        if name.startswith("AWS_"):
            del os.environ[name]
    os.environ.update(AWS_PROFILE="default", AWS_IGNORE_CONFIGURED_ENDPOINT_URLS="true", AWS_PAGER="")
    bootstrap = runpy.run_path(str(ROOT / "scripts/github-app-bootstrap.py"))
    bootstrap["sso_preflight"]("default")


def read_private_input():
    if sys.stdin.isatty():
        raise SystemExit("Redirect private input from a secure file or password manager")
    value = sys.stdin.read(16385)
    if not value or len(value) > 16384:
        raise SystemExit("Missing or oversized input")
    return value.removesuffix("\n")

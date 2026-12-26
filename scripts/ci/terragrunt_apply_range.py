#!/usr/bin/env python3
"""Build a validated Terragrunt apply range from GitHub event metadata."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Callable

SHA_PATTERN = re.compile(r"^[0-9a-f]{40}$")


def apply_args(
    event_name: str,
    event: dict,
    head_sha: str,
    is_ancestor: Callable[[str, str], bool],
) -> list[str]:
    """Return filter arguments, rejecting invalid or unrelated ranges."""
    if event_name == "schedule":
        return []
    if event_name == "push":
        base_sha = event.get("before", "")
    elif event_name == "workflow_dispatch":
        base_sha = (event.get("inputs") or {}).get("apply_from_sha", "")
    else:
        raise ValueError(f"unsupported apply event: {event_name}")

    if not base_sha:
        return []
    if not SHA_PATTERN.fullmatch(base_sha) or not SHA_PATTERN.fullmatch(head_sha):
        raise ValueError("apply range must use full lowercase commit SHAs")
    if base_sha == head_sha:
        raise ValueError("apply range must start before the current main commit")
    if not is_ancestor(base_sha, head_sha):
        raise ValueError("apply range start must be an ancestor of the current main commit")

    # The Terragrunt GitHub Action preserves quotes in tg_command. Use the
    # equals form so the filter arrives as one argument without quote chars.
    return [f"--filter=[{base_sha}...HEAD]", "--filter-allow-destroy"]


def is_git_ancestor(base_sha: str, head_sha: str) -> bool:
    result = subprocess.run(
        ["git", "merge-base", "--is-ancestor", base_sha, head_sha],
        check=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return result.returncode == 0


def main(argv: list[str]) -> int:
    if len(argv) != 4:
        print(
            "usage: terragrunt_apply_range.py EVENT_JSON HEAD_SHA GITHUB_OUTPUT",
            file=sys.stderr,
        )
        return 2

    event_path = Path(argv[1])
    head_sha = argv[2]
    output_path = Path(argv[3])
    event_name = os.environ.get("GITHUB_EVENT_NAME", "")
    try:
        event = json.loads(event_path.read_text(encoding="utf-8"))
        args = apply_args(event_name, event, head_sha, is_git_ancestor)
    except (OSError, json.JSONDecodeError, ValueError) as error:
        print(f"Cannot determine safe Terragrunt apply range: {error}", file=sys.stderr)
        return 1

    with output_path.open("a", encoding="utf-8") as output:
        output.write(f"args={' '.join(args)}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

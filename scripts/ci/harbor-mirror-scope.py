#!/usr/bin/env python3
"""Select current Harbor catalog indexes requiring a full mirror pull."""

import json
import re
import subprocess
import sys
from pathlib import Path


CATALOG = "scripts/config/harbor-images.json"
SHA = re.compile(r"[0-9a-f]{40}\Z")


def git(root, *args):
    return subprocess.run(
        ["git", "--no-replace-objects", *args], cwd=root, check=False,
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
    )


def parse_catalog(raw, *, current):
    try:
        document = json.loads(raw)
        images = document["images"]
        if (not isinstance(document, dict) or set(document) != {"images"}
                or not isinstance(images, list) or not 1 <= len(images) <= 1000
                or any(not isinstance(image, dict) for image in images)):
            raise ValueError
        if any(not isinstance(image.get("source"), str) or not image["source"] for image in images):
            raise ValueError
        sources = [image["source"] for image in images]
        if len(sources) != len(set(sources)):
            raise ValueError
        return images
    except (KeyError, TypeError, ValueError):
        if current:
            raise ValueError("invalid current Harbor image catalog") from None
        return None


def changed_indexes(before_images, current_images):
    """Select additions and replacements by complete source, including tag and digest."""
    prior = {image["source"]: image for image in before_images}
    present = {image["source"] for image in current_images}
    common_old = [source for source in prior if source in present]
    common_new = [image["source"] for image in current_images if image["source"] in prior]
    if len(current_images) < len(before_images) or common_old != common_new:
        return None
    return [index for index, image in enumerate(current_images) if image != prior.get(image["source"])]


def select(root, before, head):
    if not SHA.fullmatch(head):
        raise ValueError("invalid commit")
    head_images = parse_catalog(show(root, head, CATALOG), current=True)
    full = list(range(len(head_images)))
    if not SHA.fullmatch(before):
        return full
    parents = git(root, "rev-list", "--parents", "-1", head)
    if parents.returncode or parents.stdout.split() != [head.encode(), before.encode()]:
        return full
    changed = git(root, "diff", "--no-renames", "--name-only", "-z", before, head)
    if changed.returncode or not changed.stdout.endswith(b"\0"):
        return full
    guard = Path(__file__).with_name("harbor-publication-source.sh")
    if subprocess.run(["bash", str(guard), "--catalog-delta"], input=changed.stdout, cwd=root).returncode:
        return full
    prior_raw = show(root, before, CATALOG, optional=True)
    if prior_raw is None:
        return full
    prior_images = parse_catalog(prior_raw, current=False)
    if prior_images is None:
        return full
    return changed_indexes(prior_images, head_images) or full


def show(root, revision, path, *, optional=False):
    result = git(root, "show", f"{revision}:{path}")
    if result.returncode:
        if optional:
            return None
        raise ValueError("invalid current Harbor image catalog")
    return result.stdout


def main(argv):
    if len(argv) != 3:
        raise SystemExit(2)
    try:
        indexes = select(Path.cwd(), argv[1], argv[2])
    except (UnicodeDecodeError, ValueError):
        raise SystemExit("invalid current Harbor image catalog") from None
    print(json.dumps(indexes, separators=(",", ":")))


if __name__ == "__main__":
    main(sys.argv)

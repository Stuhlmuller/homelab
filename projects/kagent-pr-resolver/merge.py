"""Build a proposed merge from Git objects without checking out or executing PR code."""

import ast
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import uuid


MAX_FILE = 512 * 1024
MAX_HUNKS = 24
MAX_PROMPT = 48_000


class Unresolved(ValueError):
    """The current inputs require human judgment or exceed the supported scope."""


def git(repo, *args, data=None, allowed=(0,), env=None):
    result = subprocess.run(
        ["git", "-c", "core.hooksPath=/dev/null", "-c", "protocol.file.allow=never",
         "-c", "protocol.ext.allow=never", "-c", "http.followRedirects=false", *args],
        cwd=repo, input=data, capture_output=True, timeout=180,
        env={**os.environ, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
             "GIT_TERMINAL_PROMPT": "0", **(env or {})},
    )
    if result.returncode not in allowed:
        raise RuntimeError(f"git {args[0]} failed ({result.returncode})")
    return result.stdout


def merge_hunks(repo, directory, stages, path, choose):
    labels = [uuid.uuid4().hex for _ in range(3)]
    files = []
    for index, position in enumerate((2, 1, 3)):
        blob = stages[position][1]
        if int(git(repo, "cat-file", "-s", blob)) > MAX_FILE:
            raise Unresolved("large conflict")
        content = git(repo, "cat-file", "blob", blob)
        if b"\x00" in content or (content and not content.endswith(b"\n")):
            raise Unresolved("binary or unterminated conflict")
        content.decode("utf-8")
        filename = Path(directory, str(index))
        filename.write_bytes(content)
        files.append(str(filename))
    merged = git(repo, "merge-file", "--diff3", "--stdout", "-L", labels[0], "-L", labels[1],
                 "-L", labels[2], *files, allowed=range(128)).decode()
    # Reject source text that could masquerade as the unlabelled separator.
    for filename in files:
        if "=======" in Path(filename).read_text().splitlines():
            raise Unresolved("ambiguous marker")
    pattern = re.compile(r"^<<<<<<< " + labels[0] + r"\n(.*?)^\|\|\|\|\|\|\| " + labels[1]
                         + r"\n(.*?)^=======\n(.*?)^>>>>>>> " + labels[2] + r"\n", re.M | re.S)
    matches = list(pattern.finditer(merged))
    if not 0 < len(matches) <= MAX_HUNKS:
        raise Unresolved("unsupported conflict shape")
    result = []
    end = 0
    for match in matches:
        head, ancestor, base = match.groups()
        hunk = {"file": path, "head": head, "ancestor": ancestor, "base": base,
                "before": merged[end:match.start()].splitlines()[-4:],
                "after": merged[match.end():].splitlines()[:4]}
        if len(json.dumps(hunk)) > MAX_PROMPT:
            raise Unresolved("large conflict hunk")
        result.append(merged[end:match.start()])
        # Model may select existing lines only. Preserve exact bytes, including CRLF.
        head_lines, base_lines = head.splitlines(keepends=True), base.splitlines(keepends=True)
        selections = choose(hunk)
        if not isinstance(selections, list) or (not selections and head_lines and base_lines) or len(selections) > len(head_lines) + len(base_lines):
            raise Unresolved("agent deferred or invalid selection")
        selected = []
        last = {"H": 0, "B": 0}
        for selection in selections:
            m = re.fullmatch(r"([HB])([1-9][0-9]{0,5})", selection) if isinstance(selection, str) else None
            if not m:
                raise Unresolved("invalid line reference")
            side, number = m[1], int(m[2])
            lines = head_lines if side == "H" else base_lines
            if not last[side] < number <= len(lines):
                raise Unresolved("out-of-order or repeated line reference")
            selected.append(lines[number - 1])
            last[side] = number
        if not ancestor and selected not in (head_lines + base_lines, base_lines + head_lines):
            # Shared punctuation can close different blocks. Keep both inserted blocks intact.
            raise Unresolved("incomplete concurrent insertion")
        result.append("".join(selected))
        end = match.end()
    result.append(merged[end:])
    return "".join(result).encode()


def resolve_tree(repo, head, base, choose):
    raw = git(repo, "merge-tree", "--write-tree", "-z", "--messages", head, base, allowed=(0, 1))
    tree, _, tail = raw.partition(b"\0")
    rows, _, messages = tail.partition(b"\0\0")
    if not rows.strip(b"\0"):
        raise Unresolved("no conflicts")
    # Git emits path count, paths, conflict type and diagnostic for each message.
    fields = iter(messages.rstrip(b"\0").split(b"\0"))
    for count in fields:
        for _ in range(int(count)):
            next(fields)
        kind = next(fields)
        next(fields)
        if kind not in (b"Auto-merging", b"CONFLICT (contents)"):
            raise Unresolved("structural conflict")
    files = {}
    for row in rows.split(b"\0"):
        meta, filename = row.split(b"\t", 1)
        mode, blob, stage = meta.decode().split()
        name = filename.decode()
        if (mode not in ("100644", "100755") or any(ord(c) < 32 for c in name)
                or name.startswith(".github/workflows/")):
            raise Unresolved("unsupported conflict path or mode")
        files.setdefault(name, {})[int(stage)] = (mode, blob)
    if len(files) > 12:
        raise Unresolved("large conflict set")
    with tempfile.TemporaryDirectory() as temp:
        index = {"GIT_INDEX_FILE": str(Path(temp, "index"))}
        git(repo, "read-tree", tree.decode(), env=index)
        remaining_hunks = MAX_HUNKS
        for name, stages in files.items():
            if set(stages) != {1, 2, 3} or len({item[0] for item in stages.values()}) != 1:
                raise Unresolved("non-text merge")
            def choose_bounded(hunk):
                nonlocal remaining_hunks
                if remaining_hunks == 0:
                    raise Unresolved("large conflict set")
                remaining_hunks -= 1
                return choose(hunk)

            resolved = merge_hunks(repo, temp, stages, name, choose_bounded)
            if re.search(rb"^(?:<{7}|>{7}|\|{7}) ", resolved, re.M):
                raise Unresolved("unresolved conflict markers")
            try:
                if name.endswith(".py"):
                    ast.parse(resolved, filename=name)
                elif name.endswith(".json"):
                    json.loads(resolved)
            except (ValueError, SyntaxError):
                raise Unresolved("resolved source failed syntax validation") from None
            oid = git(repo, "hash-object", "-w", "--stdin", data=resolved).decode().strip()
            git(repo, "update-index", "--add", "--cacheinfo", stages[2][0] + "," + oid + "," + name, env=index)
        return git(repo, "write-tree", env=index).decode().strip()

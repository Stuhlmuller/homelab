"""Line cohorts on the first-parent path, including lines subsequently deleted."""

import re
import subprocess
from collections import Counter
from dataclasses import dataclass, field

DAY = 86400
WINDOWS = (7, 30, 90, 365)
HUNK = re.compile(rb"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


@dataclass
class Cohort:
    sha: str
    born: int
    pr: int | None
    attribution: str
    added: int = 0
    deaths: Counter = field(default_factory=Counter)

    def row(self, now):
        age = now - self.born
        retained = [
            self.added - sum(n for t, n in self.deaths.items() if t <= d * DAY)
            if age >= d * DAY
            else None
            for d in WINDOWS
        ]
        return (
            self.sha,
            self.born,
            self.pr,
            self.attribution,
            self.added,
            self.added - self.deaths.total(),
            *retained,
        )


def attribution(message):
    if re.search(
        rb"(?im)^(?:authorship: ai|co-authored-by: (?:claude|codex|copilot|chatgpt)\b)",
        message,
    ):
        return "AI-assisted"
    if re.search(rb"(?im)^authorship: human\s*$", message):
        return "Human"
    return "Unknown"


def analyze(repo, ref):
    # Git emits each hunk in ascending order. New-side positions include
    # shifts from previous hunks in the same file.
    files, cohorts = {}, []
    command = [
        "git",
        "-C",
        repo,
        "log",
        "--reverse",
        "--first-parent",
        "--diff-merges=first-parent",
        "--no-color",
        "--no-ext-diff",
        "--no-textconv",
        "-M",
        "-U0",
        "--format=%x00%H %ct %s%x00%B%x00",
        ref,
    ]
    with subprocess.Popen(command, stdout=subprocess.PIPE) as proc:
        message = None
        header = False
        for line in proc.stdout:
            if message is None and line.startswith(b"\0"):
                head, body = line[1:].split(b"\0", 1)
                sha, born, *subject = head.split(b" ", 2)
                pr = re.search(rb"\(#(\d+)\)$", subject[0] if subject else b"")
                message = bytearray()
                line = body
            if message is not None:
                message.extend(line.split(b"\0")[0])
                if b"\0" in line:
                    cohort = Cohort(
                        sha.decode(),
                        int(born),
                        int(pr[1]) if pr else None,
                        attribution(message),
                    )
                    cohorts.append(cohort)
                    message = None
                continue
            if line.startswith(b"diff --git "):
                header = True
                continue
            if line.startswith(b"rename from "):
                old = line[12:].rstrip(b"\n")
            elif line.startswith(b"rename to "):
                files[line[10:].rstrip(b"\n")] = files.pop(old, [])
            elif header and line.startswith(b"--- "):
                path = line[4:].rstrip(b"\n\t")
                old = path.removeprefix(b"a/")
            elif header and line.startswith(b"+++ "):
                path = line[4:].rstrip(b"\n\t")
                new = path.removeprefix(b"b/")
                lines = files.pop(old, files.get(new, []))
                if path != b"/dev/null":
                    files[new] = lines
                header = False
            elif match := HUNK.match(line):
                _, removed, pos, added = match.groups()
                removed, added = int(removed or 1), int(added or 1)
                start = int(pos) - bool(added)
                if start < 0 or start + removed > len(lines):
                    raise ValueError(f"inconsistent diff at {cohort.sha} {old!r}")
                for source in lines[start : start + removed]:
                    source.deaths[max(0, cohort.born - source.born)] += 1
                lines[start : start + removed] = [cohort] * added
                cohort.added += added
        if proc.wait():
            raise RuntimeError("git log failed")
    return cohorts


def survival_curve(cohorts, now):
    """Kaplan-Meier, censor live lines at their current age."""
    deaths, censored = Counter(), Counter()
    at_risk = sum(item.added for item in cohorts)
    for item in cohorts:
        deaths.update(item.deaths)
        censored[max(0, now - item.born)] += item.added - item.deaths.total()
    survival = 1.0
    for age in sorted(deaths.keys() | censored.keys()):
        if at_risk and deaths[age]:
            survival *= 1 - deaths[age] / at_risk
            yield age, survival
        at_risk -= deaths[age] + censored[age]

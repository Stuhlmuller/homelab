#!/usr/bin/env python3
"""Decide if a protected main push needs a new private publication."""

import json
import os
import re
import subprocess
import sys
import time
from functools import partial
from pathlib import Path
from typing import NamedTuple
from urllib.error import HTTPError
from urllib.request import Request, urlopen


REPOSITORY = "Stuhlmuller/homelab"
WORKFLOW = ".github/workflows/harbor-core-images.yml"
WORKFLOW_REF = f"{REPOSITORY}/{WORKFLOW}@refs/heads/main"
ACTIONS_URL = f"https://api.github.com/repos/{REPOSITORY}/actions"
SOURCE_GUARD = Path(__file__).with_name("harbor-publication-source.sh")
SCOPE_JOB = "Resolve Reviewed Core Inputs"
PUBLISH_JOB = "Publish Reviewed Private Core"
RECEIPT_JOB = "Report Published Core Digest"


class Publisher(NamedTuple):
    name: str
    workflow: str
    scope_job: str
    publish_job: str
    receipt_job: str


CORE = Publisher("core", WORKFLOW, SCOPE_JOB, PUBLISH_JOB, RECEIPT_JOB)
NOFX = Publisher("nofx", ".github/workflows/nofx-images.yml", "Test And Build NOFX Images",
                 "Publish Reviewed Main Images", "Report Published NOFX Digests")


class ScopeError(ValueError):
    """A fixed diagnostic safe to show in public Actions logs."""


def git(*args):
    return subprocess.run(
        ["git", "--no-replace-objects", *args], capture_output=True, text=True, check=False,
        env={k: v for k, v in os.environ.items() if k != "GH_TOKEN"},
    )


def git_predicate(*args):
    result = git(*args)
    if result.returncode not in (0, 1):
        raise ScopeError("Unable to compare reviewed Git revisions")
    return result.returncode == 0


def github_rows(endpoint, key, *, anonymous=False):
    token = "" if anonymous else os.environ.get("GH_TOKEN", "").strip()
    if not token and not anonymous:
        raise ScopeError("Missing Actions read token")
    request = Request(
        ACTIONS_URL + endpoint,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "Stuhlmuller-homelab-harbor-core",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    if token:
        request.add_unredirected_header("Authorization", f"Bearer {token}")
    for attempt in range(3):
        try:
            with urlopen(request, timeout=15) as response:
                payload = json.load(response)
            break
        except HTTPError as error:
            error.close()
            if (error.code not in (502, 503, 504) or attempt == 2
                    or error.headers.get("Retry-After") or error.headers.get("X-RateLimit-Remaining") == "0"):
                raise
        except OSError:
            if attempt == 2:
                raise
        time.sleep(2 ** attempt)
    rows = payload[key]
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise ValueError("Invalid workflow history response")
    return rows


def positive_int(value):
    if type(value) is not int or value < 1:
        raise ValueError("Invalid workflow run metadata")
    return value


def canonical_main_run(run, publisher):
    return (
        run["path"] == publisher.workflow
        and run["event"] == "push"
        and run["head_branch"] == "main"
        and run["repository"]["full_name"] == REPOSITORY
        and run["head_repository"]["full_name"] == REPOSITORY
        and run["status"] == "completed"
        and run["conclusion"] == "success"
    )


def proven_attempt(run, publisher, rows):
    run_id = positive_int(run["id"])
    attempt = positive_int(run["run_attempt"])
    jobs = rows(f"/runs/{run_id}/attempts/{attempt}/jobs?per_page=100", "jobs")
    outcomes = {}
    for job in jobs:
        name = job["name"]
        if name not in (publisher.scope_job, publisher.publish_job, publisher.receipt_job):
            continue
        if (
            job["run_id"] != run_id
            or job["head_sha"] != run["head_sha"]
            or job["status"] != "completed"
            or name in outcomes
        ):
            raise ValueError("Invalid workflow job evidence")
        outcomes[name] = job["conclusion"]

    # A successful scope job plus two explicit skips is transitive proof only
    # while the already-published artifact inputs are equivalent.
    return outcomes.get(publisher.scope_job) == "success" and (
        outcomes.get(publisher.publish_job), outcomes.get(publisher.receipt_job)
    ) in (("success", "success"), ("skipped", "skipped"))


def needs_publication(head, run_number, publisher=CORE):
    # A status-filtered query can omit a newly completed publication.
    # Verify completed successes locally before comparing the exact attempt.
    # NOFX reads public run history without expanding its token permissions.
    rows = github_rows if publisher == CORE else partial(github_rows, anonymous=True)
    runs = rows(
        f"/workflows/{publisher.workflow.rsplit('/', 1)[1]}/runs"
        "?branch=main&event=push&per_page=100",
        "workflow_runs",
    )
    candidates = sorted(
        (run for run in runs if canonical_main_run(run, publisher)),
        key=lambda run: positive_int(run["run_number"]),
        reverse=True,
    )
    for run in candidates[:20]:
        base = run["head_sha"]
        if not re.fullmatch(r"[a-f0-9]{40}", base):
            raise ValueError("Invalid publication revision")
        if base == head or run["run_number"] >= run_number:
            continue
        if not git_predicate("merge-base", "--is-ancestor", base, head):
            continue
        comparison = subprocess.run(
            ["bash", str(SOURCE_GUARD), "--same-release", publisher.name, base, head],
            check=False, env={k: v for k, v in os.environ.items() if k != "GH_TOKEN"},
        )
        if comparison.returncode != 0:
            return True
        if proven_attempt(run, publisher, rows):
            return False
    return True


def main(publisher=CORE):
    run_number = os.environ.get("GITHUB_RUN_NUMBER", "")
    head = os.environ.get("GITHUB_SHA", "")
    if (
        os.environ.get("GITHUB_REPOSITORY") != REPOSITORY
        or os.environ.get("GITHUB_WORKFLOW_REF") != f"{REPOSITORY}/{publisher.workflow}@refs/heads/main"
        or os.environ.get("GITHUB_EVENT_NAME") != "push"
        or os.environ.get("GITHUB_REF") != "refs/heads/main"
        or not re.fullmatch(r"[a-f0-9]{40}", head)
        or not re.fullmatch(r"[1-9][0-9]*", run_number)
    ):
        raise ScopeError("Expected a protected main push")
    if git("rev-parse", "--verify", "HEAD").stdout.strip() != head:
        raise ScopeError("Checkout differs from the protected main push")
    if git("rev-parse", "--is-shallow-repository").stdout.strip() != "false":
        raise ScopeError("Protected main history must be available")
    print("true" if needs_publication(head, int(run_number), publisher) else "false")


def cli(publisher=CORE):
    try:
        main(publisher)
        return 0
    except ScopeError as error:
        reason = str(error)
    except HTTPError as error:
        error.close()
        reason = f"GitHub Actions history HTTP {error.code}"
        if error.code == 429 or error.headers.get("X-RateLimit-Remaining") == "0":
            reason += " (rate limit)"
    except OSError:
        reason = "Git or GitHub transport failure"
    except (KeyError, TypeError, ValueError):
        reason = "invalid GitHub Actions metadata"
    print(f"Unable to determine Harbor publication scope ({reason}).", file=sys.stderr)
    return 1


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["nofx"]):
        sys.exit(2)
    sys.exit(cli(NOFX if sys.argv[1:] else CORE))

"""Fetch pinned hosted-test images without repeating an entire runtime test on Hub throttling."""

import re
import subprocess
import sys
import time


def pull(image, *, docker=("docker",), cached=False):
    if not re.fullmatch(r"[a-z0-9][a-zA-Z0-9./:_-]*@sha256:[a-f0-9]{64}", image):
        raise ValueError("Runtime fixture requires an immutable image")
    if cached and subprocess.run(
        [*docker, "inspect", "--type=image", image], capture_output=True, timeout=30,
    ).returncode == 0:
        return

    # Only retry the token service's short throttle response. A pull quota,
    # digest mismatch, auth failure or test failure needs separate diagnosis.
    deadline = time.monotonic() + 600
    for delay in (30, 60, 120, 0):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("Fixture image pull exceeded ten minutes")
        result = subprocess.run([*docker, "pull", image], capture_output=True, text=True, timeout=remaining)
        if result.returncode == 0:
            return
        throttle = re.search(
            r"https://auth\.docker\.io/token(?:\?[^\s]*)?: 429 Too Many Requests\Z", result.stderr.strip(),
        )
        if not throttle or not delay or time.monotonic() + delay >= deadline:
            print(result.stderr, file=sys.stderr, flush=True)
            result.check_returncode()
        print(f"Docker Hub token request throttled. Retrying in {delay}s.", file=sys.stderr, flush=True)
        time.sleep(delay)

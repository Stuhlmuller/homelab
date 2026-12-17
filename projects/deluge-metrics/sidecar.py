"""Bounded child processes and interruptible waits for the Deluge sidecars."""

import os
import signal
import subprocess
import threading
import time


STOP = threading.Event()


def handle_stop_signals():
    signal.signal(signal.SIGTERM, lambda *_: STOP.set())


def signal_group(process, sig):
    try:
        os.killpg(process.pid, sig)
    except ProcessLookupError:
        pass


def run_child(command, timeout, *, capture=False):
    if STOP.is_set():
        return None
    output = subprocess.PIPE if capture else None
    deadline = time.monotonic() + timeout
    with subprocess.Popen(command, stdout=output, stderr=output, text=True, start_new_session=True) as process:
        while not STOP.is_set():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            try:
                stdout, stderr = process.communicate(timeout=min(0.2, remaining))
                return subprocess.CompletedProcess(command, process.returncode, stdout, stderr)
            except subprocess.TimeoutExpired:
                continue
        signal_group(process, signal.SIGTERM)
        try:
            process.wait(timeout=1)
        except subprocess.TimeoutExpired:
            pass
        finally:
            signal_group(process, signal.SIGKILL)
        return None

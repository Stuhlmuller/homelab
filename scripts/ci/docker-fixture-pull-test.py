"""Offline checks for the bounded Docker Hub retry in hosted runtime fixtures."""

import runpy
import subprocess
import unittest
from pathlib import Path
from unittest.mock import call, patch


pull = runpy.run_path(str(Path(__file__).with_name("docker-fixture-pull.py")))["pull"]
IMAGE = "kindest/node:v1.34.0@sha256:" + "a" * 64
THROTTLE = "failed to fetch oauth token: unexpected status from POST request to https://auth.docker.io/token: 429 Too Many Requests"


def result(error=""):
    return subprocess.CompletedProcess(["docker", "pull", IMAGE], int(bool(error)), "", error)


class PullTest(unittest.TestCase):
    def test_cached_kind_node(self):
        with patch("subprocess.run", return_value=result()) as run:
            pull(IMAGE, cached=True)
            run.assert_called_once_with(["docker", "inspect", "--type=image", IMAGE], capture_output=True, timeout=30)

    def test_missing_node_retries_only_same_pull(self):
        with patch("subprocess.run", side_effect=[result("missing"), result(THROTTLE), result()]) as run, \
                patch("time.sleep") as sleep:
            pull(IMAGE, cached=True)
            sleep.assert_called_once_with(30)
            self.assertEqual([c.args[0] for c in run.call_args_list[1:]], [["docker", "pull", IMAGE]] * 2)

    def test_bound_and_explicit_socket(self):
        docker = ["docker", "--host", "unix:///var/run/docker.sock"]
        with patch("subprocess.run", return_value=result(THROTTLE)) as run, patch("time.sleep") as sleep:
            with self.assertRaises(subprocess.CalledProcessError):
                pull(IMAGE, docker=docker)
            self.assertEqual(sleep.call_args_list, [call(30), call(60), call(120)])
            self.assertEqual([c.args[0] for c in run.call_args_list], [[*docker, "pull", IMAGE]] * 4)

    def test_fatal_errors_and_deadline(self):
        for reason in ("401 Unauthorized", "digest mismatch", "pull rate limit", "429 Too Many Requests",
                       THROTTLE + ": too many failed login attempts for username or IP address",
                       THROTTLE + ": pull quota exhausted"):
            with patch("subprocess.run", return_value=result(reason)) as run, patch("time.sleep") as sleep:
                with self.assertRaises(subprocess.CalledProcessError):
                    pull(IMAGE)
                run.assert_called_once()
                sleep.assert_not_called()
        with patch("subprocess.run", return_value=result(THROTTLE)), patch("time.sleep") as sleep, \
                patch("time.monotonic", side_effect=[0, 0, 580]):
            with self.assertRaises(subprocess.CalledProcessError):
                pull(IMAGE)
            sleep.assert_not_called()

    def test_reject_unpinned(self):
        with patch("subprocess.run") as run, self.assertRaises(ValueError):
            pull("kindest/node:latest", cached=True)
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()

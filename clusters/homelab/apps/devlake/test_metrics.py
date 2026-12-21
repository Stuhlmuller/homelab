import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from collect import deployment
from survival import DAY, Cohort, analyze, survival_curve


class MetricsTest(unittest.TestCase):
    def test_first_parent(self):
        with tempfile.TemporaryDirectory() as repo:

            def git(*args, day=0):
                date = f"{1700000000 + day * DAY} +0000"
                subprocess.run(
                    [
                        "git",
                        "-C",
                        repo,
                        "-c",
                        "user.name=Test",
                        "-c",
                        "user.email=t@example.org",
                        "-c",
                        "commit.gpgsign=false",
                        *args,
                    ],
                    env=dict(os.environ, GIT_AUTHOR_DATE=date, GIT_COMMITTER_DATE=date),
                    check=True,
                    capture_output=True,
                )

            git("init", "-b", "main")
            path = Path(repo, "file")
            path.write_text("one\ntwo\nthree\n")
            git("add", ".")
            git("commit", "-m", "first (#42)", "-m", "Authorship: human")
            git("checkout", "-b", "topic")
            git("mv", "file", "next")
            Path(repo, "next").write_text("one\ntwo\nnew\n")
            git("commit", "-am", "edit", day=1)
            git("checkout", "main")
            git(
                "merge",
                "--no-ff",
                "topic",
                "-m",
                "merge",
                "-m",
                "Co-authored-by: Claude <a@example.org>",
                day=8,
            )
            git("rm", "next")
            git("commit", "-m", "delete", day=31)
            cohorts = analyze(repo, "main")
            now = 1700000000 + 32 * DAY
            self.assertEqual(len(cohorts), 3)
            self.assertEqual(
                cohorts[0].row(now)[2:], (42, "Human", 3, 0, 3, 2, None, None)
            )
            self.assertEqual(
                cohorts[1].row(now)[3:], ("AI-assisted", 1, 0, 1, None, None, None)
            )
            self.assertEqual(cohorts[2].attribution, "Unknown")
            self.assertEqual(list(survival_curve(cohorts, now))[-1], (31 * DAY, 0))

    def test_survival_censors_live_lines_after_same_age_deaths(self):
        older = Cohort("old", 0, None, "Human", added=4)
        older.deaths.update({3 * DAY: 1, 5 * DAY: 2})
        recent = Cohort("new", 7 * DAY, None, "Human", added=2)

        curve = list(survival_curve([older, recent], now=10 * DAY))
        self.assertEqual([age for age, _ in curve], [3 * DAY, 5 * DAY])
        # All six lines reach day three. Only three older lines reach day five.
        self.assertAlmostEqual(curve[0][1], 5 / 6)
        self.assertAlmostEqual(curve[1][1], (5 / 6) * (1 / 3))

    def test_sync(self):
        event = {
            "type": "Warning",
            "metadata": {"uid": "abc"},
            "involvedObject": {"name": "grafana"},
            "lastTimestamp": "2026-12-01T00:00:00Z",
            "message": "Sync operation to 1.0," + "a" * 40 + " failed",
        }
        payload = deployment(event)
        self.assertEqual(payload["result"], "FAILURE")
        self.assertEqual(payload["deploymentCommits"][0]["commitSha"], "a" * 40)
        self.assertEqual(payload["id"], deployment(event)["id"])

"""Unit tests for deterministic Harbor mirror pull selection."""

import importlib.util
import json
import os
import shutil
from pathlib import Path
import subprocess
import tempfile
import unittest


spec = importlib.util.spec_from_file_location(
    "harbor_mirror_scope", Path(__file__).with_name("harbor-mirror-scope.py"),
)
scope = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scope)


class MirrorScopeTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.git("init", "-q", "-b", "main")
        self.base = self.commit({scope.CATALOG: self.catalog(["a", "b", "c"])})

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
             "-c", "commit.gpgsign=false", *args], cwd=self.root, text=True,
        ).strip()

    @staticmethod
    def catalog(sources):
        return json.dumps({"images": [{"source": source} for source in sources]})

    def commit(self, files):
        for name, content in files.items():
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content)
        self.git("add", "-A")
        self.git("commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD")

    def test_real_push_plan_and_weekly_plan(self):
        source = Path(__file__).resolve().parent
        directory = self.root / "scripts/ci"
        directory.mkdir()
        for name in ("harbor-mirror-scope.py", "harbor-mirror-batches.jq", "harbor-publication-source.sh"):
            shutil.copyfile(source / name, directory / name)
        workflow = source.parents[1] / ".github/workflows/harbor-mirror.yml"
        plan = subprocess.check_output([
            "yq", "-r", '.jobs.static-policy.steps[] | select(.id == "plan") | .run', str(workflow)], text=True)
        before = self.commit({scope.CATALOG: self.catalog([str(i) for i in range(16)])})
        names = [str(i) if i % 2 else f"updated-{i}" for i in range(16)]
        head = self.commit({scope.CATALOG: self.catalog(names)})
        for event, base, expected in [("push", before, list(range(0, 16, 2))),
                                      ("push", "0" * 40, list(range(16))),
                                      ("schedule", before, list(range(16)))]:
            with self.subTest(event=event, base=base):
                output = self.root / "outputs"
                output.unlink(missing_ok=True)
                env = {**os.environ, "GITHUB_OUTPUT": str(output), "GITHUB_STEP_SUMMARY": str(self.root / "summary"),
                       "PUSH_BASE": base, "GITHUB_SHA": head, "GITHUB_EVENT_NAME": event}
                subprocess.run(["bash", "-c", plan], check=True, cwd=self.root, env=env)
                values = dict(line.split("=", 1) for line in output.read_text().splitlines())
                self.assertEqual(json.loads(values["indexes"]), expected)
                self.assertEqual(values["scope"], "full" if len(expected) == 16 else "changed")
                self.assertEqual(json.loads(values["batches"]), list(range((len(expected) + 6) // 7)))

    def test_catalog_only_change_selects_changed_current_index(self):
        head = self.commit({scope.CATALOG: self.catalog(["a", "b2", "c"])})
        self.assertEqual(scope.select(self.root, self.base, head), [1])

    def test_alias_metadata_change_selects_its_index(self):
        prior = [{"source": "a", "aliases": ["old"]}, {"source": "b"}]
        self.base = self.commit({scope.CATALOG: json.dumps({"images": prior})})
        current = [{"source": "a", "aliases": ["new"]}, {"source": "b"}]
        head = self.commit({scope.CATALOG: json.dumps({"images": current})})
        self.assertEqual(scope.select(self.root, self.base, head), [0])

    def test_appended_images_select_only_new_indexes(self):
        head = self.commit({scope.CATALOG: self.catalog(["a", "b", "c", "d", "e"])})
        self.assertEqual(scope.select(self.root, self.base, head), [3, 4])

    def test_catalog_reorder_falls_back_to_all(self):
        head = self.commit({scope.CATALOG: self.catalog(["b", "a", "c"])})
        self.assertEqual(scope.select(self.root, self.base, head), [0, 1, 2])

    def test_catalog_removal_falls_back_to_all(self):
        head = self.commit({scope.CATALOG: self.catalog(["a", "c"])})
        self.assertEqual(scope.select(self.root, self.base, head), [0, 1])

    def test_sorted_insertion_and_unrelated_deployment_narrow_safely(self):
        head = self.commit({"clusters/app/values.yaml": "new", scope.CATALOG: self.catalog(["a", "aa", "b", "c"])})
        self.assertEqual(scope.select(self.root, self.base, head), [1])

    def test_exporter_does_not_widen_catalog_delta(self):
        head = self.commit({"scripts/ci/harbor-vulnerability-exporter-test.py": "changed",
                            scope.CATALOG: self.catalog(["a", "b2", "c"])})
        self.assertEqual(scope.select(self.root, self.base, head), [1])

    def test_mixed_verifier_and_catalog_change_verifies_everything(self):
        head = self.commit({"scripts/ci/harbor-publish.sh": "new", scope.CATALOG: self.catalog(["a", "b2", "c"])})
        self.assertEqual(scope.select(self.root, self.base, head), [0, 1, 2])

    def test_non_catalog_change_falls_back_to_all(self):
        head = self.commit({"README.md": "changed", scope.CATALOG: self.catalog(["a", "b", "c"])})
        self.assertEqual(scope.select(self.root, self.base, head), [0, 1, 2])

    def test_schedule_missing_base_non_parent_and_no_change_fall_back(self):
        child = self.commit({"README.md": "first"})
        unrelated = self.commit({"README.md": "second"})
        self.assertEqual(scope.select(self.root, "", unrelated), [0, 1, 2])
        self.assertEqual(scope.select(self.root, "f" * 40, unrelated), [0, 1, 2])
        self.assertEqual(scope.select(self.root, self.base, unrelated), [0, 1, 2])
        self.assertEqual(scope.select(self.root, child, unrelated), [0, 1, 2])
        self.assertEqual(scope.select(self.root, unrelated, unrelated), [0, 1, 2])

    def test_invalid_prior_catalog_falls_back(self):
        (self.root / scope.CATALOG).write_text("not json")
        self.git("add", scope.CATALOG)
        self.git("commit", "-qm", "invalid prior")
        prior = self.git("rev-parse", "HEAD")
        head = self.commit({scope.CATALOG: self.catalog(["a", "b", "c"])})
        self.assertEqual(scope.select(self.root, prior, head), [0, 1, 2])

    def test_invalid_current_catalog_is_fatal(self):
        head = self.commit({scope.CATALOG: "not json"})
        with self.assertRaisesRegex(ValueError, "invalid current"):
            scope.select(self.root, self.base, head)

    def test_duplicate_or_missing_current_source_is_fatal(self):
        for document in ('{"images":[{"source":"a"},{"source":"a"}]}',
                         '{"images":[{"alias":"missing source"}]}'):
            with self.subTest(document=document):
                head = self.commit({scope.CATALOG: document})
                with self.assertRaisesRegex(ValueError, "invalid current"):
                    scope.select(self.root, self.base, head)

    def test_invalid_prior_duplicates_fall_back(self):
        self.base = self.commit({scope.CATALOG: '{"images":[{"source":"a"},{"source":"a"}]}'})
        head = self.commit({scope.CATALOG: self.catalog(["a", "b"])})
        self.assertEqual(scope.select(self.root, self.base, head), [0, 1])


if __name__ == "__main__":
    unittest.main()

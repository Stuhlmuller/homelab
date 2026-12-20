#!/usr/bin/env python3
"""Exercise shared app generation and deployment selection without remote state."""

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FILTERS = ROOT / "scripts/ci/terragrunt-filter-base.sh"


def run(*args, cwd, input=None):
    result = subprocess.run(args, cwd=cwd, input=input, text=True, capture_output=True)
    if result.returncode:
        raise AssertionError(f"{' '.join(map(str, args))}\n{result.stdout}{result.stderr}")
    return result.stdout.strip()


def unit(name, group="argocd-apps", values="defaults = local.argocd_defaults", config=False):
    unit_values = (
        f'read_terragrunt_config("${{get_terragrunt_dir()}}/{name}/stack.hcl").inputs'
        if config else "{\n    " + values + "\n  }"
    )
    return f'''unit "{name}" {{
  source = "./terragrunt-catalog/units/live/argocd-app"
  path = "live/{group}/{name}"
  no_dot_terragrunt_stack = true
  values = {unit_values}
}}
'''


def commit_fixture(root):
    run("git", "add", ".", cwd=root)
    run("git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
        "-c", "commit.gpgsign=false", "commit", "-qm", "fixture", cwd=root)
    return run("git", "rev-parse", "HEAD", cwd=root)


class StackSelectionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.seed = Path(temporary.name)
        (cls.seed / "IaC").mkdir()
        (cls.seed / "IaC/root.hcl").write_text("inputs = {}\n")
        for name in ("homelab/account.hcl", "homelab/us-west-2/region.hcl"):
            source = ROOT / "IaC" / name
            target = cls.seed / "IaC" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
        stack = cls.seed / "IaC/terragrunt.stack.hcl"
        cls.locals = 'locals { argocd_defaults = { project = "homelab" } }\n'
        cls.apps = unit("kept") + unit("retired")
        cls.azure = unit("identity", "azuread-applications", "name = \"identity\"")
        cls.operator = unit("operator", "../operator", "name = \"operator\"")
        # Operator paths are explicit too, but never workflow retirement targets.
        cls.operator = cls.operator.replace("live/../operator/", "operator/")
        stack.write_text(cls.locals + cls.apps + cls.azure + cls.operator)
        run("git", "init", "-q", cwd=cls.seed)
        cls.base = commit_fixture(cls.seed)

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "repository"
        shutil.copytree(self.seed, self.root)
        self.stack = self.root / "IaC/terragrunt.stack.hcl"

    def commit(self):
        return commit_fixture(self.root)

    def shell(self, command, head="HEAD"):
        return run("bash", "-euo", "pipefail", "-c", '''
source "$1"
TERRAGRUNT_EFFECTIVE_FILTER_BASE_REF="$2"
TERRAGRUNT_EFFECTIVE_FILTER_HEAD_REF="$3"
APPLY_BASE_SHA="$2"
APPLY_HEAD_SHA="$3"
eval "$4"
''', "fixture", str(FILTERS), self.base, head, command, cwd=self.root)

    def prepared(self, head, overrides=None, cwd=None):
        environment = {key: value for key, value in os.environ.items()
                       if not key.startswith(("GITHUB_", "APPLY_", "TERRAGRUNT_"))}
        environment.update(CI="true", GITHUB_EVENT_NAME="pull_request",
                           GITHUB_BASE_REF="main", GITHUB_SHA=head)
        environment.update(overrides or {})
        return subprocess.run(["bash", "-euo", "pipefail", "-c", '''
source "$1"
prepare_terragrunt_filter_base
printf 'base=%s\\n' "$TERRAGRUNT_EFFECTIVE_FILTER_BASE_REF"
terragrunt_deleted_unit_paths
''', "fixture", str(FILTERS)], cwd=cwd or self.root, env=environment,
            capture_output=True, text=True)

    def diverged_pr(self):
        run("git", "checkout", "-qb", "pr", cwd=self.root)
        self.stack.write_text(self.locals + unit("kept") + self.azure + self.operator)
        self.commit()
        run("git", "checkout", "-qb", "preview", self.base, cwd=self.root)
        run("git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
            "-c", "commit.gpgsign=false", "merge", "--no-ff", "-qm", "PR preview", "pr", cwd=self.root)
        preview = run("git", "rev-parse", "HEAD", cwd=self.root)
        run("git", "checkout", "-qb", "new-main", self.base, cwd=self.root)
        self.stack.write_text(self.stack.read_text() + unit("main-only"))
        main = self.commit()
        run("git", "update-ref", "refs/remotes/origin/main", main, cwd=self.root)
        return preview, main

    def test_pr_uses_common_ancestor_without_retiring_main_only_addition(self):
        preview, _ = self.diverged_pr()
        result = self.prepared(preview)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(),
                         [f"base={self.base}", "IaC/live/argocd-apps/retired"])

    def test_pr_explicit_filter_and_apply_bases_remain_exact(self):
        preview, main = self.diverged_pr()
        for variable in ("TERRAGRUNT_FILTER_BASE_SHA", "APPLY_BASE_SHA"):
            with self.subTest(variable=variable):
                result = self.prepared(preview, {variable: main})
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.splitlines(), [f"base={main}",
                                 "IaC/live/argocd-apps/main-only", "IaC/live/argocd-apps/retired"])

    def test_pr_without_base_advance_preserves_real_retirement(self):
        self.stack.write_text(self.locals + unit("kept") + self.azure + self.operator)
        head = self.commit()
        run("git", "update-ref", "refs/remotes/origin/main", self.base, cwd=self.root)
        result = self.prepared(head)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(),
                         [f"base={self.base}", "IaC/live/argocd-apps/retired"])

    def test_apply_keeps_last_successful_base_across_two_retirements(self):
        self.stack.write_text(self.stack.read_text() + unit("main-only"))
        applied = self.commit()
        self.stack.write_text(self.locals + unit("kept") + unit("main-only") + self.azure + self.operator)
        self.commit()
        self.stack.write_text(self.locals + unit("kept") + self.azure + self.operator)
        head = self.commit()
        result = self.prepared(head, {"GITHUB_EVENT_NAME": "workflow_dispatch",
                                    "APPLY_BASE_SHA": applied, "APPLY_HEAD_SHA": head})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), [f"base={applied}",
                         "IaC/live/argocd-apps/main-only", "IaC/live/argocd-apps/retired"])

    def test_pr_missing_base_fails_before_export_or_checkout(self):
        result = self.prepared(self.base)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn("refusing", result.stderr)
        self.assertEqual(run("git", "rev-parse", "HEAD", cwd=self.root), self.base)

    def test_pr_shallow_history_with_both_tips_present_fails_closed(self):
        self.stack.write_text(self.locals + unit("kept") + self.azure + self.operator)
        head = self.commit()
        with tempfile.TemporaryDirectory() as directory:
            shallow = Path(directory) / "shallow"
            run("git", "clone", "--quiet", "--depth=1", self.root.resolve().as_uri(), str(shallow), cwd=self.root)
            run("git", "fetch", "--quiet", "--depth=1", "origin",
                f"{self.base}:refs/remotes/origin/main", cwd=shallow)
            self.assertEqual(run("git", "rev-parse", "--is-shallow-repository", cwd=shallow), "true")
            run("git", "cat-file", "-e", self.base, cwd=shallow)
            run("git", "cat-file", "-e", head, cwd=shallow)
            result = self.prepared(head, cwd=shallow)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "")
            self.assertIn("common ancestor", result.stderr)

    def test_current_stack_is_checked_before_commit(self):
        self.stack.write_text(self.stack.read_text() + unit("new-app"))
        paths = self.shell("terragrunt_stack_unit_paths < IaC/terragrunt.stack.hcl").splitlines()
        self.assertIn("IaC/live/argocd-apps/new-app", paths)
        self.assertNotIn("IaC/live/argocd-apps/new-app",
                         self.shell("terragrunt_stack_unit_paths_at_ref HEAD").splitlines())

    def modern_stack(self):
        for app, identity in (("kept", "argocd"), ("retired", "argocd"),
                              ("identity", "azuread")):
            path = self.root / "IaC/homelab/us-west-2/apps" / app / "terragrunt.stack.hcl"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f'unit "{app}" {{\n  path = "{identity}"\n}}\n')
        self.stack.unlink()
        self.base = self.commit()

    def test_nested_inventory_matches_root(self):
        self.modern_stack()
        nested = "cd IaC/homelab/us-west-2/apps; "
        commands = ("terragrunt_stack_unit_paths_at_ref HEAD",
                    "terragrunt_deleted_unit_paths")
        for command in commands:
            self.assertEqual(self.shell(command), self.shell(nested + command))
        (self.root / "IaC/homelab/us-west-2/apps/retired/terragrunt.stack.hcl").unlink()
        head = self.commit()
        self.assertEqual(self.shell(nested + "terragrunt_deleted_unit_paths", head),
                         "IaC/live/argocd-apps/retired")

    def test_invalid_inventory_never_means_no_deletions(self):
        self.modern_stack()
        for path in (self.root / "IaC/homelab/us-west-2").rglob("terragrunt.stack.hcl"):
            path.unlink()
        empty = self.commit()
        for base, head in ((self.base, empty), (empty, self.base),
                           (self.base, "missing-ref"), ("missing-ref", self.base)):
            with self.subTest(base=base, head=head):
                setup = (f'TERRAGRUNT_EFFECTIVE_FILTER_BASE_REF={base}; '
                         f'TERRAGRUNT_EFFECTIVE_FILTER_HEAD_REF={head}; '
                         f'APPLY_BASE_SHA={base}; APPLY_HEAD_SHA={head}; ')
                # Conditions deliberately suppress errexit inside the functions.
                self.assertEqual(self.shell(setup + 'if output=$(terragrunt_deleted_unit_paths); '
                                            'then exit 91; fi; printf "%s" "$output"'), "")

    def test_failed_git_reads_cannot_emit_partial_deletions(self):
        self.modern_stack()
        (self.root / "IaC/homelab/us-west-2/apps/retired/terragrunt.stack.hcl").unlink()
        head = self.commit()
        for pattern in ("*ls-tree*", "*show*identity/terragrunt.stack.hcl*", "*diff*--name-only*"):
            with self.subTest(pattern=pattern):
                inject = ('git() { case "$*" in ' + pattern + ') return 23;; esac; '
                          'command git "$@"; }; ')
                self.assertEqual(self.shell(inject + 'if output=$(terragrunt_deleted_unit_paths); '
                                            'then exit 92; fi; printf "%s" "$output"', head), "")

    def test_valid_empty_stack_inventory_is_not_a_read_failure(self):
        self.stack.write_text(self.locals)
        self.base = self.commit()
        self.assertEqual(self.shell("terragrunt_stack_unit_paths_at_ref HEAD"), "")
        self.assertEqual(self.shell("terragrunt_deleted_unit_paths"), "")
        self.modern_stack()
        for path in (self.root / "IaC/homelab/us-west-2").rglob("terragrunt.stack.hcl"):
            path.write_text("# valid empty stack\n")
        self.base = self.commit()
        self.assertEqual(self.shell("terragrunt_stack_unit_paths_at_ref HEAD"), "")
        self.assertEqual(self.shell("terragrunt_deleted_unit_paths"), "")

    def test_stack_and_file_retirement_are_deduplicated(self):
        path = self.root / "IaC/live/argocd-apps/retired/terragrunt.hcl"
        path.parent.mkdir(parents=True)
        path.write_text("# fixture\n")
        self.base = self.commit()
        path.unlink()
        self.stack.write_text(self.locals + unit("kept") + self.azure + self.operator)
        head = self.commit()
        self.assertEqual(self.shell("terragrunt_deleted_unit_paths", head),
                         "IaC/live/argocd-apps/retired")

    def test_shared_argocd_defaults_preserve_owned_state(self):
        self.stack.write_text(self.stack.read_text().replace('project = "homelab"',
                                                            'project = "homelab-workloads"'))
        head = self.commit()
        self.assertEqual(self.shell("terragrunt_deleted_unit_paths", head), "")

    def separate_app_configs(self):
        (self.root / "IaC/stack-defaults.hcl").write_text(self.locals)
        for name in ("kept", "retired"):
            path = self.root / "IaC/" / name / "stack.hcl"
            path.parent.mkdir(parents=True)
            path.write_text('''locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}
inputs = { defaults = local.shared.argocd_defaults }
''')
        self.stack.write_text(unit("kept", config=True) + unit("retired", config=True)
                              + self.azure + self.operator)

    def test_extracting_app_values_preserves_owned_units(self):
        self.separate_app_configs()
        head = self.commit()
        self.assertEqual(self.shell("terragrunt_stack_unit_paths_at_ref HEAD", head),
                         self.shell(f"terragrunt_stack_unit_paths_at_ref {self.base}", head))
        self.assertEqual(self.shell("terragrunt_deleted_unit_paths", head), "")

    def test_layout_move_keeps_all_owned_state_and_later_retirement(self):
        for app, unit_path in (("kept", "argocd"), ("retired", "argocd"),
                               ("identity", "azuread")):
            stack = self.root / "IaC/homelab/us-west-2/apps" / app / "terragrunt.stack.hcl"
            stack.parent.mkdir(parents=True)
            stack.write_text(f'unit "{app}" {{\n  path = "{unit_path}"\n}}\n')
        operator = self.root / "IaC/homelab/us-west-2/operator/terragrunt.stack.hcl"
        operator.parent.mkdir(parents=True)
        operator.write_text('unit "operator" {\n  path = "operator"\n}\n')
        self.stack.unlink()
        moved = self.commit()
        self.assertEqual(self.shell("terragrunt_deleted_unit_paths", moved), "")
        self.assertEqual(set(self.shell("terragrunt_stack_unit_paths_at_ref HEAD", moved).splitlines()),
                         set(self.shell(f"terragrunt_stack_unit_paths_at_ref {self.base}", moved).splitlines()))
        (self.root / "IaC/homelab/us-west-2/apps/retired/terragrunt.stack.hcl").unlink()
        removed = self.commit()
        self.base = moved
        self.assertEqual(self.shell("terragrunt_deleted_unit_paths", removed),
                         "IaC/live/argocd-apps/retired")
        for stack in (self.root / "IaC/homelab/us-west-2").rglob("terragrunt.stack.hcl"):
            stack.unlink()
        empty = self.commit()
        self.shell("! terragrunt_stack_unit_paths_at_ref HEAD", empty)

    def test_app_config_changes_preserve_owned_state(self):
        self.separate_app_configs()
        self.base = self.commit()
        path = self.root / "IaC/kept/stack.hcl"
        path.write_text(path.read_text().replace(
            "inputs = { defaults = local.shared.argocd_defaults }",
            'inputs = { defaults = local.shared.argocd_defaults, spec = { project = "workloads" } }'))
        head = self.commit()
        self.assertEqual(self.shell("terragrunt_deleted_unit_paths", head), "")

    def test_shared_defaults_file_changes_preserve_owned_state(self):
        self.separate_app_configs()
        self.base = self.commit()
        path = self.root / "IaC/stack-defaults.hcl"
        path.write_text(path.read_text().replace('project = "homelab"',
                                                 'project = "homelab-workloads"'))
        head = self.commit()
        self.assertEqual(self.shell("terragrunt_deleted_unit_paths", head), "")

    def test_removing_referenced_unit_retires_only_its_state(self):
        self.separate_app_configs()
        self.base = self.commit()
        self.stack.write_text(unit("kept", config=True) + self.azure + self.operator)
        (self.root / "IaC/retired/stack.hcl").unlink()
        head = self.commit()
        self.assertEqual(self.shell("terragrunt_deleted_unit_paths", head),
                         "IaC/live/argocd-apps/retired")

    def test_removing_unit_retires_only_that_workflow_owned_state(self):
        self.stack.write_text(self.locals + unit("kept") + self.azure)
        head = self.commit()
        self.assertEqual(self.shell("terragrunt_deleted_unit_paths", head),
                         "IaC/live/argocd-apps/retired")

    def test_targeted_retirement_selects_only_a_removed_application(self):
        retired = "IaC/live/argocd-apps/retired"
        setup = f"deleted='IaC/live/azuread-applications/identity\n{retired}'\n"
        self.assertEqual(self.shell(setup + 'terragrunt_retired_argocd_app_path retired "$deleted"'), retired)
        for name in ("kept", "retired/../kept", "identity"):
            with self.subTest(name=name), self.assertRaisesRegex(AssertionError, "Unknown deleted Argo CD Application"):
                self.shell(setup + f'terragrunt_retired_argocd_app_path "{name}" "$deleted"')

    def test_media_retirement_requires_confirmed_bucket_absence(self):
        for account, location, status, accepted in [
            ("716182248480", "null", 0, False),
            ("716182248480", "(AccessDenied)", 254, False),
            ("111111111111", "(NoSuchBucket)", 254, False),
            ("716182248480", "(NoSuchBucket)", 254, True),
        ]:
            with self.subTest(account=account, location=location):
                command = f'''aws() {{
                    if [[ "$1 $2" == "sts get-caller-identity" ]]; then echo {account}; return; fi
                    [[ "$*" == "s3api get-bucket-location --region us-east-1 --expected-bucket-owner 716182248480 --bucket homelab-media-backups-716182248480-us-east-1" ]] || return 1
                    echo '{location}' >&2; return {status}
                }}
                kubectl() {{ return 0; }}
                terragrunt_reconcile_media_owners'''
                if accepted:
                    self.shell(command)
                else:
                    with self.assertRaisesRegex(AssertionError, "Unexpected AWS account|verified absence"):
                        self.shell(command)

    def test_media_retirement_binds_only_owned_workload_children(self):
        cron = {"kind": "CronJob", "apiVersion": "batch/v1", "metadata": {"uid": "cron", "name": "media-cloud-backup",
                "annotations": {"argocd.argoproj.io/tracking-id": "media-backup:batch/CronJob:media/media-cloud-backup"}},
                "spec": {"suspend": True, "jobTemplate": {"spec": {"template": {"spec": {"containers": [{"image": "pinned"}]}}}}}}
        cert = {"kind": "Certificate", "metadata": {"uid": "cert", "name": "media-restic", "annotations": {
                "argocd.argoproj.io/tracking-id": "media-backup:cert-manager.io/Certificate:media/media-restic"}},
                "spec": {"secretName": "media-restic", "issuerRef": {"name": "media-backup"}}}
        meta = {"uid": "child", "resourceVersion": "12", "name": "media-probe-example", "namespace": "media",
                "labels": {"app.kubernetes.io/name": "media-backup", "app.kubernetes.io/part-of": "homelab-media"}}
        container = {"image": "pinned", "command": ["/tools/busybox", "sh", "/script/backup.sh", "probe"]}
        job = {"kind": "Job", "metadata": meta, "spec": {"template": {"spec": {"containers": [container]}}},
               "status": {"conditions": [{"type": "Complete", "status": "True"}]}}
        doc = {"cron": cron, "cert": cert, "jobs": {"items": [job]}, "leaf": None}

        def evaluate():
            return self.shell("terragrunt_media_owner_patches <<'JSON'\n" + json.dumps(doc) + "\nJSON")

        patch = json.loads(evaluate())[0]["patch"]
        self.assertEqual([op["path"] for op in patch], ["/metadata/uid", "/metadata/resourceVersion", "/metadata/ownerReferences"])
        self.assertEqual(patch[-1]["value"][0]["uid"], "cron")
        meta["ownerReferences"] = patch[-1]["value"]
        self.assertEqual(json.loads(evaluate()), [])
        meta["ownerReferences"] = [{"uid": "another"}]
        with self.assertRaisesRegex(AssertionError, "foreign owner"):
            evaluate()
        meta.pop("ownerReferences")
        container["image"] = "unrelated"
        with self.assertRaisesRegex(AssertionError, "unexpected or unfinished"):
            evaluate()

    def test_kiali_teardown_requires_custom_resource_and_server_absence(self):
        setup = '''kubectl() {
  [[ "$*" == "--request-timeout=15s -n monitoring get kialis.kiali.io/kiali deployment.apps/kiali service/kiali --ignore-not-found -o name" ]] || return 95
  printf '%s' "$remaining"
}
'''
        self.shell(setup + "remaining='' terragrunt_kiali_teardown_complete")
        for resource in ("kiali.kiali.io/kiali", "deployment.apps/kiali", "service/kiali"):
            with self.subTest(resource=resource), self.assertRaisesRegex(AssertionError, "still exist"):
                self.shell(setup + f'remaining="{resource}" terragrunt_kiali_teardown_complete')
        with self.assertRaisesRegex(AssertionError, "Unable to verify Kiali teardown"):
            self.shell("kubectl() { return 23; }; terragrunt_kiali_teardown_complete")

    def test_retirement_guard_protects_cordium_claims_from_cascade(self):
        kubectl = '''kubectl() {
  case "$*" in
    "--request-timeout=15s get namespace cordium -o json") cat namespace.json ;;
    "--request-timeout=15s -n cordium get pvc -o json") cat claims.json ;;
    *) return 95 ;;
  esac
}
'''
        annotation = "argocd.argoproj.io/sync-options"
        namespace = {"kind": "Namespace", "metadata": {"name": "cordium", "annotations": {
            annotation: "Prune=false,Delete=false",
        }}}
        claim = {"kind": "PersistentVolumeClaim", "metadata": {"name": "workspace", "namespace": "cordium"}}

        def verify(protection=namespace, data=claim):
            (self.root / "namespace.json").write_text(json.dumps(protection))
            (self.root / "claims.json").write_text(json.dumps({"items": [data]}))
            self.shell(kubectl + "terragrunt_retirement_storage_preserved cordium")

        verify()
        unsafe_claims = [
            {**claim["metadata"], "ownerReferences": [{"kind": "ConfigMap"}]},
            {**claim["metadata"], "annotations": {
                "argocd.argoproj.io/tracking-id": "cordium:/PersistentVolumeClaim:cordium/workspace",
            }},
            {**claim["metadata"], "deletionTimestamp": "2026-12-03T06:00:00Z"},
        ]
        for metadata in unsafe_claims:
            with self.subTest(metadata=metadata), self.assertRaisesRegex(AssertionError, "retained namespace and claims"):
                verify(data={**claim, "metadata": metadata})
        with self.assertRaisesRegex(AssertionError, "retained namespace and claims"):
            verify(protection={**namespace, "metadata": {**namespace["metadata"], "annotations": {
                annotation: "Prune=false",
            }}})
        with self.assertRaisesRegex(AssertionError, "retained namespace and claims"):
            self.shell("kubectl() { return 23; }; terragrunt_retirement_storage_preserved cordium")

    def test_retirement_guard_requires_octelium_bound_volumes_to_be_retained(self):
        kubectl = '''kubectl() {
  case "$*" in
    "--request-timeout=15s -n $namespace get pvc -o json") cat claims.json ;;
    "--request-timeout=15s get pv -o json") cat volumes.json ;;
    *) return 95 ;;
  esac
}
'''
        for app, namespace in (("octelium-enterprise", "octelium"), ("octelium-cluster", "octelium"),
                               ("octelium-storage", "octelium-storage")):
            claim = {"metadata": {"name": "data", "uid": "data-uid", "namespace": namespace},
                     "status": {"phase": "Bound"}, "spec": {"volumeName": "volume"}}
            volume = {"metadata": {"name": "volume"}, "spec": {"persistentVolumeReclaimPolicy": "Retain",
                      "claimRef": claim["metadata"]}}

            def verify(volumes, claims):
                (self.root / "claims.json").write_text(json.dumps({"items": claims}))
                (self.root / "volumes.json").write_text(json.dumps({"items": volumes}))
                self.shell(kubectl + f"namespace={namespace} terragrunt_retirement_storage_preserved {app}")

            other_volume = {"metadata": {"name": "other"}, "spec": {"persistentVolumeReclaimPolicy": "Delete",
                            "claimRef": {"namespace": "unrelated"}}}
            with self.subTest(app=app):
                verify([volume, other_volume], [claim])
                verify([volume], [])
                verify([], [])
                wrong_uid = {**volume, "spec": {**volume["spec"], "claimRef": {**claim["metadata"], "uid": "other"}}}
                delete = {**volume, "spec": {**volume["spec"], "persistentVolumeReclaimPolicy": "Delete"}}
                terminating = {**volume, "metadata": {**volume["metadata"], "deletionTimestamp": "2026-12-03T06:00:00Z"}}
                for unsafe in ([], [wrong_uid], [delete], [terminating]):
                    with self.subTest(volumes=unsafe), self.assertRaisesRegex(AssertionError, "requires verified Retain"):
                        verify(unsafe, [claim])
                with self.assertRaisesRegex(AssertionError, "requires verified Retain"):
                    verify([delete], [])
        self.shell("kubectl() { return 95; }; terragrunt_retirement_storage_preserved unrelated")

    def test_targeted_retirement_plan_rejects_unrelated_changes_and_missing_finalizer(self):
        app = {
            "apiVersion": "argoproj.io/v1alpha1",
            "kind": "Application",
            "metadata": {"name": "retired", "namespace": "argocd"},
        }
        live = {**app, "metadata": {
            **app["metadata"], "finalizers": ["resources-finalizer.argocd.argoproj.io"],
        }}
        change = {
            "address": "kubernetes_manifest.this", "mode": "managed", "type": "kubernetes_manifest",
            "change": {"actions": ["delete"], "before": {"manifest": app, "object": app}},
        }
        plan = self.root / "plan.json"

        def verify(changes, live_application, valid):
            plan.write_text(json.dumps({"resource_changes": changes}))
            cmd = f"terragrunt_retired_argocd_app_plan retired '{json.dumps(live_application)}' plan.json"
            if valid:
                self.shell(cmd)
            else:
                with self.assertRaises(AssertionError):
                    self.shell(cmd)

        verify([change], live, True)
        verify([change], None, True)
        verify([], None, True)
        verify([], live, False)
        verify([change], app, False)
        verify([change, {**change, "address": "kubernetes_manifest.other"}], live, False)
        verify([{**change, "change": {**change["change"], "actions": ["delete", "create"]}}], live, False)
        verify([change], {**live, "metadata": {**live["metadata"], "name": "other"}}, False)

    def test_deleted_app_preserves_backend_and_state_encryption_contract(self):
        for name in ("root.hcl", "kubernetes-provider.hcl"):
            shutil.copyfile(ROOT / "IaC" / name, self.root / "IaC" / name)
        # Distinct fixture settings prove deletion follows state encryption,
        # never the runtime-secret key or its region.
        root = self.root / "IaC/root.hcl"
        root.write_text(root.read_text().replace("alias/homelab-opentofu", "alias/fixture-state")
                        .replace('state_region       = "us-east-1"', 'state_region       = "us-east-2"'))
        self.stack.write_text(self.locals + unit("kept") + self.azure)
        head = self.commit()
        self.shell('terragrunt_create_deleted_unit_destroy_stack "$PWD/destroy" '
                   'IaC/live/argocd-apps/retired', head)
        rendered = json.loads(run("terragrunt", "--log-disable", "render", "--json",
                                  "--write=false", "--no-color",
                                  cwd=self.root / "destroy/IaC/live/argocd-apps/retired"))
        self.assertEqual(rendered["remote_state"]["config"]["key"],
                         "IaC/homelab/live/argocd-apps/retired/terraform.tfstate")
        generated = rendered["generate"]["deleted_unit_destroy_config"]["contents"]
        self.assertNotIn("encryption {", generated)
        self.assertEqual(rendered["remote_state"]["encryption"], {
            "key_provider": "aws_kms", "kms_key_id": "alias/fixture-state",
            "key_spec": "AES_256", "region": "us-east-2", "enforced": True,
            "encrypted_metadata_alias": "key_provider.aws_kms.main"})
        self.assertNotIn("alias/aws/ssm", json.dumps(rendered["remote_state"]["encryption"]))
        # Capture actual generation without invoking S3/KMS or installing providers.
        capture = self.root / "retired-backend.txt"
        shim = self.root / "capture-tofu"
        shim.write_text("#!/usr/bin/env python3\nimport pathlib,sys\n"
                        "if any('version' in a for a in sys.argv):\n"
                        " print('OpenTofu v1.11.8')\n"
                        "else:\n"
                        f" pathlib.Path({str(capture)!r}).write_text(pathlib.Path('backend.tf').read_text())\n")
        shim.chmod(0o755)
        run("terragrunt", "--log-disable", "run", "--tf-path", str(shim),
            "--download-dir", str(self.root / "retired-cache"), "--", "init", "-backend=false",
            cwd=self.root / "destroy/IaC/live/argocd-apps/retired")
        backend = capture.read_text()
        self.assertIn('key_provider "aws_kms" "default"', backend)
        self.assertIn('encrypted_metadata_alias = "key_provider.aws_kms.main"', backend)
        self.assertIn('"alias/fixture-state"', backend)
        self.assertIn('"us-east-2"', backend)
        self.assertEqual(backend.count("enforced = true"), 2)
        self.assertEqual(backend.count("encryption {"), 1)



class SharedAppTemplateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temporary.name).resolve() / "IaC"
        cls.root.mkdir()
        run("git", "init", "-q", cwd=cls.root.parent)
        for name in ("homelab/account.hcl", "homelab/us-west-2/region.hcl"):
            source = ROOT / "IaC" / name
            target = cls.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
        cls.addClassCleanup(cls.temporary.cleanup)
        # Keep real backend key derivation; render does not initialize the backend.
        shutil.copyfile(ROOT / "IaC/root.hcl", cls.root / "root.hcl")
        shutil.copyfile(ROOT / "IaC/kubernetes-provider.hcl", cls.root / "kubernetes-provider.hcl")
        shutil.copytree(ROOT / "IaC/terragrunt-catalog/units/live/argocd-app",
                        cls.root / "terragrunt-catalog/units/live/argocd-app")
        shutil.copyfile(ROOT / "IaC/stack-defaults.hcl", cls.root / "stack-defaults.hcl")
        overrides = '''defaults = local.shared.argocd_defaults
    dependencies = ["../../sparse-app/argocd"]
    metadata = {
      labels = { "app.kubernetes.io/part-of" = "fixture" }
      annotations = { "example.invalid/reviewed" = "true" }
    }
    spec = {
      project = "homelab-workloads"
      destination = { namespace = "shared" }
      sources = [{
        repoURL = "https://charts.example.invalid"
        chart = "fixture"
        targetRevision = "1.2.3"
      }]
      syncPolicy = {
        automated = { enabled = false, prune = false }
        retry = { limit = "1", backoff = { duration = "1m" } }
        syncOptions = ["ServerSideApply=true"]
      }
      ignoreDifferences = [{ kind = "Secret", jsonPointers = ["/data"] }]
    }'''
        for name, inputs in (("sparse-app", "defaults = local.shared.argocd_defaults"),
                             ("override-app", overrides)):
            path = cls.root / "homelab/us-west-2/apps" / name / "stack.hcl"
            path.parent.mkdir(parents=True)
            path.write_text('''locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}
inputs = {
''' + inputs + "\n}\n")
        for name in ("sparse-app", "override-app"):
            (cls.root / "homelab/us-west-2/apps" / name / "terragrunt.stack.hcl").write_text(f'''unit "{name}" {{
  source = "${{dirname(find_in_parent_folders("root.hcl"))}}/terragrunt-catalog/units/live/argocd-app"
  path = "argocd"
  no_dot_terragrunt_stack = true
  values = read_terragrunt_config("${{get_terragrunt_dir()}}/stack.hcl").inputs
}}
''')
        run("terragrunt", "--log-disable", "stack", "generate", cwd=cls.root)

    def test_iac_discovery_excludes_catalog_templates(self):
        shutil.copyfile(ROOT / "IaC/.terragrunt-filters", self.root / ".terragrunt-filters")
        args = ("terragrunt", "--log-disable", "find", "--filter", "type=unit", "--json")
        unfiltered = json.loads(run(*args, "--no-filters-file", cwd=self.root))
        expected = [unit for unit in unfiltered if not unit["path"].startswith("terragrunt-catalog/")]
        self.assertTrue(expected)
        self.assertLess(len(expected), len(unfiltered))
        self.assertEqual(json.loads(run(*args, cwd=self.root)), expected)

    def test_repeat_generation_and_clean_preserve_source_configs(self):
        paths = [self.root / "stack-defaults.hcl",
                 *self.root.glob("homelab/us-west-2/apps/*/stack.hcl"),
                 *self.root.glob("homelab/us-west-2/apps/*/terragrunt.stack.hcl")]
        before = {path: path.read_bytes() for path in paths}
        run("terragrunt", "--log-disable", "stack", "generate", cwd=self.root)
        run("terragrunt", "--log-disable", "stack", "generate", "--source-update", cwd=self.root)
        run("terragrunt", "--log-disable", "stack", "clean", cwd=self.root)
        self.assertEqual(before, {path: path.read_bytes() for path in paths})
        self.assertEqual(self.render("sparse-app")["inputs"]["manifest"]["metadata"]["name"],
                         "sparse-app")

    def render(self, name):
        return json.loads(run("terragrunt", "--log-disable", "render", "--json",
                              "--write=false", "--no-color",
                              cwd=self.root / "homelab/us-west-2/apps" / name / "argocd"))

    def test_sparse_app_inherits_a_complete_application_and_stable_state_path(self):
        rendered = self.render("sparse-app")
        manifest = rendered["inputs"]["manifest"]
        self.assertEqual(manifest["apiVersion"], "argoproj.io/v1alpha1")
        self.assertEqual(manifest["kind"], "Application")
        self.assertEqual(manifest["metadata"], {
            "name": "sparse-app", "namespace": "argocd",
            "labels": {"app.kubernetes.io/managed-by": "terragrunt",
                       "app.kubernetes.io/part-of": "homelab"},
        })
        self.assertEqual(manifest["spec"]["destination"], {
            "name": "", "server": "https://kubernetes.default.svc", "namespace": "sparse-app",
        })
        self.assertEqual(manifest["spec"]["sources"], [{
            "repoURL": "https://github.com/Stuhlmuller/homelab.git", "targetRevision": "main",
            "path": "clusters/homelab/apps/sparse-app",
        }])
        self.assertEqual(manifest["spec"]["syncPolicy"]["automated"], {
            "allowEmpty": False, "enabled": True, "prune": True, "selfHeal": True,
        })
        self.assertEqual(rendered["remote_state"]["config"]["key"],
                         "IaC/homelab/live/argocd-apps/sparse-app/terraform.tfstate")
        self.assertFalse((self.root / "homelab/us-west-2/apps/sparse-app/.terragrunt-stack").exists())

    def test_backend_state_mapping_compatibility(self):
        mappings = {
            "homelab/us-west-2/apps/fleet/azuread": "live/azuread-applications/fleet",
            "homelab/us-west-2/apps/fleet/pilot-user": "live/azuread-applications/fleet-pilot-user",
            "homelab/us-west-2/apps/grafana/azuread": "live/azuread-applications/grafana",
            "homelab/us-west-2/apps/octelium/azuread": "live/azuread-applications/octelium",
            "homelab/us-west-2/apps/langfuse/blob-storage": "live/langfuse-blob-storage",
            "homelab/us-west-2/apps/example/argocd": "live/argocd-apps/example",
            "homelab/us-west-2/apps/example/extra": "homelab/us-west-2/apps/example/extra",
            "homelab/us-west-2/apps/fleet/argocd": "live/argocd-apps/fleet",
            "homelab/us-west-2/shared/aws-ssm-parameters": "live/aws-ssm-parameters",
            "homelab/us-west-2/operator/example": "operator/example",
            "homelab/us-west-2/bootstrap/example": "bootstrap/example",
            "live/argocd-apps/retired": "live/argocd-apps/retired",
            "legacy": "legacy",
        }
        for unit_path, state_path in mappings.items():
            with self.subTest(unit_path=unit_path):
                target = self.root / unit_path
                target.mkdir(parents=True, exist_ok=True)
                (target / "terragrunt.hcl").write_text(
                    'include "root" { path = find_in_parent_folders("root.hcl") }\n')
                rendered = json.loads(run("terragrunt", "--log-disable", "render", "--json",
                                          "--write=false", "--no-color", cwd=target))
                self.assertEqual(rendered["remote_state"]["config"]["key"],
                                 f"IaC/homelab/{state_path}/terraform.tfstate")

    def test_oidc_retirement_preserves_backend_address_and_existing_callers(self):
        target = self.root / "homelab/us-west-2/apps/octelium/azuread"
        target.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / "IaC/terragrunt-catalog/units/live/azuread-applications/oidc/terragrunt.hcl",
                        target / "terragrunt.hcl")
        for inputs, module in (("", "azuread-oidc-application"),
                               ("retired_identity = true\n", "azuread-oidc-tombstones")):
            with self.subTest(module=module):
                (target / "terragrunt.values.hcl").write_text(
                    inputs + 'sso_parameters = {"/homelab/octelium/entra/client-id" = {description = "Fixture"}}\n')
                rendered = json.loads(run("terragrunt", "--log-disable", "render", "--json",
                                          "--write=false", "--no-color", cwd=target))
                self.assertTrue(rendered["terraform"]["source"].endswith("/" + module))
                self.assertNotIn("retired_identity", rendered["inputs"])
                self.assertEqual(rendered["remote_state"]["config"]["key"],
                                 "IaC/homelab/live/azuread-applications/octelium/terraform.tfstate")

    def test_public_tunnel_parameters_can_bootstrap_without_legacy_credentials(self):
        target = self.root / "homelab/us-west-2/shared/aws-ssm-parameters"
        target.mkdir(parents=True, exist_ok=True)
        source = ROOT / "IaC/terragrunt-catalog/units/live/aws-ssm-parameters/terragrunt.hcl"
        shutil.copyfile(source, target / "terragrunt.hcl")
        rendered = json.loads(run("terragrunt", "--log-disable", "render", "--json",
                                  "--write=false", "--no-color", cwd=target))
        parameters = rendered["inputs"]["parameters"]
        for suffix in ("cloudflare-tunnel-credentials-json", "cloudflare-tunnel-id"):
            with self.subTest(suffix=suffix):
                destination = parameters[f"/homelab/public-tunnel/{suffix}"]
                self.assertEqual(destination["write_only"], {"version": 1})
                self.assertEqual(destination["initial_value"], "REPLACE_ME")
                self.assertIn(f"/homelab/octelium/{suffix}", parameters)

    def test_harbor_proxy_reader_parameters_are_declared_for_external_secrets(self):
        target = self.root / "homelab/us-west-2/shared/aws-ssm-parameters"
        target.mkdir(parents=True, exist_ok=True)
        source = ROOT / "IaC/terragrunt-catalog/units/live/aws-ssm-parameters/terragrunt.hcl"
        shutil.copyfile(source, target / "terragrunt.hcl")
        rendered = json.loads(run("terragrunt", "--log-disable", "render", "--json",
                                  "--write=false", "--no-color", cwd=target))
        parameters = rendered["inputs"]["parameters"]
        for project in ("proxy-dockerhub", "proxy-ghcr", "proxy-quay"):
            name = f"/homelab/harbor/{project}-pull-password"
            with self.subTest(parameter=name):
                parameter = parameters[name]
                self.assertTrue(parameter.get("reader_access", True))
                self.assertEqual(parameter["generated"], {
                    "length": 32, "special": False, "prefix": "Aa1",
                })

    def test_scope_settings_follow_unit_ancestors(self):
        scope = self.root / "other"
        target = scope / "eu-west-1"
        path = target / "service"
        path.mkdir(parents=True, exist_ok=True)
        (scope / "account.hcl").write_text(
            'locals {\n account_name = "other"\n default_tags = { Project = "other" }\n}\n')
        (target / "region.hcl").write_text('locals { aws_region = "eu-west-1" }\n')
        (path / "terragrunt.hcl").write_text(
            'include "root" {\n path = find_in_parent_folders("root.hcl")\n expose = true\n}\n'
            'inputs = { region = include.root.locals.aws_region }\n')
        rendered = json.loads(run("terragrunt", "--log-disable", "render", "--json",
                                  "--write=false", "--no-color", cwd=path))
        self.assertEqual(rendered["inputs"]["region"], "eu-west-1")
        self.assertEqual(rendered["remote_state"]["config"]["key"],
                         "IaC/other/other/eu-west-1/service/terraform.tfstate")
        self.assertNotIn("aws_region", self.render("sparse-app")["inputs"])
        self.assertNotIn("tags", self.render("sparse-app")["inputs"])

    def test_new_app_unit_cannot_share_application_state(self):
        path = self.root / "homelab/us-west-2/apps/sparse-app/extra/argocd"
        path.mkdir(parents=True, exist_ok=True)
        (path / "terragrunt.hcl").write_text(
            'include "root" { path = find_in_parent_folders("root.hcl") }\n')
        rendered = json.loads(run("terragrunt", "--log-disable", "render", "--json",
                                  "--write=false", "--no-color", cwd=path))
        self.assertEqual(rendered["remote_state"]["config"]["key"],
                         "IaC/homelab/homelab/us-west-2/apps/sparse-app/extra/argocd/terraform.tfstate")
        self.assertNotEqual(rendered["remote_state"]["config"]["key"],
                            self.render("sparse-app")["remote_state"]["config"]["key"])

    def test_overrides_preserve_siblings_and_replace_lists(self):
        rendered = self.render("override-app")
        manifest = rendered["inputs"]["manifest"]
        self.assertEqual(manifest["metadata"]["labels"], {
            "app.kubernetes.io/managed-by": "terragrunt", "app.kubernetes.io/part-of": "fixture",
        })
        self.assertEqual(manifest["metadata"]["annotations"], {"example.invalid/reviewed": "true"})
        self.assertEqual(manifest["spec"]["project"], "homelab-workloads")
        self.assertEqual(manifest["spec"]["destination"], {
            "name": "", "server": "https://kubernetes.default.svc", "namespace": "shared",
        })
        self.assertEqual(manifest["spec"]["sources"], [{
            "repoURL": "https://charts.example.invalid", "chart": "fixture", "targetRevision": "1.2.3",
        }])
        self.assertEqual(manifest["spec"]["syncPolicy"], {
            "automated": {"allowEmpty": False, "enabled": False, "prune": False, "selfHeal": True},
            "retry": {"limit": "1", "backoff": {"duration": "1m", "factor": "2", "maxDuration": "2m"}},
            "syncOptions": ["ServerSideApply=true"],
        })
        self.assertEqual(manifest["spec"]["ignoreDifferences"],
                         [{"kind": "Secret", "jsonPointers": ["/data"]}])
        self.assertEqual(rendered["dependencies"]["paths"],
                         [str(self.root / "homelab/us-west-2/apps/override-app/argocd/../../sparse-app/argocd")])


if __name__ == "__main__":
    unittest.main()

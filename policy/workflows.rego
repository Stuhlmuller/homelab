package main

import rego.v1

deny contains msg if {
	events := workflow_events
	has_event(events, "pull_request_target")
	not native_receipt_provenance_workflow
	name := object.get(input, "name", "<unnamed workflow>")
	msg := sprintf("workflow %q must not use pull_request_target for infrastructure checks", [name])
}

deny contains msg if {
	permissions := object.get(input, "permissions", {})
	is_string(permissions)
	permissions == "write-all"
	msg := "workflow-wide write-all permissions are forbidden"
}

deny contains msg if {
	jobs := object.get(input, "jobs", {})
	some job_name, job in jobs
	permissions := object.get(job, "permissions", {})
	is_string(permissions)
	permissions == "write-all"
	msg := sprintf("workflow job %q must not use write-all permissions", [job_name])
}

deny contains msg if {
	permissions := object.get(input, "permissions", {})
	is_object(permissions)
	some permission, value in permissions
	value == "write"
	msg := sprintf("workflow-wide %q write permission is forbidden; scope it to one non-live job", [permission])
}

deny contains msg if {
	jobs := object.get(input, "jobs", {})
	some job_name, job in jobs
	uses := object.get(job, "uses", "")
	uses != ""
	external_action_reference(uses)
	not sha_pinned(uses)
	msg := sprintf("reusable workflow job %q must pin external workflow references to a full commit SHA", [job_name])
}

deny contains msg if {
	jobs := object.get(input, "jobs", {})
	some job_name, job in jobs
	steps := object.get(job, "steps", [])
	some index
	step := steps[index]
	uses := object.get(step, "uses", "")
	uses != ""
	external_action_reference(uses)
	not sha_pinned(uses)
	msg := sprintf("workflow job %q step %d must pin external action references to a full commit SHA", [job_name, index])
}

deny contains msg if {
	jobs := object.get(input, "jobs", {})
	some job_name, job in jobs
	steps := object.get(job, "steps", [])
	some index
	step := steps[index]
	uses := object.get(step, "uses", "")
	startswith(uses, "docker://")
	not docker_action_digest_pinned(uses)
	msg := sprintf("workflow job %q step %d must pin its Docker action image by SHA-256 digest", [job_name, index])
}

deny contains msg if {
	jobs := object.get(input, "jobs", {})
	some job_name, job in jobs
	image := job_container_image(job)
	not image_digest_pinned(image)
	msg := sprintf("workflow job %q must pin its container image by SHA-256 digest", [job_name])
}

deny contains msg if {
	jobs := object.get(input, "jobs", {})
	some job_name, job in jobs
	services := object.get(job, "services", {})
	some service_name, service in services
	image := object.get(service, "image", "")
	image != ""
	not image_digest_pinned(image)
	msg := sprintf("workflow job %q service %q must pin its image by SHA-256 digest", [job_name, service_name])
}

deny contains msg if {
	env := object.get(input, "env", {})
	some key, value in env
	credential_context_reference(value)
	msg := sprintf("workflow-level environment variable %q must not contain a credential; scope it to one step", [key])
}

deny contains msg if {
	jobs := object.get(input, "jobs", {})
	some job_name, job in jobs
	env := object.get(job, "env", {})
	some key, value in env
	credential_context_reference(value)
	msg := sprintf("workflow job %q environment variable %q must not contain a credential; scope it to one step", [job_name, key])
}

deny contains msg if {
	live_homelab_workflow
	not approved_cilium_route_preflight
	not approved_tailnet_harbor_mirror
	not approved_tailnet_kubernetes_workflow
	not approved_tailnet_harbor_publishers
	not workflow_step_env_has("OCTELIUM_AUTH_TOKEN")
	name := object.get(input, "name", "<unnamed workflow>")
	msg := sprintf("workflow %q touches live homelab access but does not provide an Octelium clientless access token", [name])
}

deny contains msg if {
	live_homelab_workflow
	not approved_cilium_route_preflight
	not approved_tailnet_harbor_mirror
	not approved_tailnet_kubernetes_workflow
	not approved_tailnet_harbor_publishers
	value := workflow_env_value("KUBE_API_SERVER_URL")
	value != "https://kubernetes-api-ci.stinkyboi.com"
	name := object.get(input, "name", "<unnamed workflow>")
	msg := sprintf("workflow %q must reach Kubernetes through the Octelium clientless endpoint", [name])
}

deny contains msg if {
	jobs := object.get(input, "jobs", {})
	some job_name, job in jobs
	steps := object.get(job, "steps", [])
	some index
	run := object.get(steps[index], "run", "")
	sensitive_command_run(run)
	not offline_role_tests(steps[index])
	not private_live_output(run)
	not visible_apply_diagnostic(run)
	msg := sprintf("workflow job %q step %d must withhold sensitive command output from public logs", [job_name, index])
}

deny contains msg if {
	jobs := object.get(input, "jobs", {})
	some job_name, job in jobs
	job_sensitive_command(job)
	permissions := object.get(job, "permissions", {})
	some permission, value in permissions
	value == "write"
	permission != "id-token"
	msg := sprintf("live workflow job %q must not have %q write permission", [job_name, permission])
}

deny contains msg if {
	jobs := object.get(input, "jobs", {})
	some job_name, job in jobs
	job_sensitive_command(job)
	steps := object.get(job, "steps", [])
	some index
	step := steps[index]
	uses := object.get(step, "uses", "")
	some prefix in {"actions/upload-artifact@", "chainguard-actions/actions-upload-artifact@"}
	startswith(uses, prefix)
	not encrypted_harbor_diagnostic(job_name, job, step)
	not native_receipt_artifact(job_name, job, step)
	msg := sprintf("live workflow job %q step %d must not upload artifacts", [job_name, index])
}

deny contains msg if {
	object.get(input, "name", "") == "Platform Maintenance"
	not approved_platform_maintenance
	msg := "Platform maintenance requires exact protected stages, current-main verification, permissions, and script hash"
}

approved_platform_maintenance if {
	dispatch := object.get(workflow_events, "workflow_dispatch", {})
	count(object.keys(workflow_events)) == 1
	protected_workflow_run_settings
	count(dispatch.inputs) == 7
	dispatch.inputs.stage.options == ["inspect", "cilium-route-preflight", "cilium-evacuate-worker", "canary-admit", "canary-release", "qualify", "ownership-capture", "ownership-approve", "owned-cleanup", "talos-1.11.6", "talos-1.12.12", "talos-1.13.11", "talos-1.14.4", "kubernetes-1.35.9"]
	dispatch.inputs.cleanup_run_id.required == false
	dispatch.inputs.cleanup_run_id.type == "string"
	dispatch.inputs.expected_sha.required == true
	count(object.keys(input)) == 5
	input.permissions == {}
	input.env == {"KUBE_API_SERVER_URL": "https://kubernetes-api-ci.stinkyboi.com"}
	count(object.keys(input.jobs)) == 2
	static := input.jobs["static-policy"]
	count(object.keys(static)) == 4
	static.name == "Validate Platform Stage Source"
	static.permissions == {"actions": "read", "contents": "read"}
	static["runs-on"] == "ubuntu-24.04"
	count(static.steps) == 4
	count(object.keys(static.steps[0])) == 3
	static.steps[0].name == "Verify Dispatch Commit"
	static.steps[0].env == {"ACTUAL_SHA": "${{ github.sha }}", "EXPECTED_SHA": "${{ inputs.expected_sha }}", "RUN_STAGE": "${{ inputs.stage }}"}
	trim(static.steps[0].run, "\n") == platform_maintenance_dispatch_check
	static.steps[1] == platform_maintenance_static_checkout
	static.steps[2] == platform_maintenance_install_nix
	count(object.keys(static.steps[3])) == 3
	static.steps[3].env == platform_maintenance_static_env
	static.steps[3].name == "Run Static Checks"
	trim(static.steps[3].run, "\n") == platform_maintenance_static_checks
	job := input.jobs.maintenance
	count(object.keys(job)) == 9
	job.name == "Protected Platform Stage"
	job["timeout-minutes"] == 120
	job.needs == ["static-policy"]
	job["runs-on"] == "ubuntu-24.04"
	job.environment.name == "homelab-production"
	job.concurrency == {"group": "platform-maintenance-production", "cancel-in-progress": false}
	job.permissions == {"contents": "read", "id-token": "write"}
	job.if == "github.repository == 'Stuhlmuller/homelab'"
	count(job.steps) == 8
	verify := job.steps[0]
	verify.name == "Verify Current Main Commit Before Credentials"
	count(object.keys(verify)) == 3
	verify.env == {"ACTUAL_SHA": "${{ github.sha }}", "EXPECTED_SHA": "${{ inputs.expected_sha }}", "RUN_STAGE": "${{ inputs.stage }}", "GH_REPO": "${{ github.repository }}", "GH_TOKEN": "${{ github.token }}"}
	trim(verify.run, "\n") == platform_maintenance_owner_main_check
	job.steps[1] == platform_maintenance_private_checkout
	job.steps[2] == platform_maintenance_install_nix
	recheck := job.steps[3]
	recheck.name == "Recheck Current Main Commit Before AWS Credentials"
	count(object.keys(recheck)) == 3
	recheck.env == {"ACTUAL_SHA": "${{ github.sha }}", "EXPECTED_SHA": "${{ inputs.expected_sha }}", "GH_REPO": "${{ github.repository }}", "GH_TOKEN": "${{ github.token }}"}
	trim(recheck.run, "\n") == platform_maintenance_main_check
	job.steps[4] == platform_maintenance_aws_credentials
	job.steps[5] == object.union(octelium_tailnet_join, {"if": octelium_tailnet_platform_stages})
	run := job.steps[6]
	run.name == "Run Reviewed Platform Stage"
	job.steps[7] == octelium_tailnet_leave
	count(object.keys(run)) == 3
	run.env == platform_maintenance_private_env
	trim(run.run, "\n") == platform_maintenance_private_run
}

octelium_tailnet_platform_stages := "inputs.stage == 'inspect' || inputs.stage == 'cilium-route-preflight' || startsWith(inputs.stage, 'talos-') || startsWith(inputs.stage, 'kubernetes-')"

octelium_tailnet_join := {
	"name": "Join Production Tailnet for Octelium",
	"id": "octelium-tailnet",
	"env": {"TAILSCALE_AUTH_KEY": "${{ secrets.TAILSCALE_AUTH_KEY }}"},
	"run": `set -euo pipefail
exec >/dev/null 2>&1
sha256sum --check --status <<<'c283bf8f43c12e6575232996917d105ef5ffe46b3e94fd5137c333aef7b31a30  scripts/ci/protected-octelium-tailnet.sh'
bash scripts/ci/protected-octelium-tailnet.sh join
`,
}

octelium_tailnet_leave := {
	"name": "Leave Production Tailnet for Octelium",
	"if": "always() && steps.octelium-tailnet.outcome != 'skipped'",
	"run": `set -euo pipefail
exec >/dev/null 2>&1
sha256sum --check --status <<<'c283bf8f43c12e6575232996917d105ef5ffe46b3e94fd5137c333aef7b31a30  scripts/ci/protected-octelium-tailnet.sh'
bash scripts/ci/protected-octelium-tailnet.sh leave
`,
}

deny contains "Private Kubernetes catalog requires the exact tailnet enrollment and cleanup steps" if {
	input.name == "Octelium Private Kubernetes Apply"
	steps := input.jobs.reconcile.steps
	not octelium_catalog_tailnet_steps(steps)
}

octelium_catalog_tailnet_steps(steps) if {
	count(steps) == 6
	steps[3] == octelium_tailnet_join
	steps[4].name == "Reconcile Private Kubernetes Catalog"
	steps[5] == octelium_tailnet_leave
}

platform_maintenance_dispatch_check := `test "${ACTUAL_SHA}" = "${EXPECTED_SHA}"
if [ "$RUN_STAGE" = ownership-approve ]; then
  test "$GITHUB_ACTOR_ID" = 57728706
  test "$GITHUB_RUN_ATTEMPT" = 1
fi`

platform_maintenance_static_env := {"GH_TOKEN": "${{ github.token }}", "RUN_STAGE": "${{ inputs.stage }}"}

platform_maintenance_static_checks := `if [[ "$RUN_STAGE" != cilium-route-preflight ]] ||
  ! bash scripts/ci/reuse-main-offline-validation.sh; then
  git fetch --no-tags origin main
  cache_policy="${RUNNER_TEMP}/nix-cache-policy.json"
  git show origin/main:scripts/config/nix-cache.json >"$cache_policy"
  bash scripts/ci/nix-checks.sh --policy "$cache_policy"
fi
nix develop --command bash scripts/ci/static-checks.sh --offline-verified
nix develop --command python3 -I scripts/ci/platform-maintenance-stage-test.py`

platform_maintenance_static_checkout := {"name": "Check Out Repository", "uses": "chainguard-actions/actions-checkout@9b08549f11b1cea64a914e482f95fa1413656505", "with": {"fetch-depth": 2, "persist-credentials": false}}
platform_maintenance_private_checkout := {"name": "Check Out Repository", "uses": "chainguard-actions/actions-checkout@9b08549f11b1cea64a914e482f95fa1413656505", "with": {"fetch-depth": 0, "persist-credentials": false}}
platform_maintenance_install_nix := {"name": "Install Nix", "uses": "chainguard-actions/cachix-install-nix-action@043d5ae37e81d3c6b1604becbdc6aefbdc9fa909", "with": {"enable_kvm": false, "github_access_token": "${{ secrets.GITHUB_TOKEN }}"}}
platform_maintenance_aws_credentials := {"name": "Configure AWS Credentials", "uses": "chainguard-actions/aws-actions-configure-aws-credentials@2ea09546a514e2cbdbe87dd880db44555f7d3508", "with": {"aws-region": "us-east-1", "mask-aws-account-id": true, "role-session-name": "homelab-platform-${{ github.run_id }}", "role-to-assume": "${{ vars.AWS_ROLE_TO_ASSUME_HOMELAB || secrets.AWS_ROLE_TO_ASSUME_HOMELAB }}", "unset-current-credentials": true}}
platform_maintenance_private_env := {"RUN_STAGE": "${{ inputs.stage }}", "CLEANUP_RUN_ID": "${{ inputs.cleanup_run_id }}", "EXPECTED_SHA": "${{ inputs.expected_sha }}", "QUALIFICATION_RUN_ID": "${{ inputs.qualification_run_id }}", "EVIDENCE_SOURCE_SHA": "${{ inputs.evidence_source_sha }}", "CAPTURE_RUN_ID": "${{ inputs.capture_run_id }}", "REVIEWED_SNAPSHOT_SHA256": "${{ inputs.reviewed_snapshot_sha256 }}", "OCTELIUM_AUTH_TOKEN": "${{ secrets.OCTELIUM_CI_AUTH_TOKEN }}", "OCE_OCTELIUM_CLIENT_AUTH_TOKEN": "${{ secrets.OCE_OCTELIUM_CLIENT_AUTH_TOKEN }}", "OCE_TALOSCONFIG_B64": "${{ secrets.OCE_TALOSCONFIG_B64 }}", "OCE_CONTROLPLANE_CONFIG_B64": "${{ secrets.OCE_CONTROLPLANE_CONFIG_B64 }}", "OCE_WORKER_CONFIG_B64": "${{ secrets.OCE_WORKER_CONFIG_B64 }}", "GH_TOKEN": "${{ github.token }}"}

platform_maintenance_main_check := `set -euo pipefail
test "$ACTUAL_SHA" = "$EXPECTED_SHA"
test "$ACTUAL_SHA" = "$(gh api "repos/${GH_REPO}/git/ref/heads/main" --jq .object.sha)"`

platform_maintenance_owner_main_check := `set -euo pipefail
test "$ACTUAL_SHA" = "$EXPECTED_SHA"
if [ "$RUN_STAGE" = ownership-approve ]; then
  test "$GITHUB_ACTOR_ID" = 57728706
  test "$GITHUB_RUN_ATTEMPT" = 1
fi
test "$ACTUAL_SHA" = "$(gh api "repos/${GH_REPO}/git/ref/heads/main" --jq .object.sha)"`

platform_maintenance_private_run := `set -euo pipefail
private_log="$(mktemp)"
trap 'rm -f "$private_log"' EXIT
if ! nix develop --command bash >"$private_log" 2>&1 <<'EOF'
set -euo pipefail
umask 077
talosctl version --client >/dev/null
sha256sum --check --status <<<'468df9b77286fa524c11cc589354db8758cfe8c847b848cf6ce7a438ce38f81c  scripts/ci/platform-maintenance-stage.sh'
bash scripts/ci/platform-maintenance-stage.sh
EOF
then
  echo "::error::Platform stage blocked; private transport, receipt, and cluster diagnostics withheld."
  exit 1
fi
echo "Platform stage completed; private receipts withheld."`

encrypted_harbor_diagnostic(job_name, job, step) if {
	job_name == "mirror"
	some command in job.steps
	trim(object.get(command, "run", ""), "\n") == harbor_mirror_private_run
	step == harbor_encrypted_diagnostic_step
}

harbor_encrypted_diagnostic_step := {
	"name": "Retain Only Encrypted Failure Diagnostic",
	"if": "failure()",
	"uses": "chainguard-actions/actions-upload-artifact@ebf8f2543b7189e9a67dcac1af8cabbc5d7a3fd6",
	"with": {
		"name": "harbor-publication-error-${{ github.run_id }}-${{ github.run_attempt }}-${{ matrix.batch }}",
		"path": "${{ runner.temp }}/harbor-publication-error.gpg",
		"if-no-files-found": "ignore",
		"retention-days": 1,
		"include-hidden-files": false,
	},
}

deny contains msg if {
	jobs := object.get(input, "jobs", {})
	some job_name, job in jobs
	steps := object.get(job, "steps", [])
	some index
	run := lower(sprintf("%v", [object.get(steps[index], "run", "")]))
	contains(run, "scripts/ci/octelium-private-kubernetes-apply.sh")
	env := object.get(steps[index], "env", {})
	object.get(env, "OCTELIUM_CATALOG_AUTH_TOKEN", null) == null
	msg := sprintf("Octelium catalog workflow job %q step %d must use its one-use catalog credential", [job_name, index])
}

workflow_events := object.get(input, "on", object.get(input, "true", object.get(input, true, {})))

protected_workflow_run_settings if {
	not "defaults" in object.keys(input)
	input.env == {"KUBE_API_SERVER_URL": "https://kubernetes-api-ci.stinkyboi.com"}
	every _, job in input.jobs {
		not "defaults" in object.keys(job)
		not "env" in object.keys(job)
		every step in job.steps {
			not "shell" in object.keys(step)
			not "working-directory" in object.keys(step)
			env := object.get(step, "env", {})
			not "BASH_ENV" in object.keys(env)
			not "ENV" in object.keys(env)
		}
	}
}

# This checker runs only trusted base-branch code and reads a receipt-only PR
# as bounded API data. Any shape change must also update the exact workflow hash.
native_receipt_provenance_workflow if {
	count(input) == 5
	object.get(input, "name", "") == "Verify Native Chainguard Receipt Provenance"
	object.get(input, "concurrency", {}) == {"group": "native-chainguard-receipt-provenance", "cancel-in-progress": false}
	workflow_events == {
		"push": {"branches": ["main"]},
		"pull_request_target": {"branches": ["main"], "types": ["opened", "reopened", "synchronize", "edited"]},
	}
	object.get(input, "permissions", {}) == {}
	jobs := object.get(input, "jobs", {})
	jobs == {"verify": native_receipt_provenance_job}
}

native_receipt_provenance_job := {
	"name": "Native Chainguard Receipt Provenance",
	"runs-on": "ubuntu-24.04",
	"timeout-minutes": 20,
	"permissions": {"actions": "read", "contents": "read", "pull-requests": "read", "statuses": "write"},
	"steps": [
		{
			"name": "Check Out Trusted Base",
			"uses": "chainguard-actions/actions-checkout@9b08549f11b1cea64a914e482f95fa1413656505",
			"with": {
				"ref": "main",
				"fetch-depth": 1,
				"persist-credentials": false,
			},
		},
		{
			"name": "Revalidate Open Pull Requests Against Current Main",
			"env": {"GH_TOKEN": "${{ github.token }}"},
			"run": `set -euo pipefail
umask 077
base_sha="$(git rev-parse HEAD)"
verification_base_sha="$base_sha"
[[ "$(gh api "repos/${GITHUB_REPOSITORY}/commits/main" --jq .sha)" == "$base_sha" ]] || exit 1
token_file="$(mktemp)"
pulls_file="$(mktemp)"
all_heads_file="$(mktemp)"
heads_file="$(mktemp)"
trap 'rm -f "$token_file" "$pulls_file" "$all_heads_file" "$heads_file"' EXIT
printf '%s' "$GH_TOKEN" >"$token_file"
gh api --paginate "repos/${GITHUB_REPOSITORY}/pulls?state=open&base=main&per_page=100" >"$pulls_file"
jq -r '.[].head.sha' "$pulls_file" >"$all_heads_file"
if [[ "$GITHUB_EVENT_NAME" == pull_request_target ]]; then
  event_head="$(jq -er '.pull_request.head.sha' "$GITHUB_EVENT_PATH")"
  [[ "$event_head" =~ ^[0-9a-f]{40}$ ]] || exit 1
  verification_base_sha="$(python3 -I scripts/ci/harbor-native-chainguard-receipt-import.py event-base \
    --event-file "$GITHUB_EVENT_PATH" --base-sha "$base_sha" --token-file "$token_file")"
  printf '%s\n' "$event_head" >"$heads_file"
else
  [[ "$GITHUB_EVENT_NAME" == push ]] || exit 1
  while IFS= read -r head_sha; do
    [[ "$head_sha" =~ ^[0-9a-f]{40}$ ]] || exit 1
    # Any unreadable or changed native state still needs verification.
    if python3 -I scripts/ci/harbor-native-chainguard-receipt-import.py native-receipts-unchanged \
      --base-sha "$base_sha" --head-sha "$head_sha" --token-file "$token_file"; then
      continue
    fi
    printf '%s\n' "$head_sha" >>"$heads_file"
  done <"$all_heads_file"
fi
pending_failed=0
while IFS= read -r head_sha; do
  [[ "$head_sha" =~ ^[0-9a-f]{40}$ ]] || exit 1
  marked=0
  for attempt in 1 2 3; do
    if gh api -X POST "repos/${GITHUB_REPOSITORY}/statuses/${head_sha}" \
      -f state=pending -f context='Native Chainguard Receipt Provenance' \
      -f description='Rechecking receipt against current main' >/dev/null; then
      marked=1
      break
    fi
    [[ "$attempt" == 3 ]] || sleep 2
  done
  [[ "$marked" == 1 ]] || pending_failed=1
done <"$heads_file"
[[ "$pending_failed" == 0 ]] || exit 1
[[ "$(gh api "repos/${GITHUB_REPOSITORY}/commits/main" --jq .sha)" == "$base_sha" ]] || exit 0
status_failed=0
while IFS= read -r head_sha; do
  if python3 -I scripts/ci/harbor-native-chainguard-receipt-import.py verify-pull-request \
    --base-sha "$verification_base_sha" --head-sha "$head_sha" \
    --token-file "$token_file" && \
    [[ "$(gh api "repos/${GITHUB_REPOSITORY}/commits/main" --jq .sha)" == "$base_sha" ]]; then
    state=success
  else
    state=failure
  fi
  [[ "$(gh api "repos/${GITHUB_REPOSITORY}/commits/main" --jq .sha)" == "$base_sha" ]] || exit 0
  if ! gh api -X POST "repos/${GITHUB_REPOSITORY}/statuses/${head_sha}" \
    -f state="$state" -f context='Native Chainguard Receipt Provenance' \
    -f description='Protected receipt state verification' >/dev/null; then
    status_failed=1
  fi
done <"$heads_file"
exit "$status_failed"
`,
		},
	],
}

has_event(events, event) if {
	events == event
}

has_event(events, event) if {
	is_array(events)
	events[_] == event
}

has_event(events, event) if {
	is_object(events)
	event in object.keys(events)
}

external_action_reference(uses) if {
	not startswith(uses, "./")
	not startswith(uses, "docker://")
}

sha_pinned(uses) if {
	regex.match("^[^@]+@[0-9a-f]{40}$", uses)
}

docker_action_digest_pinned(uses) if {
	regex.match("^docker://[^[:space:]@]+@sha256:[0-9a-f]{64}$", uses)
}

image_digest_pinned(image) if {
	regex.match("^[^[:space:]@]+@sha256:[0-9a-f]{64}$", image)
}

credential_context_reference(value) if {
	is_string(value)
	contains(value, "${{")
	regex.match(`(^|[^A-Za-z0-9_.])(secrets|github)([^A-Za-z0-9_]|$)`, lower(value))
}

job_container_image(job) := image if {
	container := object.get(job, "container", "")
	is_string(container)
	image := container
	image != ""
}

job_container_image(job) := image if {
	container := object.get(job, "container", {})
	is_object(container)
	image := object.get(container, "image", "")
	image != ""
}

live_homelab_workflow if {
	workflow_run_contains("scripts/ci/install-kubeconfig.sh")
}

live_homelab_workflow if {
	workflow_run_contains("scripts/ci/terragrunt-plan.sh")
}

live_homelab_workflow if {
	workflow_run_contains("scripts/ci/terragrunt-apply.sh")
}

live_homelab_workflow if {
	workflow_run_contains("scripts/ci/harbor-native-chainguard-receipt.sh")
}

live_homelab_workflow if {
	jobs := object.get(input, "jobs", {})
	some _, job in jobs
	steps := object.get(job, "steps", [])
	some index
	live_cluster_command_count(object.get(steps[index], "run", "")) > 0
}

job_sensitive_command(job) if {
	steps := object.get(job, "steps", [])
	some index
	sensitive_command_run(object.get(steps[index], "run", ""))
	not offline_role_tests(steps[index])
}

offline_role_tests(step) if {
	data.conftest.file.name == "validate.yml"
	input.name == "validate"
	step["working-directory"] in {
		"IaC/terragrunt-catalog/modules/aws-github-actions-plan-role",
		"IaC/terragrunt-catalog/modules/aws-github-actions-apply-role",
	}
	trim_space(step.run) in {"tofu init -backend=false -input=false", "tofu test"}
}

shell_live_command_pattern := `(?m)^[\t ]*(if[\t ]+![\t ]+)?(exec[\t ]+)?(nix[\t ]+develop[\t ]+--command[\t ]+)?((/usr/bin/)?env[\t ]+|command[\t ]+)?(bash|sh|zsh)[\t ]+(\./)?scripts/ci/(install-kubeconfig|terragrunt-plan|terragrunt-apply|octelium-private-kubernetes-apply|harbor-publish|harbor-native-chainguard-receipt)\.sh([\t ;]|$)`

direct_live_command_pattern := `(?m)^[\t ]*(if[\t ]+![\t ]+)?(exec[\t ]+)?(\./)?scripts/ci/(install-kubeconfig|terragrunt-plan|terragrunt-apply|octelium-private-kubernetes-apply|harbor-publish|harbor-native-chainguard-receipt)\.sh([\t ;]|$)`

kubectl_command_pattern := `(?m)(^|[^A-Za-z0-9_.-])["']?kubectl["']?[\t ]+`

kubectl_local_render_pattern := `(?m)(^|[^A-Za-z0-9_.-])kubectl[\t ]+kustomize([\t ;]|$)`

talos_command_pattern := `(?m)(^|[^A-Za-z0-9_.-])["']?talosctl["']?[\t ]+`

aws_command_pattern := `(?m)(^|[^A-Za-z0-9_.-])["']?aws["']?[\t ]+`

iac_command_pattern := `(?m)(^|[^A-Za-z0-9_.-])["']?(terraform|tofu|terragrunt)["']?[\t ]+`

iac_local_validation_pattern := `(?m)(^|[^A-Za-z0-9_.-])["']?((terraform|tofu)["']?[\t ]+(fmt|validate)|terragrunt["']?[\t ]+(hcl[\t ]+(fmt|validate)|stack[\t ]+generate))([^A-Za-z0-9_-]|$)`

helm_command_pattern := `(?m)(^|[^A-Za-z0-9_.-])["']?helm["']?[\t ]+`

helm_local_render_pattern := `(?m)(^|[^A-Za-z0-9_.-])["']?helm["']?[\t ]+template([\t ;]|$)`

octeliumctl_command_pattern := `(?m)(^|[^A-Za-z0-9_.-])["']?octeliumctl["']?[\t ]+`

dynamic_command_pattern := `(?m)^[\t ]*(if[\t ]+![\t ]+)?(exec[\t ]+)?(nix[\t ]+develop[\t ]+--command[\t ]+)?((/usr/bin/)?env[\t ]+|command[\t ]+)?["']?(\$[A-Za-z_{(]|\x60)`

private_wrapper_starts := {
	"if ! bash >\"$private_log\" 2>&1 <<'EOF'\n",
	"if ! nix develop --command bash >\"$private_log\" 2>&1 <<'EOF'\n",
}

azuread_plan_private_wrapper_start := `private_dir="$(mktemp -d)"
chmod 700 "$private_dir"
private_log="$private_dir/plan.log"
azuread_report="$private_dir/azuread-report.json"
trap 'rm -rf -- "$private_dir"' EXIT
if ! HOMELAB_AZUREAD_PLAN_REPORT_FILE="$azuread_report" nix develop --command bash >"$private_log" 2>&1 <<'EOF'
`

live_script_command_count(run) := count(regex.find_all_string_submatch_n(shell_live_command_pattern, run, -1)) + count(regex.find_all_string_submatch_n(direct_live_command_pattern, run, -1))

live_cluster_command_count(run) := (count(regex.find_all_string_submatch_n(kubectl_command_pattern, run, -1)) - count(regex.find_all_string_submatch_n(kubectl_local_render_pattern, run, -1))) + count(regex.find_all_string_submatch_n(talos_command_pattern, run, -1))

iac_command_count(run) := count(regex.find_all_string_submatch_n(iac_command_pattern, run, -1)) - count(regex.find_all_string_submatch_n(iac_local_validation_pattern, run, -1))

helm_command_count(run) := count(regex.find_all_string_submatch_n(helm_command_pattern, run, -1)) - count(regex.find_all_string_submatch_n(helm_local_render_pattern, run, -1))

sensitive_command_count(run) := (((((live_script_command_count(run) + live_cluster_command_count(run)) + count(regex.find_all_string_submatch_n(aws_command_pattern, run, -1))) + iac_command_count(run)) + helm_command_count(run)) + count(regex.find_all_string_submatch_n(octeliumctl_command_pattern, run, -1))) + count(regex.find_all_string_submatch_n(dynamic_command_pattern, run, -1))

sensitive_command_run(run) if {
	sensitive_command_count(run) > 0
}

# Only the pinned Apply workflow may print local context setup and the
# authorization verdict. Neither command type reads Kubernetes objects.
visible_apply_diagnostic(run) if {
	input.name == "Terragrunt Apply"
	approved_tailnet_kubernetes_workflow
	run in {
		`kubectl config set-cluster homelab-ci --server=https://homelab-ci-api.tail67beb.ts.net`,
		`kubectl config set-credentials homelab-ci --username=tailscale`,
		`kubectl config set-context homelab-ci --cluster=homelab-ci --user=homelab-ci`,
		`kubectl config use-context homelab-ci`,
		`kubectl auth can-i update applications.argoproj.io --namespace=argocd --request-timeout=15s`,
	}
}

private_live_output(run) if {
	some start in private_wrapper_starts
	wrapped := split(run, start)
	count(wrapped) == 2
	closed := split(wrapped[1], "\nEOF\n")
	count(closed) == 2
	body := closed[0]
	tail := closed[1]
	sensitive_command_count(body) > 0
	sensitive_command_count(run) == sensitive_command_count(body)
	regex.match(`(?m)^[\t ]*private_log="\$\(mktemp\)"[\t ]*$`, run)
	regex.match(`(?m)^[\t ]*trap[\t ]+'rm -f "\$private_log"'[\t ]+EXIT[\t ]*$`, run)
	regex.match(`(?m)^[\t ]*umask[\t ]+077[\t ]*$`, body)
	private_live_tail(tail)
}

# Deployment steps propagate their exit status and discard both output streams.
private_live_output(run) if {
	trim(run, "\n") in quiet_deploy_runs
}

quiet_deploy_runs := {
	`kubectl config set-cluster homelab-ci --server=https://homelab-ci-api.tail67beb.ts.net >/dev/null 2>&1`,
	`kubectl config set-credentials homelab-ci --username=tailscale >/dev/null 2>&1`,
	`kubectl config set-context homelab-ci --cluster=homelab-ci --user=homelab-ci >/dev/null 2>&1`,
	`kubectl config use-context homelab-ci >/dev/null 2>&1`,
	`kubectl wait proxygroup.tailscale.com/homelab-ci-api --for=condition=ProxyGroupReady --timeout=90s >/dev/null 2>&1`,
	`kubectl wait proxygroup.tailscale.com/homelab-ci-api --for=condition=ProxyGroupAvailable --timeout=90s >/dev/null 2>&1`,
	`kubectl wait proxygroup.tailscale.com/homelab-ci-api --for=condition=KubeAPIServerProxyConfigured --timeout=90s >/dev/null 2>&1`,
	`kubectl wait proxygroup.tailscale.com/homelab-ci-api --for=condition=KubeAPIServerProxyValid --timeout=90s >/dev/null 2>&1`,
	`kubectl wait proxygroup.tailscale.com/homelab-ci-api --for=jsonpath='{.spec.type}'=kube-apiserver --timeout=10s >/dev/null 2>&1`,
	`kubectl wait proxygroup.tailscale.com/homelab-ci-api --for=jsonpath='{.spec.tags[*]}'=tag:homelab-ci-api --timeout=10s >/dev/null 2>&1`,
	`kubectl wait proxygroup.tailscale.com/homelab-ci-api --for=jsonpath='{.spec.proxyClass}'=homelab-ci-api --timeout=10s >/dev/null 2>&1`,
	`kubectl wait proxygroup.tailscale.com/homelab-ci-api --for=jsonpath='{.spec.kubeAPIServer.hostname}'=homelab-ci-api --timeout=10s >/dev/null 2>&1`,
	`kubectl wait proxygroup.tailscale.com/homelab-ci-api --for=jsonpath='{.spec.kubeAPIServer.mode}'=auth --timeout=10s >/dev/null 2>&1`,
	`kubectl wait proxygroup.tailscale.com/homelab-ci-api --for=jsonpath='{.status.url}'=https://homelab-ci-api.tail67beb.ts.net --timeout=10s >/dev/null 2>&1`,
	`kubectl get proxygroup.tailscale.com/homelab-ci-api -o json 2>/dev/null | jq -e '.metadata.generation as $g | [.status.conditions[] | select(.type == "ProxyGroupReady" or .type == "KubeAPIServerProxyConfigured" or .type == "KubeAPIServerProxyValid")] | length == 3 and all(.observedGeneration == $g and .status == "True")'`,
	`kubectl auth whoami -o json 2>/dev/null | jq -e '(.status.userInfo.groups | sort) == ["system:authenticated","tag:homelab-ci-apply"]'`,
	`kubectl -n argocd patch application tailscale --type=json --patch='[]' -o name --dry-run=server >/dev/null 2>&1`,
	`kubectl auth can-i '*' '*' --all-namespaces --quiet >/dev/null 2>&1`,
	`kubectl -n argocd get applications.argoproj.io -o json 2>/dev/null | jq -r '.items[] | select(.spec.syncPolicy.automated != null and .spec.syncPolicy.automated.enabled != false and .metadata.deletionTimestamp == null) | "./apps/" + .metadata.name + "/argocd"' | LC_ALL=C sort > "$RUNNER_TEMP/active"`,
	`terragrunt --working-dir IaC/homelab/us-west-2 run --all --no-stack-generate --tf-path tofu --filters-file "$GITHUB_WORKSPACE/.github/workflows/templates/apply.filters" --non-interactive --provider-cache --parallelism 4 --out-dir "$RUNNER_TEMP/plan.out" --json-out-dir "$RUNNER_TEMP/plan.out" --report-format json --report-file "$RUNNER_TEMP/plan.out/plan-report.json" -- plan -lock-timeout=5m -no-color >"$RUNNER_TEMP/plan.out/plan.log" 2>&1`,
	`terragrunt --working-dir IaC/homelab/us-west-2 run --all --no-stack-generate --tf-path tofu --filters-file "$GITHUB_WORKSPACE/.github/workflows/templates/apply.filters" --non-interactive --provider-cache --parallelism 1 --out-dir "$RUNNER_TEMP/plan.out" --report-format json --report-file "$RUNNER_TEMP/plan.out/apply-report.json" -- apply -lock-timeout=5m -no-color >"$RUNNER_TEMP/plan.out/apply.log" 2>&1`,

	`umask 077
nix develop --command bash scripts/ci/install-kubeconfig.sh >/dev/null 2>&1
nix develop --command kubectl --request-timeout=15s version >/dev/null 2>&1`,
	`umask 077
bash scripts/ci/install-kubeconfig.sh --tailscale >/dev/null 2>&1
python3 -I scripts/ci/tailscale-access-check.py apply
kubectl --request-timeout=15s version >/dev/null 2>&1`,
	`umask 077
nix develop --command bash scripts/ci/octelium-private-kubernetes-apply.sh >/dev/null 2>&1`,
}

private_live_output(run) if {
	trim(run, "\n") == classified_terragrunt_apply_run
}

classified_terragrunt_apply_run := `umask 077
private_log="$(mktemp)"
trap 'rm -f "$private_log"' EXIT
if ! bash scripts/ci/terragrunt-apply.sh >"$private_log" 2>&1; then
  if [[ "$(sha256sum scripts/ci/terragrunt-plan-stage.sh 2>/dev/null | cut -d' ' -f1)" == 'a2abfd10624ee785424ded9478ff6a0340e87f5cc8bb69fc9942108a42d8bce6' ]]; then
    bash scripts/ci/terragrunt-plan-stage.sh apply <"$private_log"
  fi
  echo "::error::Terragrunt apply failed; private diagnostics withheld."
  exit 1
fi`

# The AzureAD plan report can contain provider diagnostics, so keep it and the
# plan log inside the same private directory and expose only the verified helper.
private_live_output(run) if {
	wrapped := split(run, azuread_plan_private_wrapper_start)
	count(wrapped) == 2
	closed := split(wrapped[1], "\nEOF\n")
	count(closed) == 2
	body := closed[0]
	tail := closed[1]
	sensitive_command_count(body) > 0
	sensitive_command_count(run) == sensitive_command_count(body)
	regex.match(`(?m)^[\t ]*umask[\t ]+077[\t ]*$`, body)
	azuread_plan_private_live_tail(tail)
}

# The PR plan streams the CLI's redacted human output. Its report and saved
# plans remain in private temporary files; allow only this reviewed command.
private_live_output(run) if {
	trim(run, "\n") == visible_terragrunt_plan_run
}

visible_terragrunt_plan_run := `private_dir="$(mktemp -d)"
chmod 700 "$private_dir"
azuread_report="$private_dir/azuread-report.json"
trap 'rm -rf -- "$private_dir"' EXIT
HOMELAB_AZUREAD_PLAN_REPORT_FILE="$azuread_report" bash <<'EOF'
set -euo pipefail
umask 077
echo "::group::Kubeconfig setup"
bash scripts/ci/install-kubeconfig.sh --tailscale
python3 -I scripts/ci/tailscale-access-check.py plan
echo "::group::Kubernetes API check"
kubectl --request-timeout=15s version >/dev/null
echo "::group::Mastodon database release checks"
python3 -I scripts/ci/mastodon-release-check.py --base-ref "origin/$BASE_REF"
echo "::group::LiteLLM rollout capacity checks"
python3 -I scripts/ci/litellm-release-check.py --base-ref "origin/$BASE_REF"
echo "::group::Descheduler activation checks"
python3 -I scripts/ci/descheduler-release-check.py --base-ref "origin/$BASE_REF"
echo "::group::Argo CD bootstrap plan"
bash scripts/ci/terragrunt-plan.sh
EOF`

# Harbor exposes only the reviewed publisher's fixed status fields. Keep this
# exception exact: other private wrappers cannot print arbitrary files or logs.
private_live_output(run) if {
	trim(run, "\n") == harbor_mirror_private_run
}

# The native receipt is a bounded, nonsecret attestation. Its exact workflow
# command and sole artifact are reviewed together below.
private_live_output(run) if {
	trim(run, "\n") == native_receipt_private_run
}

native_receipt_private_run := `set -euo pipefail
umask 077
private_log="$(mktemp)"
trap 'rm -f "$private_log"' EXIT
if ! bash scripts/ci/harbor-native-chainguard-receipt.sh >"$private_log" 2>&1; then
  echo '::error::Native Harbor receipt verification failed; private transport and registry output withheld.'
  exit 1
fi
jq -e '
  .schema_version == 1 and .kind == "native-chainguard-receipts-v1" and
  (.receipts | type == "array" and length == 2 and all(.[]; .consumer_access == true))
' "$RUNNER_TEMP/harbor-native-chainguard-receipt.json" >/dev/null
echo 'Native private Chainguard imports passed digest, platform, scan, and authenticated-pull verification.'`

native_receipt_artifact(job_name, job, step) if {
	object.get(input, "name", "") == "Verify Native Chainguard Harbor Imports"
	job_name == "receipt"
	steps := object.get(job, "steps", [])
	some index
	step == steps[index]
	index > 0
	trim(object.get(steps[index - 1], "run", ""), "\n") == native_receipt_private_run
	count(step) == 3
	object.get(step, "name", "") == "Upload Native Receipt"
	object.get(step, "uses", "") == "chainguard-actions/actions-upload-artifact@ebf8f2543b7189e9a67dcac1af8cabbc5d7a3fd6"
	options := object.get(step, "with", {})
	count(options) == 5
	object.get(options, "name", "") == "harbor-native-chainguard-receipt-${{ github.sha }}"
	object.get(options, "path", "") == "${{ runner.temp }}/harbor-native-chainguard-receipt.json"
	object.get(options, "if-no-files-found", "") == "error"
	object.get(options, "retention-days", 0) == 30
	object.get(options, "include-hidden-files", true) == false
}

harbor_mirror_private_run := `set -euo pipefail
umask 077
private_log="$(mktemp)"
public_status="$RUNNER_TEMP/harbor-mirror-status"
rm -f "$public_status"
trap 'rm -f "$private_log" "$public_status"' EXIT
if ! bash >"$private_log" 2>&1 <<'EOF'
set -euo pipefail
umask 077
: "${HARBOR_MIRROR_BATCH:?Missing reviewed publication batch}"
: "${HARBOR_MIRROR_INDEXES:?Missing reviewed catalog selection}"
bash scripts/ci/harbor-publish.sh mirror --tailscale
EOF
then
  if [[ -f "$public_status" ]] && sha256sum --check --status <<<'fde1a5400efc61c5e60d4daf000efb20c42617109ca119523ec8fe2b64e14c8d  scripts/ci/harbor-publish.sh' 2>/dev/null; then
    cat "$public_status"
  fi
  echo "::error::Harbor mirror failed; private transport and registry output withheld."
  exit 1
fi
echo "Selected batch verified from Harbor with matching digests and complete authenticated Harbor pulls; private output withheld."`

private_live_tail(tail) if {
	lines := [trim(line, " \t\r") | line := split(tail, "\n")[_]; trim(line, " \t\r") != ""]
	count(lines) == 5
	lines[0] == "then"
	safe_withheld_echo(lines[1])
	lines[2] == "exit 1"
	lines[3] == "fi"
	safe_withheld_echo(lines[4])
}

private_live_tail(tail) if {
	lines := [trim(line, " \t\r") | line := split(tail, "\n")[_]; trim(line, " \t\r") != ""]
	lines == [
		"then",
		`phase="$(cat "$OPENCLAW_PHASE_FILE" 2>/dev/null || true)"`,
		`case "$phase" in preflight|network-nix-entry|network-kubeconfig|network-kubectl-version|network-source|network-current-main|network-stopped-reader|network-namespace|network-postcheck|baseline|baseline-s3-read|baseline-mounted-compare|baseline-source-status|publication|publication-lookup|publication-lookup-denied|publication-lookup-failed|publication-lookup-response|publication-archive-result|publication-source-validation|publication-destination-absence|publication-source-size|publication-upload|publication-source-read|publication-s3-create|publication-s3-part|publication-s3-complete|publication-digest|publication-version|publication-archive-head|publication-archive-metadata|publication-receipt-upload|publication-receipt-head|publication-restore-prepare|publication-restore-archive|publication-restore-archive-source-range|publication-restore-archive-reader-transfer|publication-restore-archive-finalize|publication-restore-receipt|publication-restore-receipt-source-range|publication-restore-receipt-reader-transfer|publication-restore-receipt-finalize|verification|verification-archive-download|verification-archive-download-source-range|verification-archive-download-reader-transfer|verification-archive-download-finalize|verification-receipt-download|verification-receipt-download-source-range|verification-receipt-download-reader-transfer|verification-receipt-download-finalize|verification-restore|cache-build|cache-publication|cache-transfer)`,
		`echo "::error::Legacy operation failed in ${phase}; private cluster and archive diagnostics withheld." ;;`,
		`*) echo "::error::Legacy operation failed; private cluster and archive diagnostics withheld." ;;`,
		"esac",
		`rm -f "$OPENCLAW_RESUME_PROVENANCE"`,
		"exit 1",
		"fi",
		`rm -f "$OPENCLAW_RESUME_PROVENANCE"`,
		`echo "Legacy operation completed; private receipts withheld."`,
	]
}

azuread_plan_private_live_tail(tail) if {
	lines := [trim(line, " \t\r") | line := split(tail, "\n")[_]; trim(line, " \t\r") != ""]
	count(lines) == 8
	lines[0] == "then"
	lines[1] == `if sha256sum --check --status <<<'16be86dcc7b37efa6de69d01d093e8d866bf50f2af8f43258f5a17d45f67ecc0  scripts/ci/terragrunt-plan-stage.sh' 2>/dev/null; then`
	lines[2] == `HOMELAB_AZUREAD_PLAN_REPORT_FILE="${azuread_report:-}" bash scripts/ci/terragrunt-plan-stage.sh <"$private_log"`
	lines[3] == "fi"
	safe_withheld_echo(lines[4])
	lines[5] == "exit 1"
	lines[6] == "fi"
	safe_withheld_echo(lines[7])
}

private_live_tail(tail) if {
	lines := [trim(line, " \t\r") | line := split(tail, "\n")[_]; trim(line, " \t\r") != ""]
	count(lines) == 8
	lines[0] == "then"
	lines[1] == `if sha256sum --check --status <<<'aed6c96d6e74935108029cc3ee115bd68e1e4f8ca381380d413d67198c2fb15c  scripts/ci/terragrunt-plan-stage.sh' 2>/dev/null; then`
	lines[2] == `bash scripts/ci/terragrunt-plan-stage.sh <"$private_log"`
	lines[3] == "fi"
	safe_withheld_echo(lines[4])
	lines[5] == "exit 1"
	lines[6] == "fi"
	safe_withheld_echo(lines[7])
}

safe_withheld_echo(line) if {
	startswith(line, `echo "`)
	endswith(line, `"`)
	count(split(line, "\"")) == 3
	contains(lower(line), "withheld")
	not contains(line, "$")
	not contains(line, "`")
	not contains(line, "\\")
}

workflow_run_contains(needle) if {
	jobs := object.get(input, "jobs", {})
	some _, job in jobs
	steps := object.get(job, "steps", [])
	some index
	step := steps[index]
	run := lower(sprintf("%v", [object.get(step, "run", "")]))
	contains(run, lower(needle))
}

workflow_step_env_has(key) if {
	jobs := object.get(input, "jobs", {})
	some _, job in jobs
	steps := object.get(job, "steps", [])
	some index
	step := steps[index]
	env := object.get(step, "env", {})
	object.get(env, key, null) != null
}

workflow_env_value(key) := value if {
	env := object.get(input, "env", {})
	value := sprintf("%v", [object.get(env, key, "")])
}

# Allow only the reviewed full-catalog verification on main pushes and schedules.
# Any changed workflow must be reviewed with its policy contract again.
# Match the workflow's safe-failure diagnostic to this reviewed publisher source.
# harbor-publish.sh SHA-256: fde1a5400efc61c5e60d4daf000efb20c42617109ca119523ec8fe2b64e14c8d
approved_tailnet_harbor_mirror if {
	input.name == "Mirror Kubernetes Images To Harbor"

	# Normalize YAML 1.1 event-key spelling without accepting mixed aliases.
	count({"on", "true", true} & object.keys(input)) == 1
	canonical := object.union(object.remove(input, {"on", "true", true}), {"on": workflow_events})
	crypto.sha256(json.marshal(canonical)) == "f4b04908eaba7c3a28235ae09a066fa28c7478ba0ad61fdcb0ea2eb7bdb8650d"
}

tailnet_workflow_requested if {
	walk(input, [_, value])
	is_string(value)
	contains(value, "${{")
	regex.match(`(?i)\bsecrets\s*(?:\.\s*tailscale_auth_key\b|\[\s*['"]tailscale_auth_key['"]\s*\])`, value)
}

tailnet_workflow_requested if {
	some _, job in input.jobs
	some step in job.steps
	startswith(object.get(step, "uses", ""), "tailscale/github-action@")
}

tailnet_workflow_requested if {
	some _, job in input.jobs
	some step in job.steps
	run := object.get(step, "run", "")
	contains(run, "harbor-publish.sh")
	contains(run, "--tailscale")
}

# The same credential is allowed only in pinned exact-main production jobs.
approved_tailnet_octelium_catalog if {
	input.name == "Octelium Private Kubernetes Apply"
	count({"on", "true", true} & object.keys(input)) == 1
	canonical := object.union(object.remove(input, {"on", "true", true}), {"on": workflow_events})
	crypto.sha256(json.marshal(canonical)) == "ae1b53b4e3fb488c82a4b55fedab683375617d990da04742e1e4d799d05fb999"
}

# Pin the live job and its isolation from the unprivileged trial jobs.
approved_cilium_route_preflight if {
	input.name == "Cilium migration trial"
	count({"on", "true", true} & object.keys(input)) == 1
	canonical := object.union(object.remove(input, {"on", "true", true}), {"on": workflow_events})
	crypto.sha256(json.marshal(canonical)) == "7cf6ad1c0231d56d63c6822581a06813cec8a668b9c470ae627a3cb8567a804e"
}

deny contains "Cilium route preflight requires the exact reviewed read-only production merge contract" if {
	workflow_run_contains("scripts/ci/platform-maintenance-stage.sh")
	not approved_platform_maintenance
	not approved_cilium_route_preflight
}

approved_tailnet_kubernetes_workflow if {
	expected := {
		"Terragrunt Plan": "986519c17efed5830f3fc705ff832eaff11cfb52199948c29d820cbc86aa1c7b",
		"Terragrunt Apply": "a3814e09c822f4a6ae5bd07feb949bb8aaf960ae648f2bf7df19104916424e76",
		"AFFiNE Paired Checkpoint": "b0f8d64b1217c410ef848bb7ac60adaa3e0b7f0e8374d06f69d483ce4ce54c84",
		"Langfuse PostgreSQL Checkpoint": "5d35d85164f69276e32f457ae31609bf52c2fdbed6d0642f7d6e5165d7cdf016",
		"n8n Paired Checkpoint": "f0d29b24dbb2e1fcd25155909b0dcb2461783a71626dda0b1234bc3acbcc5be4",
	}
	count({"on", "true", true} & object.keys(input)) == 1
	canonical := object.union(object.remove(input, {"on", "true", true}), {"on": workflow_events})
	crypto.sha256(json.marshal(canonical)) == expected[input.name]
}

approved_tailnet_harbor_publishers if {
	expected := {
		"AgentBox Runtime Image": "760dbec374d0f564e8980a515a41949c2fca930e41a9e5b20931ad09f13b25a9",
		"Deluge VPN Image": "3edd4fec2e6f79bb03bf236dda14d0a2e9ddaa07886499be32a7f626f6bba3f5",
		"Harbor Core Images": "cf7c665e2e80d8e0be30e180506861e7abfee9428b974e55cdb8be89a88e41e6",
		"NOFX Images": "2cf3f8ed977607954d1d62507ade3cc00c62e6056004499461de73c917aa1b20",
		"Publish Reviewed Helm Charts To Harbor": "5367acfc9ce344b42435c8eb4c1a2b100efac249d6f07bcfdf46dbe827a4c0d0",
		"Verify Native Chainguard Harbor Imports": "222cb064b8ae6625c5e6858f5df97348100da254ef241b5c8469a44bb91574d2",
	}
	count({"on", "true", true} & object.keys(input)) == 1
	canonical := object.union(object.remove(input, {"on", "true", true}), {"on": workflow_events})
	crypto.sha256(json.marshal(canonical)) == expected[input.name]
}

deny contains "Tailnet workflow access requires an exact reviewed workflow contract" if {
	tailnet_workflow_requested
	not approved_tailnet_harbor_mirror
	not approved_catalog_reader
	not approved_platform_maintenance
	not approved_tailnet_octelium_catalog
	not approved_cilium_route_preflight
	not approved_tailnet_kubernetes_workflow
	not approved_tailnet_harbor_publishers
}

# The read-only catalog job binds both the reviewed plan and catalog before enrollment.
approved_catalog_reader if {
	input.name == "Verify Harbor catalog"
	count({"on", "true", true} & object.keys(input)) == 1
	canonical := object.union(object.remove(input, {"on", "true", true}), {"on": workflow_events})
	crypto.sha256(json.marshal(canonical)) in {
		"eedf319ab741f9e208bdde37fb58acc8d78fe40dff3a20dc7b4e4022d6b077de",
		"fbb4a31dced0b9327a95b1703fee3032a8631b2d6099899b6dc539cf82b38b56",
	}
}

private_live_output(run) if {
	approved_catalog_reader
	run in {
		`aws ssm get-parameter --region us-west-2 --name /homelab/harbor/mirror-robot-pull-password --with-decryption --query Parameter.Value --output text > "$RUNNER_TEMP/reader/password" 2>/dev/null`,
		`aws ssm get-parameter --region us-west-2 --name /homelab/harbor/${{ matrix.parameter || 'mirror-robot-pull-password' }} --with-decryption --query Parameter.Value --output text > "$RUNNER_TEMP/reader/password" 2>/dev/null`,
	}
}

# Repo CI/CD Rules

## 1. No static credentials
- **AWS** – Only GitHub OIDC role `AWS_ROLE_TO_ASSUME_HOMELAB`; no static keys.
- **Entra** – Only OIDC; no client secrets.
- **Tailscale** – Only OIDC; no static keys.

## 2. Workflow file layout
- **Reusable templates** live in `.github/workflows/templates/`.
- Each logical area (validation, plan, deploy, release, Harbor, app image, maintenance) has **one top‑level workflow file** that calls reusable templates via `workflow_call`.
- Templates live in `.github/workflows/templates/` and are **pinned to a full commit SHA**.
- No workflow files are created ad‑hoc; any new file must follow naming conventions and be documented in `docs/repo-rules.md`.

## 3. Permissions
- All jobs start with `permissions: { contents: read }`.
- Jobs that need write access opt in to `contents: write` or `id-token: write` **only where required**.
- No job may add new secrets or environment variables without a documented review.

## 4. Manual / bootstrap operations
- **Never** place manual or bootstrap steps in CICD workflows.
- Operators perform bootstrap, local Terragrunt runs, and manual apply steps on a trusted LAN machine or via approved manual `terraform apply` commands.
- All operational dispatches must be documented in `docs/repo-rules.md` with owner, purpose, and authorization requirements.

## 5. Plan artifacts
- **Encrypted plan.out** files are stored as **private GitHub Actions artifacts** (not in PRs) using `opentofu` encryption with the custom AWS KMS key.
- Artifacts are **never** committed to the repository; they exist only for the lifetime of the workflow run.

## 6. Policy enforcement
- **Checkov** validates Terraform/Terragrunt HCL for security and best‑practice compliance.
- **Super‑Linter** validates YAML, Markdown, Dockerfiles, and other supported file types.
- **Conftest** (rego) policies remain for plan/apply validation but must be reviewed and approved.
- No custom rego policies are added without explicit review and documentation.

## 7. Documentation
- All workflow files must include a top‑level header with:
  - `name:`
  - `on:` (triggers)
  - `permissions:`
  - `inputs:` (if `workflow_dispatch`)
  - `description:` (short purpose)
- The header must be documented in `docs/repo-rules.md` and referenced in the `AGENTS.md` file.

## 8. CI checks
- `scripts/ci/static-checks.sh` runs **Super‑Linter** on all changed files.
- `scripts/ci/offline-checks.sh` runs **Checkov** on all Terragrunt/Tofu files.
- `scripts/ci/conftest-policies.sh` runs **Conftest** on plan/apply files.
- All CI jobs run in the **`homelab-plan`** or **`homelab-production`** environments as appropriate, using OIDC‑derived credentials.

## 9. No dispatch‑only jobs
- All `workflow_dispatch` triggers are **removed** from the repository.
- Any operation that previously used a dispatch must be performed locally or via a PR that targets `main`.

## 10. Review & approval
- All changes to workflows, templates, or policy files must be reviewed by at least one other authorized operator before merging.
- The `Terragrunt Gate` (ruleset `14700233`) must pass before any `Terragrunt Apply` job can succeed.

### Cilium route preflight

The network rollout operator requests a preflight on a reviewed Cilium
merge as described in the [migration runbook](../clusters/homelab/platform/cilium/README.md#protected-route-preflight).
After merging, from the clean merged revision on the trusted LAN, issue the
one-hour `os:reader` certificate before the production job starts. The
helper verifies route access and publishes only the new client. Keep one
operator responsible for the secret throughout the run.

Only the Tailscale join step receives the existing `TS_OIDC_CLIENT_ID`
as a step-local variable. The CLI uses GitHub OIDC for the apply audience
and requests an ephemeral node with subnet routes disabled.

```bash
nix develop --command bash scripts/platform-maintenance-credentials.sh \
  cilium-route-reader --operator-talosconfig "$HOME/.talos/config"
```

After success, failure or cancellation, remove the temporary environment
secret and confirm its name is absent. For a retry, verify the run still
targets current `main`. Publish the fresh reader before retrying the failed
jobs. Once `main` advances, request a new checked revision through another
reviewed Cilium merge with the marker in its squash commit.

```bash
gh secret delete CILIUM_TALOSCONFIG_B64 --repo Stuhlmuller/homelab --env homelab-production
gh secret list --repo Stuhlmuller/homelab --env homelab-production --json name |
  jq -e 'all(.[]; .name != "CILIUM_TALOSCONFIG_B64")'
```

---
*Last updated: 2026‑12‑06*

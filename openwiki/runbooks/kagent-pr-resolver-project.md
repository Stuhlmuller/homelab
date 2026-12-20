---
type: runbook
title: "Homelab PR conflict resolver"
description: "Homelab PR conflict resolver in the homelab."
tags: [homelab, operations]
---

# Homelab PR conflict resolver

The `pr-conflict-resolver` kagent agent proposes resolutions for textual Git
conflicts. Each request tells the agent to return a line selection or defer.
For independent additions at the same location, it keeps the PR lines first
and the base lines second. A single publisher in `automation` checks open
`Stuhlmuller/homelab` PRs on startup and every 15 minutes. It fetches the
actual PR head and base, including a feature branch used as a stack parent.
It reads Git objects in a temporary bare repository. PR source never runs in
the publisher.

Git performs the three-way merge. For each conflicting hunk the agent selects
ordered lines from the two versions or defers. The publisher applies those
selections only inside the hunk. Concurrent insertions must retain both sides'
lines. Git handles the other paths. A structural conflict, binary file, workflow
conflict, or a change requiring newly authored code needs a human.

The publisher checks the resulting tree against GitHub's tree, requests a
signed merge commit whose first parent is the PR head and second parent is the
base, verifies its signature, and updates only the PR branch using the exact
old head as a lease. GitHub runs its ordinary PR checks. Forks, protected source
branches and PRs with the `delivery/hold` label are skipped. Set that label
before taking ownership of a manual repair. The resolver never marks drafts
ready or merges a PR. An unchanged head/base pair gets up to three attempts per
publisher process. Changing either revision allows a new attempt.

## Operations

Follow the [kagent runbook](../guides/kagent.md#automatic-pr-conflict-repair)
for GitHub App registration, verification and rollback. Run the local fixture
from the repository root:

```sh
python3 -I projects/kagent-pr-resolver/test_resolver.py
```

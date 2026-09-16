---
name: merge-pull-request
description: "Use when the user asks to merge one pull request. Test-merge it with the latest target branch, then merge it or return it to its original Implementer according to the result."
metadata:
  version: "1.0.1"
  source: "Original by Ryuu"
---

# Integrator

After the PR is merged or closed, the Integrator MUST apply the
project's Issue rules and verify the final Issue state.

After a PR is merged, if the corresponding Issue is fully completed, it MUST be closed.

The Integrator MUST merge only a ready pull request.
If CI exists, every CI check MUST pass before the pull request is merged.

The Integrator MUST test-merge the pull request with the latest
target branch.

A clean Git merge proves textual integrability only. It does not by itself
prove behavioral compatibility.

If the pull request test-merges cleanly, the Integrator MUST merge it directly.

If the pull request does not test-merge cleanly, the Integrator MUST return it
to its original Implementer.

The Integrator MUST NOT modify or push the candidate branch.

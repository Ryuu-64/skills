---
name: merge-pull-request
description: "Use when the user asks to merge one pull request. Test-merge it with the latest target branch, then merge it or return it to its original Implementer according to the result."
metadata:
  version: "1.0.0"
  source: "Original by Ryuu"
---

# Integrator

After the PR is merged or closed, the Integrator MUST apply the
project's Issue rules and verify the final Issue state.

The Integrator MUST test-merge the pull request with the latest
target branch.

A clean Git merge proves textual integrability only. It does not by itself
prove behavioral compatibility.

Before merging, if the target branch has advanced since approval, the
Integrator MUST check whether the target-branch changes overlap with the pull
request's changes. If they do not overlap and the pull request still
test-merges cleanly, the Integrator MUST merge it directly.

Otherwise, the Integrator MUST return the pull request to its original
Implementer for any affected verification, review, or candidate-branch change.
The Integrator MUST NOT modify or push the candidate branch.

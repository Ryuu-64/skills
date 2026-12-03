---
name: finish-development-branch
description: "Use when implementation is complete and the user needs to safely finish a development branch, or explicitly reclaim stale linked worktrees. Verify ownership and state before carrying out the selected action."
metadata:
  version: "0.1.0"
  author: "Ryuu"
  source: "Adapted from obra/superpowers (MIT); reclamation protocol by Ryuu"
---

# Finish Development Branch

Finish one development branch without treating nearby worktrees, branches, or tasks as disposable. The default path is: verify the result, let the user choose integration, perform only that choice, then clean up only the workspace this workflow can prove it owns.

The Git procedures require Git 2.39 or newer and currently have macOS evidence only. For historical reclamation of a task-managed worktree, use its workspace manager to verify the task-to-worktree binding and task state.

## Current Branch Protocol

1. Run the complete relevant test suite on the exact commit about to be integrated. If it fails or no fresh evidence exists, stop before presenting a successful completion state.
2. Detect whether the current checkout is a main checkout, a named linked worktree, or a detached linked worktree. Check the submodule case before inferring worktree ownership.
3. Resolve the intended base branch from the approved plan, the user, or a verified upstream. If the target is uncertain, ask; never assume `main`.
4. Present the user with only the applicable choices:
   - merge locally into the confirmed base branch;
   - push the current branch, or push a detached HEAD to a new branch, and create a pull request using the repository host’s tools;
   - keep the branch and worktree unchanged.
5. Execute only the chosen option. A discard path requires an explicit request plus a typed `discard` confirmation that names the branch, commits, and worktree path.
6. Re-verify the merged result before treating a local merge as successful. A failed merge verification keeps the branch and worktree in place.

## Workspace Ownership Gate

Before any worktree removal, identify its owner:

- A normal checkout has no linked worktree to remove.
- A manually created project-local worktree under `.worktrees/` or `worktrees/` may be removed only after the selected local-merge or confirmed-discard path, while clean, and only with `git worktree remove` without `--force`.
- A host-managed worktree is externally managed. Use the host’s workspace-exit or cleanup capability when available. Otherwise leave the worktree in place.
- A detached worktree is externally managed and stays in place unless the user explicitly requests historical reclamation and it passes every gate in [reclamation](references/reclamation.md).

Never use `rm`, `git worktree remove --force`, `git worktree prune`, `git clean`, `git gc`, `reset`, branch deletion outside the selected current-branch action, or remote-ref deletion as a substitute for this gate.

## Uncommitted Files During Branch Cleanup

If a worktree has modified or untracked files, or Git refuses to remove it for that reason, pause cleanup. Run `git -C <worktree-path> status --porcelain -uall` and show the affected paths. Ask the user whether to commit, move, or delete the files. Carry out their choice, then recheck the worktree and the selected integration or discard conditions before resuming cleanup.

## Explicit Historical Reclamation

Only when the user explicitly asks to audit, dry-run, reclaim, or clean up stale linked Git worktrees, read [reclamation](references/reclamation.md) in full.

That protocol is separate from finishing the current branch. It starts read-only, requires an exact reviewed candidate manifest, revalidates each item immediately before removal, and requires evidence of task inactivity from the workspace manager for task-managed worktrees.

## Task Lifecycle

Change a linked task only when the user separately requests that action and identifies the task. Check worktree safety and task state against their own evidence.

## Report

State the verified commit/test evidence, chosen integration action, worktree ownership decision, worktree paths changed or preserved, and any skipped candidates. Report branch deletion, task archival, and disk-space recovery as separate facts.

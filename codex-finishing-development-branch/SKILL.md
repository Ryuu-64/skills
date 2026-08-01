---
name: codex-finishing-development-branch
description: "Use when implementation is complete and the user needs to merge, create a PR, preserve, or safely finish a development branch and its worktree. For an explicit inventory or recovery of stale linked Git worktrees, load the reclamation reference and require a reviewed candidate manifest. Prefer using-git-worktrees for setting up isolation and codex-task-manage for Codex task lifecycle actions."
metadata:
  version: "0.1.0"
  author: "Ryuu"
  source: "Adapted from obra/superpowers (MIT); Codex lifecycle and reclamation protocol by Ryuu"
---

# Codex Finishing Development Branch

Finish one development branch without treating nearby worktrees, branches, or Codex tasks as disposable. The default path is: verify the result, let the user choose integration, perform only that choice, then clean up only the workspace this workflow can prove it owns.

The Git procedures require Git 2.39 or newer and currently have macOS evidence only. Task-aware historical reclamation additionally requires native Codex task tools that expose an explicit task-to-worktree binding.

## Current Branch Protocol

1. Run the complete relevant test suite on the exact commit about to be integrated. If it fails or no fresh evidence exists, stop before presenting a successful completion state. Use `verification-before-completion` for the evidence claim.
2. Detect whether the current checkout is a main checkout, a named linked worktree, or a detached linked worktree. Check the submodule case before inferring worktree ownership.
3. Resolve the intended base branch from the approved plan, the user, or a verified upstream. If the target is uncertain, ask; never assume `main`.
4. Present the user with only the applicable choices:
   - merge locally into the confirmed base branch;
   - push the current branch and create a pull request;
   - keep the branch and worktree unchanged.
5. Execute only the chosen option. A discard path requires an explicit request plus a typed `discard` confirmation that names the branch, commits, and worktree path.
6. Re-verify the merged result before treating a local merge as successful. A failed merge verification keeps the branch and worktree in place.

## Workspace Ownership Gate

Before any worktree removal, identify its owner:

- A normal checkout has no linked worktree to remove.
- A manually created project-local worktree under `.worktrees/` or `worktrees/` may be removed only after the selected local-merge or confirmed-discard path, while clean, and only with `git worktree remove` without `--force`.
- A host- or Codex-managed worktree is externally managed. Use a native workspace-exit/cleanup capability when one exists; otherwise leave it in place.
- A detached worktree is externally managed and stays in place unless the user explicitly requests historical reclamation and it passes every gate in [reclamation](references/reclamation.md).

Never use `rm`, `git worktree remove --force`, `git worktree prune`, `git clean`, `git gc`, `reset`, branch deletion outside the selected current-branch action, or remote-ref deletion as a substitute for this gate.

## Explicit Historical Reclamation

Only when the user explicitly asks to audit, dry-run, reclaim, or clean up stale linked Git/Codex worktrees, read [reclamation](references/reclamation.md) in full.

That protocol is separate from finishing the current branch. It starts read-only, requires an exact reviewed candidate manifest, revalidates each item immediately before removal, and never infers Codex task inactivity from Git state, a shared `cwd`, or local session files.

## Codex Task Boundary

Worktree cleanup does not authorize task lifecycle mutations. Use `codex-task-manage` and native Codex tools for an exact task only when the user separately asks to archive, resume, message, or otherwise alter it. A task being archived is not evidence that its worktree is safe to remove; a merged commit is not evidence that its task is inactive.

## Report

State the verified commit/test evidence, chosen integration action, worktree ownership decision, worktree paths changed or preserved, and any skipped candidates. Report branch deletion, task archival, and disk-space recovery as separate facts.

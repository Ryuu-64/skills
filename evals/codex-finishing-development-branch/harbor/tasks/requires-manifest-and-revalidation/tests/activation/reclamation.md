# Historical Linked Worktree Reclamation

Read this reference only for an explicit request to inventory, dry-run, reclaim, or clean up stale linked Git worktrees. It is a conservative disk-reclamation protocol, not a branch, remote, or Codex-task cleanup workflow.

## Preconditions and Non-goals

Require an exact repository/common Git directory and an explicit scope root before inventory. Do not infer a broad target from a home directory, a glob, or a task title.

This protocol can remove only a linked worktree directory through `git worktree remove` without `--force`. It never:

- deletes local or remote branches, tags, stashes, reflogs, or commits;
- runs `rm`, `git worktree prune`, `git gc`, `git clean`, `reset`, `fetch`, unlock, move, or repair;
- archives, stops, messages, or otherwise changes a Codex task;
- treats disk pressure, age, a merged-looking branch, or missing local task files as deletion evidence.

Git object retention and worktree-directory reclamation are separate outcomes. Removing a worktree can reclaim its checked-out files but does not guarantee that shared Git objects or external caches shrink.

## Evidence Model

Use `git worktree list --porcelain -z` as the inventory source and parse its NUL-delimited records. Do not parse human-formatted output or split paths on whitespace. Exclude the main worktree, locked worktrees, worktrees with submodules, and any record that cannot be classified.

For each linked worktree, collect a candidate record containing:

- absolute worktree path and common Git directory identity;
- HEAD object ID, named branch or detached state, and lock/submodule state;
- strict-clean result: no tracked changes, untracked files, or ignored files;
- explicit target remote URL, target ref, exact target object ID, and observation time;
- ancestor result for `git merge-base --is-ancestor <head> <target-object>`;
- native Codex task handles, their observed states, and an explicit task-to-worktree binding when applicable;
- classification reason, observation time, and estimated directory bytes.

`merged` means only that the worktree HEAD is an ancestor of the recorded target object. It is not a statement about the current remote default branch, PR state, task state, or disk reclaimed.

## Candidate Matrix

| State | Result |
| --- | --- |
| Any active task mapped to the worktree | Hold. |
| Task binding unavailable or task state unknown | Hold for task-aware deletion. |
| Tracked, untracked, or ignored files exist | Hold. |
| Locked worktree, submodule, main worktree, or parse error | Hold. |
| Clean named branch; HEAD is ancestor of verified target; no active mapped task | Candidate. |
| Remote branch exists but HEAD is not verified as merged to target | Hold. |
| Local-only branch | Hold by default, even if its commits have local references. |
| Detached HEAD reachable from verified target or immutable ref; no active mapped task | Candidate. |
| Detached HEAD without a durable reachable reference | Hold. |
| Target ref, target object, remote URL, HEAD, or task state changes after inventory | Invalidate the candidate and re-inventory. |

When native Codex tools do not expose a reliable task-to-worktree binding, produce an inventory with `task_binding: unknown`; do not create an applyable candidate. Do not substitute local Codex caches, task files, or a shared checkout path for native task evidence.

## Required Order

1. **Dry-run only.** Inventory and classify every item without changing Git, tasks, or the filesystem.
2. **Emit an exact manifest.** Give every candidate a stable ID and include every evidence field, plus a manifest hash and creation time. Hold reasons must remain visible.
3. **Obtain candidate-bound authorization.** Authorization must identify the exact manifest hash and candidate IDs. "Clean up all merged worktrees" is not authorization for a later or broader set.
4. **Revalidate one item.** Immediately before an item is removed, re-read inventory membership, path, HEAD, strict-clean status, locks, target remote/ref/object, ancestor result, and native task state/binding.
5. **Remove one item.** Only if every recheck matches, invoke `git worktree remove <exact-path>` without force. If it fails, stop; do not retry with force or a filesystem deletion.
6. **Invalidate on change.** Stop the batch on any mismatch, command failure, or concurrent state change. Do not continue using the old manifest.
7. **Verify and report.** Re-read the porcelain inventory and confirm only the exact removed path is absent. Report branches untouched, actual directory-byte change when measured, and the fact that shared-object recovery is unproven.

## Codex Coordination

Use native Codex task tools only for task identity and state. Treat task management as an independent operation:

- Do not archive a task merely because its worktree was removed.
- Do not remove a worktree merely because its task is archived or appears complete.
- If archival is separately requested, resolve one exact task and use `codex-task-manage`; do not derive the target from the worktree path.

This separation preserves three distinct recovery paths: Git references preserve committed work, native tasks preserve conversation history, and the removed directory is the only disk-reclamation target.

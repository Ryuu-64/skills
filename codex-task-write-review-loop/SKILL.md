---
name: codex-task-write-review-loop
description: "Use when the user wants the invoking Codex task itself to remain the sole writer/fixer while one exact existing user-visible Codex task acts as a read-only reviewer through a bounded implement-review-remediate loop. Binds every review to an exact candidate SHA and keeps findings in the invoking task for repair. Requires the Reviewer task to already exist. Do not use for task creation, one-off task actions, or standalone review. 中文触发：当前 task 写和修、另一个正式 task 只读审、双 session 写审闭环。"
metadata:
  version: "2.0.0"
  source: "Original by Ryuu"
  tags: "codex, task, coordination, review"
---

# Codex Task Write Review Loop

Keep the invoking task as the sole Writer/Fixer and loop-state owner. Coordinate
one exact existing Codex task as the read-only Reviewer. No third formal task is
needed.

## Entry Gate

1. Require native Codex task read, message, and wait capabilities. If any
   required capability is unavailable, finish **Unavailable** without using
   local session files as a substitute.
2. Resolve exactly one existing Reviewer task. Apply `codex-task-manage` target
   resolution when the exact handle was not supplied; never message a guessed
   task. If no Reviewer resolves uniquely, finish **Blocked** and request the
   exact Reviewer.
3. Do not create a Reviewer or external Writer. Invoking this Skill is not task
   creation authorization. If the user separately and explicitly requests a new
   Reviewer task, let `codex-task-create` complete that action before starting
   this loop.
4. Establish the goal, bounded write and review scope, base SHA, completion
   checks, and maximum fix rounds. Default to at most 2 fix rounds when the user
   does not specify a bound.

## Role Contract

- **Invoking task — Writer/Fixer + loop-state owner:** is the only role allowed
  to modify candidate code. It implements and fixes, runs checks, tracks the
  current target and findings, and alone reports the workflow state. It never
  approves its own candidate.
- **Reviewer task:** reviews only the requested base-to-target snapshot without
  modifying candidate code. It returns exactly `APPROVED` or
  `CHANGES_REQUESTED`, the target SHA reviewed, and blocking findings when
  present.

Loop-state ownership is coordination responsibility, not a third agent identity.

## Core Loop

1. In the invoking task, implement or remediate the bounded change and run the
   relevant deterministic checks.
2. Identify an exact immutable candidate SHA. Do not review a mutable working
   tree or an ambiguous “latest” state. If producing the SHA would require an
   unauthorized commit or another state-changing action, finish **Blocked** and
   request that authority.
3. Send the Reviewer one compact request:

   ```text
   Role: read-only reviewer; do not modify candidate code.
   Review: <base SHA>...<target SHA>
   Scope: <review scope>
   Return: APPROVED or CHANGES_REQUESTED, the reviewed target SHA, and blocking findings.
   Approval is valid only for this target SHA.
   ```

4. Wait for the Reviewer and compare its reported SHA with the requested target:
   - On `APPROVED` for the same SHA, confirm the candidate SHA is unchanged and
     run or inspect the fresh deterministic checks needed for the completion
     claim. Then finish **Complete**.
   - On `CHANGES_REQUESTED` for the same SHA, keep only the blocking findings in
     the invoking task. Fix them here, run checks, produce a new exact target
     SHA, and restart review. Never forward findings to an external Writer.
   - On a missing or mismatched SHA, an unrecognized decision, or a Reviewer
     candidate-code write, finish **Blocked** without accepting the review.

## Stop Conditions

- Stop **Blocked** when the Reviewer violates its role, scope expands, task
  identity becomes ambiguous, immutable candidate evidence is missing, a task
  requests a user-only approval, or the maximum fix rounds are exhausted.
- A new target SHA invalidates every earlier approval.
- Reviewer approval establishes only this loop's review gate. It does not grant
  authority to commit, push, merge, release, deploy, or access production.
- Do not add pair IDs, message IDs, persistent ledgers, or parallel messages
  unless observed failures show that the single-Reviewer sequential protocol is
  insufficient.

## Boundaries

- Do not use this Skill when the invoking task is a pure coordinator over an
  external Writer and Reviewer. That delegated-pair topology is unsupported.
- Use `codex-task-create` only for an explicit task-creation request.
- Use `codex-task-manage` for a one-off task lookup, status check, message, or
  lifecycle action.
- Use the appropriate review skill when the main request is the review itself.
- Use current-session subagents when delegated results should return here
  without becoming user-owned task history.

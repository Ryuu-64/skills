---
name: codex-task-write-review-loop
description: "Use when the user wants two exact existing user-visible Codex tasks to operate as a sole writer/fixer and a read-only reviewer through a bounded implementation-review-remediation loop. Coordinates task messages, binds every review to an exact candidate snapshot, and keeps the invoking task as the workflow-state owner. Prefer codex-task-create for new tasks, codex-task-manage for one-off task actions, and review skills for standalone review. 中文触发：双 session 写审闭环、一个 task 写和修另一个只读审。"
metadata:
  version: "1.0.0"
  source: "Original by Ryuu"
  tags: "codex, task, coordination, review"
---

# Codex Task Write Review Loop

Coordinate two exact existing Codex tasks through one bounded write-review-fix
loop. The invoking task is the coordinator; it does not require a third formal
task.

## Entry Gate

1. Require native Codex task read, message, and wait capabilities. If any
   required capability is unavailable, finish **Unavailable** without using
   local session files as a substitute.
2. Resolve two distinct exact task handles. Apply `codex-task-manage` target
   resolution when exact handles were not supplied; never message a guessed
   task.
3. Establish the goal, bounded write scope, base SHA, relevant completion
   checks, and maximum fix rounds. Ask only for missing information that would
   change the candidate or completion decision.

## Role Contract

- **Coordinator:** owns loop state, sends one request at a time, checks evidence,
  and alone reports the loop complete. It does not modify candidate code or
  replace the reviewer's qualitative judgment.
- **Writer:** is the only task allowed to modify candidate code. It implements
  and fixes, then returns the exact target SHA, checks run with results, and
  blockers. It does not approve its own candidate.
- **Reviewer:** reviews the requested base-to-target snapshot without modifying
  candidate code. It returns exactly `APPROVED` or `CHANGES_REQUESTED`, the
  target SHA reviewed, and blocking findings when present.

## Core Loop

1. Send the writer one compact request:

   ```text
   Role: sole writer/fixer.
   Goal: <outcome>
   Scope: <allowed changes>
   Base SHA: <base>
   Return: target SHA, checks with results, and blockers.
   Do not approve or declare the whole loop complete.
   ```

2. Wait for the writer. Do not start review until the writer returns an exact
   candidate SHA. Missing or ambiguous snapshot identity leaves the loop
   **Blocked**.
3. Send the reviewer one compact request:

   ```text
   Role: read-only reviewer; do not modify candidate code.
   Review: <base SHA>...<target SHA>
   Scope: <review scope>
   Return: APPROVED or CHANGES_REQUESTED, the reviewed target SHA, and blocking findings.
   Approval is valid only for this target SHA.
   ```

4. Wait for the reviewer and compare its reported SHA with the requested target:
   - On `APPROVED` for the same SHA, confirm the candidate SHA is unchanged and
     run or inspect the fresh deterministic checks needed for the completion
     claim. Then finish **Complete**.
   - On `CHANGES_REQUESTED`, send only the blocking findings to the writer. Require
     a new exact target SHA and review that new snapshot from the start.
   - On a missing or mismatched SHA, an unrecognized decision, or a reviewer
     candidate-code write, finish **Blocked** without accepting the review.

## Stop Conditions

- Stop **Blocked** when either role violates its contract, scope expands, task
  identity becomes ambiguous, required evidence is missing, a task requests a
  user-only approval, or the maximum fix rounds are exhausted.
- A new target SHA invalidates every earlier approval.
- Reviewer approval establishes only this loop's review gate. It does not grant
  authority to commit, push, merge, release, deploy, or access production.
- Do not add pair IDs, message IDs, persistent ledgers, or parallel messages
  unless observed failures show that the single-pair sequential protocol is
  insufficient.

## Boundaries

- Use `codex-task-create` when the requested formal tasks do not yet exist.
- Use `codex-task-manage` for a one-off task lookup, status check, message, or
  lifecycle action.
- Use the appropriate review skill when the main request is the review itself.
- Use current-session subagents when delegated results should return here
  without becoming user-owned task history.

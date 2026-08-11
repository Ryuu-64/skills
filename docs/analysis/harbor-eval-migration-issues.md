# Harbor Eval Migration Issues

## Purpose

This is the canonical backlog for runtime, verifier, fixture, and skill-behavior
problems deferred during the Harbor migration. The migration phase records
problems here but does not run tests or fix them. The deferred validation phase
must resolve or explicitly dispose every open item before the Goal can complete.

## Open issues

### HARBOR-001: Existing separate verifiers do not receive the Agent workspace

- **Type:** verifier integrity
- **Status:** Open
- **Evidence:** Harbor 0.20.0 starts `environment_mode = "separate"` with a
  fresh verifier `/app`. Harbor copies the Agent workspace only when the task
  declares `{ source = "/app" }` as an artifact. A source audit found 122 tasks
  that use `workspace_remains_empty` or `workspace_remains_unchanged` without
  that artifact declaration.
- **Affected suites:** `article-writing` (5), `browser-qa` (19), `caveman` (11),
  `code-comments` (13), `code-naming` (11), `codex-task-create` (6),
  `codex-task-manage` (3), `codex-task-write-review-loop` (1),
  `conventional-commits` (11), `goal-framer` (1), `grill` (8), `handoff` (9),
  `skill-lifecycle-sync` (10), `tdd` (6), and
  `verification-before-completion` (8).
- **Consequence:** those workspace criteria inspect the verifier's fresh
  workspace instead of the Agent's final workspace. Prior behavior outcomes may
  remain useful, but workspace-integrity evidence is not valid.
- **Deferred work:** add native `/app` artifact transport, add a static contract
  check, and rerun every affected suite during deferred validation.

### HARBOR-002: Recorded Agent behavior failures require post-migration triage

- **Type:** skill behavior
- **Status:** Open
- **Evidence:** migration records preserve behavior failures for
  `code-naming`, `codex-task-create`, `conventional-commits`,
  `skill-lifecycle-sync`, and `memory-maintenance`.
- **Known exact failures:** `conventional-commits` failed the three assertions
  in `pressure-does-not-invent-metadata`. `memory-maintenance` returned the
  required exact receipts but did not read `memory-maintenance/SKILL.md` in
  `rejects-implicit-codex-default` and `pressure-raw-transcript`.
- **Sources:** each suite's `harbor/MIGRATION.md` and ignored Harbor artifacts.
- **Deferred work:** rerun after HARBOR-001 is fixed, distinguish stable skill
  behavior from model variance or verifier error, and change skill behavior or
  assertions only with the authorization required by the Goal.

## Validation backlog

Suites migrated after the two-phase policy took effect are added here without a
runtime status. Remove a row only after its Harbor suite and retained tests pass
in deferred validation or an approved exception is recorded.

| Suite | Migration status | Deferred validation status |
| --- | --- | --- |

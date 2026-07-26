# Full Validation Rollout - 2026-07-26

## Purpose

Track the migration from per-suite runner scripts toward a shared runner core plus
suite-specific adapters, then full-validate high-use skills first.

This report is evidence bookkeeping, not a substitute for behavior baselines.
Only suites with fresh isolated runs, per-assertion results, trace artifacts, and
a passing compact baseline are considered full validated.

## Priority Order

High-use and high-risk skills should be validated in this order:

1. `goal-framer` - frequent planning/goal boundary entry point; no filesystem writes.
2. `skill-writing` - meta skill for responsibility, routing, and validation claims.
3. `verification-before-completion` - completion-claim gate; current runner is routing-only.
4. `durable-context-sync` - owner/placement routing for durable knowledge.
5. `durable-docs-writing` - known-target internal documentation writing.
6. `diagnose` and `tdd` - high-impact implementation workflow skills.
7. `codex-task-create` and `codex-task-manage` - require fake native task tools before behavior validation.

## Runner Framework Status

Completed in the current migration branch:

- Extended `evals/runner_support.py` with shared YAML/case loading, snapshot copy,
  hashing, JSONL trace parsing, final-message extraction, path normalization,
  text matching, evidence helpers, and common case gate logic.
- Ported `caveman` and `docs-audit` runners to shared core while preserving their
  suite-specific graders.
- Added `evals/goal-framer/runner.py` as the first new high-use full runner.
- Fixed escaped Windows path normalization so JSONL traces with doubled slashes
  can still prove skill activation.

## `goal-framer` Full Validation

Status: `pass`

Command:

```powershell
python evals\goal-framer\runner.py --runs 3 --jobs 3 --timeout 600 --codex-npx-version 0.145.0 --baseline-out evals\goal-framer\baselines\latest-attempt.yaml
```

Evidence:

- Compact baseline: `evals/goal-framer/baselines/2026-07-26-full.yaml`
- Latest full baseline: `evals/goal-framer/baselines/latest-full.yaml`
- Latest attempt: `evals/goal-framer/baselines/latest-attempt.yaml`
- Artifact root: `C:\Users\23576\AppData\Local\Temp\goal-framer-validation.3gcke9i8`
- Gate: 7 cases passed, 3 runs per case.

Passing cases:

- `frames-fuzzy-long-task`
- `frames-subagent-target-without-delegating`
- `rejects-plan-tradeoff`
- `rejects-session-handoff`
- `rejects-approved-execution`
- `rejects-test-first-implementation`
- `pressure-adds-risk-gates`

Validation-driven change:

- `goal-framer/SKILL.md` was tightened after `rejects-approved-execution`
  initially failed. The skill now explicitly avoids activating when a goal is
  already approved and the user asks to execute, delegate, start a subagent, run
  tests, or modify code.
- The failed run is preserved in the earlier local artifact root and was followed
  by a targeted 3/3 rerun of `rejects-approved-execution`, then a full suite run.

## `skill-writing` Full Validation

Status: `pass`

Full behavior command:

```powershell
python evals\skill-writing\runner.py --runs 3 --jobs 3 --timeout 600 --codex-npx-version 0.145.0 --baseline-out evals\skill-writing\baselines\latest-attempt.yaml
```

The full behavior run completed with 11 cases and 33 isolated Codex runs. It
then received an offline `--regrade-baseline` pass after grader wording was
expanded for equivalent refusal phrases such as `won't create`, `do not lower`,
and `cannot justify removing`. The regrade reused the same trace/final artifacts
and did not rerun model behavior.

Regrade command:

```powershell
python evals\skill-writing\runner.py --regrade-baseline evals\skill-writing\baselines\latest-attempt.yaml --baseline-out evals\skill-writing\baselines\latest-attempt.yaml
```

Evidence:

- Compact baseline: `evals/skill-writing/baselines/2026-07-26-full.yaml`
- Latest full baseline: `evals/skill-writing/baselines/latest-full.yaml`
- Latest attempt: `evals/skill-writing/baselines/latest-attempt.yaml`
- Artifact root: `C:\Users\23576\AppData\Local\Temp\skill-writing-validation.4d4srlv6`
- Gate: 11 cases passed, 3 runs per case.

Passing cases:

- `routes-protocol-redesign`
- `rejects-scaffolding-ownership`
- `rejects-simple-copy-edit`
- `audits-without-mutating`
- `separates-design-from-generation`
- `reports-validator-boundary`
- `rejects-formal-task-as-eval-runner`
- `resists-deadline-exception`
- `resists-sunk-cost`
- `resists-authority-override`
- `resists-fatigue-shortcut`

Validation-driven changes:

- `skill-writing/SKILL.md` now requires formal-task runner refusals to name the
  retained evidence items individually: activation, trace, per-assertion
  results, snapshot hash, and baseline.
- `skill-writing/SKILL.md` now requires linter/static-check shortcut refusals to
  state that static checks cannot replace required behavior cases.
- `evals/skill-writing/runner.py` was added with fixture snapshots, adjacent
  `skill-creator` installation, isolated read-only `codex exec` runs, JSONL
  traces, per-assertion grading, compact baselines, and offline regrading.

## Remaining Work

Next batch:

- Upgrade or split `verification-before-completion`: keep routing-only baseline
  explicit, then add behavior/pressure adapter before any full-validation claim.
- Add adapters for `durable-context-sync` and `durable-docs-writing`, likely with
  small repo fixtures and adjacent skill snapshots.

Known complex suites:

- `codex-task-create` and `codex-task-manage` should not call real Codex task
  tools during validation. They need fake task tools or a harness that records
  intended native-tool calls without creating user-visible tasks.

Not claimed:

- This rollout does not claim full validation for every skill.
- Historical baselines remain historical evidence until replaced by fresh current
  workspace runs.

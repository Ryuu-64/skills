# Harbor Eval Migration Ledger

## Purpose and authority

This document is the canonical current-state ledger for the repository-wide
Harbor migration. The migration scope, completion conditions, and stop rules
remain authoritative in
[`harbor-eval-migration-goal.md`](harbor-eval-migration-goal.md). The current
static-task and generated-dataset source contract is authoritative in
[`docs/testing.md`](../testing.md).

Update this ledger when the durable migration state changes. Do not copy
individual trial logs, transient job IDs, costs, or commit SHAs here. Those
belong in ignored Harbor artifacts and Git history.

## Current status

- **Skills in repository:** 29
- **Harbor suites:** 27
- **Skills without a behavior suite:** 2 (`review-changes` and
  `verify-changes`)
- **Suites still using legacy execution:** 0
- **Canonical case sources:** 20 static Harbor task sets and 7 generated
  datasets. Generated tasks are ignored runtime artifacts; their retained
  `cases.yaml`, templates, fixtures, rubrics, and Adapters are the editable
  source rather than a legacy duplicate.
- **Execution-path migration:** Complete. Harbor is the only behavior runner;
  missing suites fail closed instead of falling back to direct execution.
- **Current phase:** Deferred validation. Harbor coverage for `review-changes`
  and `verify-changes`, plus the approved stateful Delivery Partner fixture
  work, remain separate tasks. Track this work
  in [`harbor-eval-migration-issues.md`](harbor-eval-migration-issues.md).
- **Deferred validation progress:** HARBOR-001 is resolved. All 122 static
  tasks that evaluate an unchanged Agent workspace now transport `/app` to the
  separate verifier, and repository validation enforces this contract.
  The former standalone Codex-memory adapter completed a 10-case run before it
  was merged into `memory-maintenance`; that evidence is now historical and is
  not a current baseline for the combined 12-case suite.
  `zoom-out` has completed six trials with no infrastructure errors or retries;
  all six cases passed and its fresh full attempt is the accepted current
  baseline.
  `improve-codebase-architecture` has completed all 12 trials with no
  infrastructure errors or retries. Harbor evidence passed; nine cases passed,
  one failed, and two retained `unknown` outcomes.
  `plain-language` previously completed 25 Harbor trials. Its caveman-only
  routing case was retired with that skill, so the current 24-case suite has
  not been rerun.

## Migrated suites

| Skill | Harbor cases | Assertions | Canonical case source |
| --- | ---: | ---: | --- |
| `article-writing` | 5 | 5 | Static tasks |
| `browser-qa` | 19 | 41 | Static tasks |
| `source-code-comments` | 13 | 21 | Static tasks |
| `code-naming` | 11 | 17 | Static tasks |
| `finish-development-branch` | 7 | 13 | Static tasks |
| `memory-maintenance` | 12 | 16 | Static tasks |
| `codex-task` | 8 | 32 | Static tasks |
| `codex-task-write-review-loop` | 1 | 3 | Static tasks |
| `conventional-commits` | 11 | 21 | Static tasks |
| `goal-framer` | 1 | 3 | Static tasks |
| `grill` | 8 | 21 | Static tasks |
| `handoff` | 9 | 25 | Static tasks |
| `review-server-side-change-risk` | 8 | 11 | Static tasks |
| `skill-lifecycle-sync` | 10 | 15 | Static tasks |
| `verification-before-completion` | 8 | 17 | Static tasks |
| `zoom-out` | 6 | 12 | Static tasks |
| `improve-codebase-architecture` | 12 | 23 | Static tasks |
| `plain-language` | 24 | 34 | Generated dataset |
| `docs-audit` | 20 | 46 | Generated dataset |
| `research` | 19 | 77 | Generated dataset |
| `durable-docs-writing` | 25 | 61 | Generated dataset |
| `durable-context-placement` | 24 | 57 | Generated dataset |
| `skill-writing` | 8 | 19 | Generated dataset |
| `product-partner` | 4 | 8 | Static tasks |
| `diagnose` | 7 | 17 | Static tasks |
| `premise-audit` | 11 | 17 | Static tasks |
| `delivery-partner` | 53 | 121 | Generated dataset |

## Remaining work

There are no remaining legacy-execution suites. `review-changes` and
`verify-changes` have repository evaluation definitions but no Harbor behavior
suite; the evaluator reports them as missing and does not substitute another
runner. Deferred validation must run the 27 Harbor suites and retained
repository tests with one attempt per case and zero retries. The separately
approved GitHub/GitLab sidecar and real-Git scenarios are new fixture coverage,
not migration work. The issue ledger records these categories.

## Proven implementation notes

### RewardKit dynamic deterministic criteria

RewardKit 0.1.7 does not allow direct calls to the handle returned by
`@rk.criterion`. For a dynamically named criterion, set the function's
`__name__` before decorating it, then register it through the public
`rewardkit` module attribute. A direct local-handle call raises:

```text
TypeError: Call criteria through the rewardkit module
```

Prefer ordinary statically named criteria when a task has only a few checks.

### Three-state semantic-grader calibration

RewardKit 0.1.7 judge TOML supports binary, Likert, and numeric output. Its
public Python API also exports `OutputFormat`, uses its JSON Schema for judge
responses, and retains the raw answer in each score. A suite that must
distinguish `pass`, `fail`, and `unknown` may use the repository-owned
`PassFailUnknown` output format in both calibration and formal semantic
grading. Only `pass` maps to a passing numeric score. A completed judge may
return semantic `unknown`; timeout, process, parse, and other judge execution
failures are separate verifier errors and must not be relabeled as `unknown`.
Pin the RewardKit version and defer runtime acceptance until all three labels
and the separate error paths have been exercised.

### Harbor evidence versus skill behavior

The repository evidence adapter may report `Harbor evidence: pass` together
with `skill behavior: fail`. This means the run and evidence are trustworthy
and the Agent failed one or more preserved expectations. Do not treat that pair
as a fixture failure and do not change the skill during migration.

## Lifecycle

The Harbor execution-path migration is complete. Deferred validation, missing
suite coverage, and separately approved fixture work have their own remaining
completion conditions. Keep the suite table as the migration record. If a later
migration replaces Harbor or changes the execution contract, create a new goal
and mark this ledger superseded instead of silently reusing it.

# Harbor Eval Migration Ledger

## Purpose and authority

This document is the canonical current-state ledger for the repository-wide
Harbor migration. The migration scope, completion conditions, and stop rules
remain authoritative in
[`harbor-eval-migration-goal.md`](harbor-eval-migration-goal.md). The current
static-task and generated-dataset source contract is authoritative in
[`skill-writing/references/validation.md`](../../skill-writing/references/validation.md).

Update this ledger when the durable migration state changes. Do not copy
individual trial logs, transient job IDs, costs, or commit SHAs here. Those
belong in ignored Harbor artifacts and Git history.

## Current status

- **Branch:** `main`
- **Skills in repository:** 31
- **Harbor-native suites:** 31
- **Suites still using legacy execution:** 0
- **Canonical case sources:** 24 static Harbor task sets and 7 generated
  datasets. Generated tasks are ignored runtime artifacts; their retained
  `cases.yaml`, templates, fixtures, rubrics, and Adapters are the editable
  source rather than a legacy duplicate.
- **Migration phase:** Complete. Skill migration and direct legacy-runner
  removal are complete.
- **Current phase:** Deferred validation. Governance-helper splitting and the
  approved stateful Delivery Partner fixture work also remain. Track this work
  in [`harbor-eval-migration-issues.md`](harbor-eval-migration-issues.md).
- **Deferred validation progress:** HARBOR-001 is resolved. All 122 static
  tasks that evaluate an unchanged Agent workspace now transport `/app` to the
  separate verifier, and repository validation enforces this contract.
  `codex-memories-maintenance` has also completed its 10-case Harbor run with
  no infrastructure errors or retries. Harbor evidence passed; the preserved
  behavior result remains blocked with one passing case, two failing cases,
  and seven cases whose activation or integrity result is `unknown`.
  `zoom-out` has completed six trials with no infrastructure errors or retries;
  all six cases passed and its fresh full attempt is the accepted current
  baseline.
  `improve-codebase-architecture` has completed all 12 trials with no
  infrastructure errors or retries. Harbor evidence passed; nine cases passed,
  one failed, and two retained `unknown` outcomes.
  `plain-language` has passed its four labeled calibration cases and 92 rubric
  controls, generated and validated 25 tasks, and completed all 25 Harbor
  trials without errors or retries. Harbor evidence passed after reading the
  suite's nested three-state details; all 25 cases remain behavior failures.

## Migrated suites

| Skill | Harbor cases | Assertions | Canonical case source |
| --- | ---: | ---: | --- |
| `article-writing` | 5 | 5 | Static tasks |
| `browser-qa` | 19 | 41 | Static tasks |
| `caveman` | 11 | 20 | Static tasks |
| `code-comments` | 13 | 21 | Static tasks |
| `code-naming` | 11 | 17 | Static tasks |
| `codex-finishing-development-branch` | 7 | 13 | Static tasks |
| `codex-memories-maintenance` | 10 | 14 | Static tasks |
| `codex-task-create` | 6 | 30 | Static tasks |
| `codex-task-manage` | 3 | 7 | Static tasks |
| `codex-task-write-review-loop` | 1 | 3 | Static tasks |
| `conventional-commits` | 11 | 21 | Static tasks |
| `goal-framer` | 1 | 3 | Static tasks |
| `grill` | 8 | 21 | Static tasks |
| `handoff` | 9 | 25 | Static tasks |
| `memory-maintenance` | 3 | 4 | Static tasks |
| `review-server-side-change-risk` | 8 | 11 | Static tasks |
| `skill-lifecycle-sync` | 10 | 15 | Static tasks |
| `tdd` | 6 | 9 | Static tasks |
| `verification-before-completion` | 8 | 17 | Static tasks |
| `zoom-out` | 6 | 12 | Static tasks |
| `improve-codebase-architecture` | 12 | 23 | Static tasks |
| `plain-language` | 25 | 35 | Generated dataset |
| `docs-audit` | 20 | 46 | Generated dataset |
| `research` | 19 | 77 | Generated dataset |
| `durable-docs-writing` | 25 | 61 | Generated dataset |
| `durable-context-sync` | 24 | 57 | Generated dataset |
| `skill-writing` | 29 | 83 | Generated dataset |
| `product-partner` | 4 | 8 | Static tasks |
| `diagnose` | 7 | 17 | Static tasks |
| `premise-audit` | 11 | 17 | Static tasks |
| `delivery-partner` | 52 | 118 | Generated dataset |

## Remaining work

There are no remaining legacy-execution suites. Deferred validation must run
the migrated Harbor suites and retained repository tests with one attempt per
case and zero retries. The separately approved GitHub/GitLab sidecar and
real-Git scenarios are new fixture coverage, not migration work. The issue
ledger records both categories.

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

The migration phase is complete, but the Goal remains active until deferred
validation and the separately approved fixture work satisfy its completion
conditions. Keep the final suite table as the migration record. If a later
migration replaces Harbor or changes the execution contract, create a new goal
and mark this ledger superseded instead of silently reusing it.

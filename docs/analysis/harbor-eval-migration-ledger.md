# Harbor Eval Migration Ledger

## Purpose and authority

This document is the canonical progress ledger and execution runbook for the
repository-wide Harbor migration. The migration scope, completion conditions,
and stop rules remain authoritative in
[`harbor-eval-migration-goal.md`](harbor-eval-migration-goal.md). The accepted
artifact dispositions remain authoritative in
[`harbor-eval-disposition-audit.md`](harbor-eval-disposition-audit.md).

Update this ledger after each skill migration is committed and pushed. Do not
copy individual trial logs, transient job IDs, costs, or commit SHAs here. Those
belong in ignored Harbor artifacts and Git history.

## Current status

- **Branch:** `main`
- **Skills in repository:** 31
- **Harbor-native suites:** 31
- **Suites still using legacy execution:** 0
- **Canonical case sources:** 21 static Harbor task sets and 10 generated
  datasets. Generated tasks are ignored runtime artifacts; their retained
  `cases.yaml`, templates, fixtures, rubrics, and Adapters are the editable
  source rather than a legacy duplicate.
- **Execution authorization:** Continue the remaining migrations one skill at
  a time. During this phase, do not run tests or fix deferred problems; record
  them in [`harbor-eval-migration-issues.md`](harbor-eval-migration-issues.md).
  Do not request confirmation between ordinary migrations. Apply the Goal's
  stop rules whenever a migration would change behavior, assertions,
  dependencies, shared boundaries, or an approved exception.
- **Completion state:** Skill migration and direct legacy-runner removal are
  complete. Deferred validation, governance-helper splitting, and the approved
  stateful Delivery Partner fixture work remain.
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

## Completed suites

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
| `product-partner` | 4 | 8 | Generated dataset |
| `diagnose` | 7 | 17 | Generated dataset |
| `premise-audit` | 11 | 17 | Generated dataset |
| `delivery-partner` | 52 | 118 | Generated dataset |

## Pending suites

There are no remaining legacy-execution suites. The separately approved
GitHub/GitLab sidecar and real-Git scenarios are new fixture coverage, not a
legacy runner caller, and remain tracked in the issue ledger.

## Standard migration procedure

### Preconditions

- Work on `feat/harbor-eval-integration` unless the user changes the branch.
- The worktree contains no unrelated staged changes.
- Read the Goal, this ledger, and the target suite's current cases, runner,
  runner tests, fixtures, and baseline.
- Preserve every prompt, case ID, activation expectation, assertion statement,
  grader, and `critical` flag unless the user separately approves a change.

### 1. Inventory one suite

Record the legacy case and assertion counts. Identify which runner checks are:

- Harbor-owned orchestration and must disappear;
- repository-owned deterministic evidence and must move to RewardKit;
- semantic assertions and must move unchanged to `judge.toml`;
- fixture state or behavior that must move into the Harbor task environment.

Do not edit the skill during a behavior-preserving migration.

### 2. Select the proven task pattern

- **No external state:** Use a normal Harbor task with an isolated workspace,
  activation checks, deterministic checks, and semantic criteria.
- **Workspace fixture:** Put the case's initial files under the task environment.
  When the verifier uses `environment_mode = "separate"`, declare the Agent
  workspace (normally `/app`) as a task artifact. Harbor then collects the
  final Agent workspace and re-materializes it at the same path in the verifier
  container. Without that artifact declaration, RewardKit's `/app` is the
  verifier's fresh empty workspace, not the Agent's workspace.
- **Stateful external tool:** Use a Docker Compose sidecar and streamable HTTP
  MCP. Keep state and call logs in the sidecar. Stop the Agent container before
  the collect hook copies final state and logs into the separate verifier.

Each case gets a fresh Harbor trial. Do not share or reset mutable state across
cases. Expose the full relevant tool surface when tool choice is part of the
behavior under test.

### 3. Implement the selected Harbor form

Create `evals/<skill>/harbor/job.yaml`. Use direct task directories when the
suite is small and needs no meaningful transformation. Use an approved
generated dataset only when its case volume, fixtures, calibration, or evidence
mapping justify the Adapter layer; in that form, keep one editable dataset
source and treat generated tasks as disposable runtime artifacts.
Use:

- `n_attempts: 1`;
- `retry.max_retries: 0`;
- `deepseek/deepseek-v4-flash` for the Agent;
- `deepseek-v4-flash` for RewardKit semantic judges;
- Codex `0.147.0` and `reasoning_effort: high` until the repository pins a new
  shared version.

Install only the skills the original case makes available or requires. Do not
add prompt text that tells the Agent which skill, tool, entity, or route the
test expects unless that text already exists in the legacy prompt or harness.

### 4. Verify the mapping statically

Run a static comparison that proves:

- the Harbor suite has the same number of cases and assertions;
- every old case/assertion ID exists exactly once;
- statements, graders, critical flags, activation expectations, and user
  prompts are unchanged;
- Harbor task manifests and Python verifier files parse successfully.

Do not run Harbor, RewardKit, unit tests, integration tests, or the repository
validator during the migration phase. Record any implementation uncertainty or
known failure in the issue ledger instead of repairing it now.

### 5. Apply the static migration gate

The source migration is ready for cleanup when:

- every legacy case and assertion has exactly one Harbor equivalent;
- prompts, activation expectations, statements, graders, and critical flags
  are unchanged;
- every repository-owned fixture and test responsibility has been retained or
  moved to a named Harbor or repository test artifact;
- no unresolved disposition choice or Goal stop condition remains;
- all known runtime or behavior concerns are recorded in the issue ledger.

### 6. Remove only the replaced legacy files

After the gate passes:

- for a static task set, remove `evals/<skill>/cases.yaml` after its content is
  canonical in `harbor/tasks/`;
- for an approved generated dataset, retain `cases.yaml` as canonical input and
  ensure generated tasks are ignored, reproducible, and never hand-edited;
- remove `evals/<skill>/runner.py` when Harbor/RewardKit owns all its remaining
  responsibilities;
- remove runner-only tests;
- retain or move tests for repository-owned fixture, state-transition, schema,
  baseline, or contract behavior.

Do not remove shared execution code while any pending suite calls it.

### 7. Finish one suite

Run only source-level checks that do not execute tests, such as:

```text
git diff --check
```

Update the two tables in this ledger. Commit only that suite and the ledger
update, then push `feat/harbor-eval-integration`. Use a commit message shaped
like:

```text
feat(evals): migrate <skill phrase> to Harbor
```

Proceed directly to the next pending suite unless a Goal stop rule applies.

### 8. Deferred validation after all migrations

After no legacy skill runner or shared caller remains, run every migrated
Harbor suite, retained repository test, and repository-wide validator. Use one
attempt per Harbor case and zero retries. Resolve every open issue in the issue
ledger, then rerun affected suites before claiming completion.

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

## Stop conditions

Stop and ask the user when any action would:

- change, split, rename, add, or remove an existing assertion;
- change a skill's behavior or prompt meaning;
- add or replace a dependency;
- introduce a repository-owned workaround for a Harbor or RewardKit limitation;
- delete repository-owned fixture, state, baseline, or contract logic;
- require a new shared abstraction whose boundary is not already approved;
- mutate a real external service or merge/push to `main`.

Ordinary implementation choices within the proven patterns above do not need a
new confirmation.

## Lifecycle

When all suites have migrated, remove the remaining shared legacy execution
code, run repository-wide verification, and mark this ledger **Complete**. Keep
the final tables as the migration record. If a later migration replaces Harbor
or changes the execution contract, create a new goal and mark this ledger
superseded instead of silently reusing it.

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

- **Branch:** `feat/harbor-eval-integration`
- **Skills in repository:** 31
- **Harbor-native suites:** 17
- **Suites still using legacy execution:** 14
- **Execution authorization:** Continue the remaining migrations one skill at
  a time. Do not request confirmation between ordinary migrations. Apply the
  Goal's stop rules whenever a migration would change behavior, assertions,
  dependencies, shared boundaries, or an approved exception.
- **Completion state:** In progress. Shared legacy execution code must remain
  until its last caller migrates.

## Completed suites

| Skill | Harbor cases | Assertions | Legacy case/runner duplicate removed |
| --- | ---: | ---: | --- |
| `article-writing` | 5 | 5 | Yes |
| `browser-qa` | 19 | 41 | Yes |
| `caveman` | 11 | 20 | Yes |
| `code-comments` | 13 | 21 | Yes |
| `code-naming` | 11 | 17 | Yes |
| `codex-finishing-development-branch` | 7 | 13 | Yes |
| `codex-task-create` | 6 | 30 | Yes |
| `codex-task-manage` | 3 | 7 | Yes |
| `codex-task-write-review-loop` | 1 | 3 | Yes |
| `conventional-commits` | 11 | 21 | Yes |
| `goal-framer` | 1 | 3 | Yes |
| `grill` | 8 | 21 | Yes |
| `handoff` | 9 | 25 | Yes |
| `review-server-side-change-risk` | 8 | 11 | Yes |
| `skill-lifecycle-sync` | 10 | 15 | Yes |
| `tdd` | 6 | 9 | Yes |
| `verification-before-completion` | 8 | 17 | Yes |

## Pending suites

The order favors suites that can reuse a proven pattern before suites that need
large fixtures or unresolved RewardKit capabilities.

| Order | Skill | Legacy cases | Assertions | Fixture files | Current constraint |
| ---: | --- | ---: | ---: | ---: | --- |
| 1 | `memory-maintenance` | 3 | 4 | 0 | Small suite; verify memory-store side effects |
| 2 | `codex-memories-maintenance` | 10 | 14 | 3 | Filesystem and memory lifecycle fixture |
| 3 | `zoom-out` | 6 | 12 | 20 | Workspace fixture migration |
| 4 | `improve-codebase-architecture` | 12 | 23 | 17 | Workspace fixture migration |
| 5 | `plain-language` | 25 | 35 | 0 | Large semantic suite |
| 6 | `docs-audit` | 20 | 46 | 0 | Specialized documentation assertions |
| 7 | `research` | 19 | 77 | 9 | Evidence and source fixture variants |
| 8 | `durable-docs-writing` | 25 | 61 | 0 | Large specialized runner |
| 9 | `durable-context-sync` | 24 | 57 | 49 | Large ownership/placement fixtures |
| 10 | `skill-writing` | 29 | 83 | 0 | Largest specialized validation protocol |
| 11 | `product-partner` | 33 | 76 | 0 | Large shared-runner suite |
| 12 | `diagnose` | 7 | 17 | 0 | Blocked by tri-state and pre-trial calibration gap |
| 13 | `premise-audit` | 11 | 17 | 0 | Blocked by tri-state and pre-trial calibration gap |
| 14 | `delivery-partner` | 48 | 110 | 0 | Requires the separate GitHub/GitLab and real Git fixture work |

Fixture-file counts describe the current legacy tree only. They do not measure
case difficulty and must not be used to drop or merge fixture behavior.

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

### 3. Implement the native suite

Create `evals/<skill>/harbor/job.yaml` and one task directory per legacy case.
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

### 4. Verify the mapping before an LLM run

Run a static comparison that proves:

- the Harbor suite has the same number of cases and assertions;
- every old case/assertion ID exists exactly once;
- statements, graders, critical flags, activation expectations, and user
  prompts are unchanged;
- Harbor task manifests and Python verifier files parse successfully.

Run the repository validator:

```text
<python> skill-writing/scripts/skill_eval.py check
```

### 5. Run Harbor

Use the repository entry point for the complete migration gate:

```text
<python> skill-writing/scripts/skill_eval.py run \
  --skill <skill> \
  --allow-llm \
  --full \
  --harbor-command <harbor-executable>
```

Set `PYTHONUTF8=1` for the Harbor process on Windows. A migration run must use
one attempt per case and zero retries.

If one new verifier mechanism needs an infrastructure probe, run one task
directly with Harbor's `--path` option before the full suite. Harbor 0.20.0 does
not accept the repository wrapper's current `--case-id` expansion when the job
configuration already supplies the dataset. This probe is not the canonical
full-suite evidence.

### 6. Apply the migration gate

The execution migration passes when:

- every expected trial completes;
- no trial has `exception_info` or fixture failure;
- every legacy assertion has a non-unknown recorded outcome;
- failures in Agent behavior remain failures and are not rewritten or hidden;
- ignored artifacts contain the trajectory and any required fixture evidence.

The skill does not need to pass every behavior assertion for its execution
system to migrate. A behavior failure and an infrastructure failure are
different results.

### 7. Remove only the replaced legacy files

After the gate passes:

- remove `evals/<skill>/cases.yaml` after its content is canonical in Harbor;
- remove `evals/<skill>/runner.py` when Harbor/RewardKit owns all its remaining
  responsibilities;
- remove runner-only tests;
- retain or move tests for repository-owned fixture, state-transition, schema,
  baseline, or contract behavior.

Do not remove shared execution code while any pending suite calls it.

### 8. Finish one suite

Run:

```text
<python> skill-writing/scripts/skill_eval.py check
git diff --check
```

Update the two tables in this ledger. Commit only that suite and the ledger
update, then push `feat/harbor-eval-integration`. Use a commit message shaped
like:

```text
feat(evals): migrate <skill phrase> to Harbor
```

Proceed directly to the next pending suite unless a Goal stop rule applies.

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

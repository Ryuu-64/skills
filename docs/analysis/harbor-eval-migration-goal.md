# Harbor Eval Migration Goal

## Status

Harbor is the only behavior-execution path and no legacy direct-execution
runner remains. Suite coverage is not complete: the canonical current-state
ledger records the skills that have Harbor suites and the skills that do not.
Deferred behavior validation and the separately approved stateful Delivery
Partner fixture work remain outside this cleanup.

## Goal

Make Harbor the repository's single skill-evaluation execution environment.
First determine, with evidence, which existing evaluation files Harbor replaces,
which repository-specific responsibilities must remain, and which mixed files
must be split. Then migrate skills one at a time without losing behavior or
discarding unrelated work.

## Scope

- Audit the existing evaluation code, tests, fixtures, cases, baselines,
  validators, result processing, and documentation.
- Classify every relevant artifact as:
  - **remove**: Harbor or RewardKit provides the responsibility;
  - **retain**: the repository owns the responsibility;
  - **split**: the artifact mixes both responsibilities and must be separated.
- Record the classification and its evidence before deleting code.
- Define a migration order only after the classification is complete.
- Migrate one skill at a time to Harbor tasks and RewardKit verification. A
  suite may use directly maintained native tasks or an approved deterministic
  dataset source that generates complete Harbor tasks; it must not maintain
  both as editable authorities.
- During the migration phase, prove behavior coverage by an exact static
  old-to-new case, prompt, assertion, grader, critical-flag, fixture, and
  repository-owned-test mapping before deleting that skill's old runner and
  runner-only tests.
- Remove shared legacy execution code only after no retained or unmigrated
  skill depends on it.
- Continue the GitHub/GitLab and Delivery Partner work only after the general
  evaluation boundary is settled.

## Responsibilities Harbor or RewardKit may replace

These are candidates for removal, not automatic deletions:

- launching Codex trials;
- per-trial isolation and concurrency;
- skill installation and MCP registration;
- retry and trial orchestration;
- trajectory and artifact collection;
- generic verifier execution and reward aggregation;
- project wrappers that only reproduce Harbor commands or parse its console
  output.

## Repository responsibilities to preserve

- skill-specific cases, fixtures, expected behavior, and prohibited behavior;
- custom deterministic or model-based verification criteria not supplied by
  Harbor or RewardKit;
- GitHub/GitLab fixture state and platform behavior;
- official MCP contract snapshots and drift checks;
- real Git fixture behavior;
- Ready, Issue-linking, review, check, pipeline, and merge semantics;
- acceptance-baseline and artifact-governance rules that remain useful with
  Harbor results;
- repository validation and English/Chinese synchronization rules.

## Completed migration protocol

The following protocol records how the completed source migration was
performed. It is not a procedure for starting additional suite migrations.

1. Produce a complete responsibility and dependency inventory.
2. For each file, state `remove`, `retain`, or `split`, with the caller and the
   replacement or retained purpose.
3. Identify uncommitted changes that overlap a proposed removal or split.
4. Present the inventory and proposed skill order for user confirmation.
5. For one confirmed skill only:
   - map every old case and assertion to its Harbor task and RewardKit check;
   - implement the selected Harbor form and record whether its canonical case
     source is static tasks or an approved generated dataset;
   - verify the static one-to-one mapping without running tests;
   - record any known or suspected runtime, verifier, fixture, or behavior
     problem in [`harbor-eval-migration-issues.md`](harbor-eval-migration-issues.md);
   - delete only that skill's superseded runner and runner-only tests.
6. Repeat step 5 for the next confirmed skill.
7. When all callers have migrated, delete the superseded shared execution and
   grading code and update documentation and repository validation.
8. Only after every skill and shared caller has migrated, enter the deferred
   validation phase: run the Harbor suites and retained repository tests, fix
   recorded problems, and rerun affected coverage.
9. Run repository-wide validation and confirm no legacy execution entry point
   remains.

## Two-phase execution policy

- **Execution-path migration — complete:** migrate one skill at a time, preserve old logic, perform
  static mapping checks, record problems, commit, and push the feature branch.
  Do not run Harbor jobs, unit tests, integration tests, repository test
  commands, or fix deferred runtime and behavior problems during this phase.
- **Deferred validation phase — current:** run explicitly authorized Harbor
  suites, resolve the issue ledger, and collect the completion evidence required
  below. Skills without a Harbor suite remain recorded gaps rather than using a
  non-Harbor fallback.

## Non-goals

- Do not delete all old runners before their responsibilities are inventoried.
- Do not preserve a legacy execution path merely to avoid migrating a skill.
- Do not recreate Harbor or RewardKit behavior in repository wrappers.
- Do not delete cases, fixtures, business assertions, baselines, or governance
  merely because their current file also contains legacy execution code.
- Do not redesign skill behavior during a behavior-preserving migration unless
  the user separately approves it.
- Do not mutate real GitHub or GitLab projects.
- Do not push, merge, publish, or alter `main` without the user's separate
  authorization.

## Completion conditions

- Every relevant evaluation artifact has an evidence-backed `remove`, `retain`,
  or `split` disposition.
- Every skill with existing evaluations has been migrated and verified one at
  a time, or is explicitly listed as an approved exception.
- Every retained old case and assertion has a traceable Harbor/RewardKit
  equivalent.
- No repository entry point launches the legacy direct Codex evaluation runner.
- No repository code duplicates Harbor trial orchestration or RewardKit's
  generic verification execution.
- Harbor-native tasks complete without retries hiding failures, and the
  repository records infrastructure integrity separately from skill behavior.
- Repository-specific fixtures, contracts, business rules, baselines, and
  validation still pass their applicable tests.
- Delivery Partner English and Chinese behavior remains synchronized.
- The final diff contains no unrelated or unapproved changes.

## Verification

The following commands and runtime checks are deferred until the migration
phase is complete. Static old-to-new mapping and source inspection remain
required during migration.

- Dependency searches prove there are no callers of removed entry points.
- Each migrated skill has a recorded old-to-new case/assertion mapping.
- Each migrated skill's native Harbor job completes all expected trials and
  preserves every required reward, including `fail` and `unknown` outcomes.
- Unit and integration tests cover retained repository-owned logic.
- Repository validation, `git diff --check`, and the relevant full test suite
  pass.
- `verification-before-completion` reviews the evidence before completion is
  claimed.

## Stop and confirmation rules

Stop and ask the user before:

- discarding, overwriting, or deleting an uncommitted change;
- choosing a disposition when evidence supports more than one materially
  different boundary;
- dropping or changing an old case, assertion, baseline rule, or behavior;
- fixing a migration order whose tradeoffs materially affect later work;
- adding or replacing a dependency;
- accepting a Harbor limitation with a repository-owned workaround;
- changing the English or Chinese skill's behavior;
- pushing, merging, publishing, or mutating an external service.

Do not silently work around a stopped condition. Report the affected files,
evidence, choices, and consequences, then wait for confirmation.

## Context and lifecycle

- Repository: `C:\Workspace\MiscWorkspace\skills`
- Working branches must start from the latest verified `origin/main`; the
  current branch and base commit belong in Git history rather than this durable
  contract.
- Runtime: `C:\Workspace\runtimes\python-3.14.6`.
- Current migration state and remaining work are maintained in
  [`harbor-eval-migration-ledger.md`](harbor-eval-migration-ledger.md) and
  [`harbor-eval-migration-issues.md`](harbor-eval-migration-issues.md).
- Existing unrelated workspace changes belong to the user and must be
  preserved unless the user explicitly authorizes their removal.
- This file is the canonical contract for the Harbor migration goal. Progress
  and transient command output belong in the Goal or test artifacts, not here.

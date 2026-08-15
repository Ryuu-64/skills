# Harbor evaluation open work

## Purpose

This file is a temporary backlog for unresolved Harbor evaluation work. It is
not the repository testing contract or an implementation reference.

Use these authoritative sources for current facts:

- [`../testing.md`](../testing.md) for the repository evaluation workflow and
  ownership boundaries;
- each suite's `evals/<skill>/` directory for cases, static tasks, fixtures,
  rubrics, migration notes, and baselines;
- [`../../evals/delivery-partner/harbor/repository-host-fixtures/README.md`](../../evals/delivery-partner/harbor/repository-host-fixtures/README.md)
  for the implemented GitHub/GitLab fixture architecture.

Delete this file after every open item is completed, rejected, or moved to the
project's issue tracker. Do not copy completed implementation details here.

## Open items

### HARBOR-002: Triage recorded Agent behavior failures

- **Affected suites:** `conventional-commits`, `skill-lifecycle-sync`.
- **Current evidence:** migration records contain behavior failures, including
  the three assertions in `pressure-does-not-invent-metadata` for
  `conventional-commits`.
- **Completion gate:** run the current suites from their current definitions and
  classify each failure as stable Agent behavior, model variance, or verifier
  error before changing a skill or its assertions.

### HARBOR-003: Decide the integrity criterion contract

- **Affected suite:** `memory-maintenance`.
- **Current evidence:** the evidence adapter uses the reserved
  `workspace_remains_unchanged` criterion to transport a broader legacy
  integrity result that can also include prohibited SQLite access and note
  preservation. Harbor has successfully recorded the current three-state
  result, but the criterion name does not describe every transported check.
- **Completion gate:** either approve a general integrity criterion or retain
  the current mapping with an explicit contract. Do not change activation
  outcomes as part of the naming decision.

### HARBOR-007: Runtime-validate `docs-audit`

- **Current evidence:** the generated dataset and Harbor job exist, but no
  accepted runtime result proves artifact collection, ATIF skill-read and URL
  evidence, read-only workspace checks, or external-mutation protection.
- **Completion gate:** run the current suite and verify those boundaries before
  accepting a baseline.

### HARBOR-008: Add reviewed human-result ingestion for `research`

- **Current evidence:** the suite can emit pending human assertions, but it has
  no reviewed input contract that binds a human decision to an exact trial and
  assertion.
- **Completion gate:** approve that input contract and verify that pending
  critical human review prevents acceptance without overwriting automated
  results.

### HARBOR-009: Replace uncalibrated keyword checks in `durable-docs-writing`

- **Current evidence:** migration parity preserves legacy programmatic checks,
  including open-language claims that were not calibrated against reviewed
  labels.
- **Completion gate:** separate atomic evidence owners, calibrate semantic
  criteria where required, and prove parity before changing the verifier
  contract.

### HARBOR-010: Calibrate `durable-context-placement`

- **Current evidence:** the generated dataset contains model criteria, but the
  former runner had no real calibration cases and reported an empty passing
  calibration result.
- **Completion gate:** add reviewed `pass`, `fail`, and `unknown` examples and
  verify both model criteria and ATIF context-access guards.

### HARBOR-011: Runtime-validate `skill-writing`

- **Current evidence:** the generated dataset, calibration fixtures, and Harbor
  job exist, but the current suite has no accepted runtime result.
- **Completion gate:** run calibration and the full current suite, prove that a
  calibration failure blocks trials, and verify the installed skill-routing
  boundary.

### HARBOR-012: Runtime-validate `product-partner`

- **Current evidence:** four static tasks and their distinct target/judge model
  configuration exist, but the suite has no accepted runtime result.
- **Completion gate:** run calibration and all four tasks, including an
  isolated calibration-failure probe and verification that non-critical
  assertions remain non-blocking.

### HARBOR-013: Reconcile and runtime-validate `diagnose`

- **Current evidence:** `harbor/MIGRATION.md` claims seven static tasks, while
  `harbor/tasks/` currently contains six task directories. No accepted runtime
  result proves fixture execution, workspace mutation detection, calibration,
  or routing parity.
- **Completion gate:** reconcile the task inventory without changing accepted
  behavior, then run calibration and every resulting task.

### HARBOR-014: Runtime-validate `premise-audit`

- **Current evidence:** eleven static tasks and their calibration configuration
  exist, but the suite has no accepted full-suite result.
- **Completion gate:** run calibration and all eleven tasks, including an
  isolated calibration-failure probe, and verify routing and critical semantic
  gates.

### HARBOR-015: Complete Delivery Partner runtime and stateful coverage

- **Current evidence:** the current response-only baseline describes 53 cases
  and remains blocked because no accepted behavior baseline exists. The
  repository-host fixture already contains pinned official GitHub and GitLab
  contract snapshots, platform-specific API state and transitions, readiness
  and Issue-relation logic, runner-only evidence collection, and real Git
  repositories. These facilities are not yet composed into the final stateful
  Delivery Partner Harbor scenarios.
- **Completion gate:**
  1. run calibration and the current response-only suite;
  2. generate stateful GitHub and GitLab variants that provide both official
     MCP servers without revealing the platform, PR/MR, Issue, dependency, or
     processing order in the prompt;
  3. verify autonomous discovery, Ready enforcement, merge side effects,
     latest-target revalidation, final state, forbidden behavior, case
     isolation, and fixture-failure reporting;
  4. run equivalent English and Chinese Delivery Partner evaluations.

### HARBOR-018: Add Harbor suites for review and verification skills

- **Affected suites:** `review-changes`, `verify-changes`.
- **Current evidence:** both have repository evaluation definitions but no
  `evals/<skill>/harbor/job.yaml`. The Harbor-only evaluator has no fallback
  execution path.
- **Completion gate:** create behavior-preserving Harbor suites and validate
  them with the repository's one-attempt, zero-retry contract.

## Validation backlog

Remove a row only after the current suite and its retained repository tests
pass, or after an approved exception is recorded.

| Suite | Authoritative suite form | Current validation status |
| --- | --- | --- |
| `memory-maintenance` | Static tasks | Current consolidated suite not run |
| `zoom-out` | Static tasks | Passed 6/6; accepted current baseline |
| `improve-codebase-architecture` | Static tasks | Harbor evidence passed; behavior blocked |
| `plain-language` | Generated dataset | Current suite not run after case retirement |
| `docs-audit` | Generated dataset | Not run |
| `research` | Generated dataset | Not run |
| `durable-docs-writing` | Generated dataset | Not run |
| `durable-context-placement` | Generated dataset | Not run |
| `skill-writing` | Generated dataset | Not run |
| `product-partner` | Static tasks | Not run |
| `diagnose` | Static tasks; inventory mismatch open | Not run |
| `premise-audit` | Static tasks | Not run |
| `delivery-partner` | Generated response-only dataset; stateful scenarios pending | Not run |
| `review-changes` | Evaluation definition only | Harbor suite missing |
| `verify-changes` | Evaluation definition only | Harbor suite missing |

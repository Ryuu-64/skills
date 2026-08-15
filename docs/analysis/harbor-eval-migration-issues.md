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

### HARBOR-007: Runtime-validate `docs-audit`

- **Current evidence:** the generated dataset and Harbor job exist, but no
  accepted runtime result proves artifact collection, ATIF skill-read and URL
  evidence, read-only workspace checks, or external-mutation protection.
- **Completion gate:** run the current suite and verify those boundaries before
  accepting a baseline.

### HARBOR-008: Add reviewed human-result ingestion

- **Affected suites:** every suite with `grader: human`, including `research`.
- **Current evidence:** suites can emit pending human assertions, but the
  repository has no reviewed input contract that binds a human decision to an
  exact trial and assertion.
- **Completion gate:** separately design and approve that contract before
  implementing it; pending critical human review must continue to block
  acceptance.

### HARBOR-009: Runtime-validate `durable-docs-writing`

- **Current evidence:** the adapter now preserves each assertion's declared
  deterministic, model, or human evidence owner. A shared calibration runner
  has not been designed or connected.
- **Completion gate:** design the shared calibration path, then generate and
  verify parity before accepting a baseline.

### HARBOR-010: Calibrate `durable-context-placement`

- **Current evidence:** the suite still lacks a reviewed calibration set and a
  shared calibration runner.
- **Completion gate:** design the shared calibration path, then verify model
  criteria and ATIF context-access guards.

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

### HARBOR-013: Runtime-validate `diagnose`

- **Current evidence:** authoritative static tasks exist. No accepted runtime
  result proves fixture execution, workspace mutation detection, calibration,
  or routing parity.
- **Completion gate:** run calibration and the current suite.

### HARBOR-014: Runtime-validate `premise-audit`

- **Current evidence:** eleven static tasks and their calibration configuration
  exist, but the suite has no accepted full-suite result.
- **Completion gate:** run calibration and all eleven tasks, including an
  isolated calibration-failure probe, and verify routing and critical semantic
  gates.

### HARBOR-015: Complete Delivery Partner runtime and stateful coverage

- **Current evidence:** the response-only suite and repository-host fixture
  components exist, but they are not yet composed into stateful Harbor tasks.
- **Completion gate:**
  1. run calibration and the current response-only suite;
  2. add minimal stateful variants without revealing platform, PR/MR, Issue,
     dependency, or processing order;
  3. verify autonomous discovery, Ready enforcement, merge side effects,
     latest-target revalidation, final state, forbidden behavior, case
     isolation, and fixture-failure reporting;
  4. run equivalent English and Chinese Delivery Partner evaluations.

### HARBOR-018: Add Harbor suites for review and verification skills

- **Affected suites:** `review-changes`, `verify-changes`.
- **Current evidence:** both use the shared response-only generator and retain
  `cases.yaml` as the maintained case source. Runtime validation has not run.
- **Completion gate:** generate, validate, and run both Harbor suites without
  changing their accepted behavior.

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
| `diagnose` | Static tasks | Not run |
| `premise-audit` | Static tasks | Not run |
| `delivery-partner` | Generated response-only dataset; stateful tasks pending | Not run |
| `review-changes` | Evaluation definition only | Harbor suite missing |
| `verify-changes` | Evaluation definition only | Harbor suite missing |

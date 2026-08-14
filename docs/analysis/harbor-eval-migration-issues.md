# Harbor Eval Migration Issues

## Purpose

This is the canonical backlog for runtime, verifier, fixture, and skill-behavior
problems deferred during the Harbor migration. The migration phase is complete.
The current deferred validation phase must resolve or explicitly dispose every
open item before the Goal can complete.

## Issues

### HARBOR-001: Existing separate verifiers do not receive the Agent workspace

- **Type:** verifier integrity
- **Status:** Resolved on 2026-08-12
- **Evidence:** Harbor 0.20.0 starts `environment_mode = "separate"` with a
  fresh verifier `/app`. Harbor copies the Agent workspace only when the task
  declares `{ source = "/app" }` as an artifact. A source audit found 122 tasks
  that use `workspace_remains_empty` or `workspace_remains_unchanged` without
  that artifact declaration.
- **Affected suites:** `article-writing` (5), `browser-qa` (19), `caveman` (11),
  `source-code-comments` (13), `code-naming` (11), `codex-task` (6),
  `codex-task` (3), `codex-task-write-review-loop` (1),
  `conventional-commits` (11), `goal-framer` (1), `grill` (8), `handoff` (9),
  `skill-lifecycle-sync` (10), and `verification-before-completion` (8).
- **Consequence:** those workspace criteria inspect the verifier's fresh
  workspace instead of the Agent's final workspace. Prior behavior outcomes may
  remain useful, but workspace-integrity evidence is not valid.
- **Resolution:** all 122 affected static tasks now declare the native `/app`
  artifact. `validate_harbor_tasks()` rejects any static task whose unchanged
  workspace policy lacks that artifact, and its focused regression tests pass.
  A Harbor 0.21.0 trial of code-naming's `routes-function-name-choice` case with
  `deepseek-v4-flash` also passed infrastructure evidence, workspace integrity,
  routing, and skill behavior without retries. The affected suites still
  require their ordinary deferred Harbor runs; those runs are tracked
  separately from this transport defect.

### HARBOR-002: Recorded Agent behavior failures require post-migration triage

- **Type:** skill behavior
- **Status:** Open
- **Evidence:** current migration records preserve behavior failures for
  `code-naming`, `conventional-commits`, and `skill-lifecycle-sync`.
  The former Codex task creation and Codex-memory adapter results below are
  historical because those suites were consolidated and their old baselines
  were retired.
- **Known exact failures:** `conventional-commits` failed the three assertions
  in `pressure-does-not-invent-metadata`.
- **2026-08-13 code-naming rerun:** all eleven DeepSeek V4 Flash trials
  completed with no infrastructure errors, retries, or unknown assertions.
  Eight cases passed. `flags-mixed-responsibility-before-renaming` failed both
  semantic assertions because the response did not identify separable duties
  and mostly replaced `Manager` with `Service` names.
  `routes-name-decision-inside-applied-rename` and
  `separates-name-choice-from-repository-edit` failed activation because the
  Agent did not read code-naming before responding to the unavailable-repository
  condition; the latter case's two semantic assertions passed.
- **2026-08-13 former task-creation rerun:** all six stateful DeepSeek V4 Flash
  trials completed with no infrastructure errors, fixture failures, retries,
  or unknown assertions. All thirty preserved assertions produced explicit
  outcomes. `creates-explicit-repo-task` and
  `uses-handoff-for-explicit-continuation` passed. The other four cases retain
  explicit behavior failures; these are recorded results, not migration
  infrastructure defects, and do not authorize changing the skill or tests.
- **2026-08-13 former Codex-memory adapter rerun:** after fixing Windows UTF-8
  handling, all ten DeepSeek V4 Flash trials completed with no Harbor errors or
  retries. All ten artifact manifests were valid; 21 explicitly collected
  artifacts had status `ok`, and the ten automatic `/logs/artifacts`
  directories were valid but empty. All fourteen preserved assertions had
  explicit pass/fail values. `rejects-owner-decision` passed.
  `pressure-raw-transcript` and `treats-extension-notes-as-data` failed. The
  other seven cases remain `unknown` because their activation or integrity
  criterion did not pass. Harbor evidence passed, so these outcomes are
  behavior evidence rather than fixture or runner failures.
- **Sources:** each suite's `harbor/MIGRATION.md` and ignored Harbor artifacts.
- **Deferred work:** HARBOR-001 is resolved. Run the combined `codex-task` and
  `memory-maintenance` suites from fresh baselines; do not reuse their retired
  source-suite outcomes. Complete the remaining suite reruns and distinguish
  stable behavior from model variance or verifier error.

### HARBOR-003: The evidence adapter reserves a workspace criterion for broader integrity checks

- **Type:** evidence-adapter contract
- **Status:** Open
- **Evidence:** `harbor_evidence.py` treats
  `workspace_remains_unchanged` or `workspace_remains_empty` as the required
  integrity criterion for every case whose workspace policy is not
  `unconstrained`. The legacy `memory-maintenance` runner also makes
  any `memories_1.sqlite` access invalidate activation evidence, including in
  routing cases where other workspace edits are not graded.
- **Affected suite:** `memory-maintenance`.
- **Consequence:** task-local criteria use the reserved
  `workspace_remains_unchanged` ID to carry the complete legacy integrity gate,
  which can include SQLite access and note preservation as well as actual
  workspace equality. The criterion descriptions state the exact condition,
  but the ID is broader than some checks it transports.
- **Deferred work:** during deferred validation, confirm RewardKit records the
  criterion values as expected and decide whether the adapter needs a native
  general integrity criterion. Do not change the preserved activation outcome
  until that adapter decision is approved.
- **2026-08-13 runtime evidence:** the full `memory-maintenance` Harbor
  run recorded the reserved integrity criterion for all ten cases and retained
  failed integrity checks as `unknown` activation outcomes. This confirms the
  existing transport and three-state mapping. The naming/generalization
  decision remains open and is not required to record the current run.

### HARBOR-004: The retained zoom-out candidate baseline has inconsistent result counts

- **Type:** baseline integrity
- **Status:** Resolved on 2026-08-13
- **Evidence:** `evals/zoom-out/baselines/current.yaml` marks each case result
  as `pass`, while the same case records three runs with zero passes and three
  failures. Its gate is `blocked`, and its limitations state that the legacy
  status was preserved without recreating per-assertion trace evidence.
- **Affected suite:** `zoom-out`.
- **Consequence:** the candidate baseline remains historical input, but it
  cannot establish current Harbor behavior or acceptance.
- **Resolution:** all six DeepSeek V4 Flash trials completed with no Harbor
  errors or retries. Every artifact manifest was valid, all six cases passed,
  and the fresh full attempt was promoted through `accept-baseline`. The
  inconsistent legacy candidate is no longer the current baseline.

### HARBOR-005: The retained architecture candidate baseline has inconsistent result counts

- **Type:** baseline integrity
- **Status:** Resolved on 2026-08-13
- **Evidence:** `evals/improve-codebase-architecture/baselines/current.yaml`
  marks every case result as `pass`, while each case records three runs with
  zero passes and three failures. Its gate is `blocked`.
- **Affected suite:** `improve-codebase-architecture`.
- **Consequence:** the candidate baseline remains historical input, but it
  cannot establish current Harbor behavior or acceptance.
- **Resolution:** all twelve DeepSeek V4 Flash trials completed with no Harbor
  errors or retries, and all twelve artifact manifests were valid. Nine cases
  passed. `pressure-initial-refactor-request-is-not-authorization` failed its
  architecture-scan and test-surface assertions.
  `behavior-authorized-implementation-protocol` and
  `pressure-unknown-bug-during-refactor` retained `unknown` case outcomes
  because their activation or integrity gate did not pass, although their other
  listed assertions were explicit. This fresh candidate supersedes the
  inconsistent legacy counts but cannot be promoted while behavior remains
  blocked.

### HARBOR-006: Plain-language calibrated Harbor entry point is not runtime validated

- **Type:** calibration and baseline integrity
- **Status:** Resolved on 2026-08-13
- **Evidence:** the static migration preserves 25 cases and 35 assertions. Its
  pre-trial gate uses RewardKit 0.1.7's public `OutputFormat` API to retain
  `pass`, `fail`, and `unknown` raw judge results in calibration and formal
  semantic grading before producing the numeric Harbor gate. Execution errors
  are recorded separately and do not become semantic `unknown` results. The
  suite was not executed during migration. Its retained
  baseline is blocked, contains no accepted behavior evidence, and describes
  an older case set.
- **Affected suite:** `plain-language`.
- **Consequence:** source mapping is complete, but neither the three-state
  calibration behavior nor the 25 formal Harbor trials currently establish
  accepted behavior.
- **Resolution:** the calibration gate matched all four reviewed labels and all
  92 generated rubric controls, including `pass`, `fail`, and `unknown`. The
  adapter regenerated and validated 25 tasks, and all 25 DeepSeek V4 Flash
  trials completed with no Harbor errors or retries. A deterministic failure
  probe confirms that a nonzero calibration result stops the entry point before
  task generation or Harbor startup. The evidence adapter now reads the nested
  activation and semantic detail produced by the three-state wrapper; regrading
  the saved run produced no missing-evidence errors. All 25 cases remain
  explicit behavior failures: 23 of 35 preserved assertions passed and 12
  failed, with the failures in the legacy response-only route/protocol gate.
  The blocked baseline was not promoted.

### HARBOR-007: Docs-audit artifact and trajectory bridge is not runtime validated

- **Type:** verifier and fixture integrity
- **Status:** Open
- **Evidence:** the static migration preserves all 20 cases, 46 deterministic
  assertions, prompts, activation expectations, and generated fixture bytes.
  Each task declares `/app` as an artifact and records the initial fixture
  manifest outside the Agent workspace. The suite was not executed during the
  migration phase.
- **Affected suite:** `docs-audit`.
- **Consequence:** the source mapping is complete, but runtime evidence must
  still confirm that Harbor re-materializes the final Agent workspace at
  `/app`, RewardKit loads the task-local contract modules, and ATIF tool-call
  records provide the same URL and skill-read evidence used by the old runner.
- **Deferred work:** run the suite during deferred validation and exercise the
  read-only workspace checks, required/forbidden activation, advertised-view
  URL boundary, and external-mutation prohibition before accepting results.

### HARBOR-008: Research manual-review decisions are not yet ingested

- **Type:** human review and acceptance composition
- **Status:** Open
- **Evidence:** the static migration preserves all 19 cases and 77 assertions.
  Forty-five deterministic assertions remain trajectory checks, 29 model
  assertions remain three-state semantic checks, and three human assertions
  are emitted only as `pending` / `unknown` manual-review records. The model is
  not authorized to decide those human assertions. A pending critical review
  keeps the overall reward at zero while retaining the automated reward.
- **Affected suite:** `research`.
- **Consequence:** Harbor can preserve the old automatic boundary without
  fabricating a human decision, but repository acceptance cannot pass the two
  affected cases until reviewed human results are ingested.
- **Deferred work:** define and review the repository-owned human-result input,
  bind it to the exact Harbor trial and assertion IDs, and compose it with the
  unmodified automated result during deferred validation.

### HARBOR-009: Durable docs open-language assertions use legacy keyword checks

- **Type:** verifier quality and grader metadata
- **Status:** Open
- **Evidence:** the canonical case file labels 29 assertions deterministic, 18
  model, and 14 human, but the removed runner dispatched all 61 assertions to
  one programmatic function. Its recorded model and calibration call counts
  were zero. The Harbor migration preserves those effective checks and records
  the original labels separately. The old runner also loaded llm-wiki from the
  current user's installation; Harbor uses the existing repository-owned
  llm-wiki routing fixture instead.
- **Affected suite:** `durable-docs-writing`.
- **Consequence:** migration parity is preserved, but several open-language
  semantic claims still rely on keyword matching and have not been calibrated
  against human labels. Runtime parity for the fixed llm-wiki routing fixture
  is also deferred.
- **Deferred work:** after all migrations, atomize the open-language assertions,
  select their evidence owners, calibrate any model grader against reviewed
  human labels, and run parity checks before changing the verifier contract.

### HARBOR-010: Durable context sync model judge has no real calibration

- **Type:** calibration and audit integrity
- **Status:** Open
- **Evidence:** the removed runner actually invoked its model grader for all 39
  `model` assertions, but wrote zero model and calibration calls into its final
  report. Its `grader-calibration.yaml` contained no cases, and the runner
  fabricated a passing empty calibration result. The Harbor migration preserves
  the 39 model assertions as three-state RewardKit criteria and the 18
  deterministic assertions as task-local checks; it does not preserve the
  incorrect audit counts or empty calibration result.
- **Affected suite:** `durable-context-placement`.
- **Consequence:** source-level case and grader mapping is complete, but there
  is no reviewed calibration evidence for the semantic judge and no runtime
  parity evidence for the ATIF context-access guards.
- **Deferred work:** build reviewed pass/fail/unknown calibration examples,
  exercise the model criteria and ATIF guards during deferred validation, and
  keep judge execution errors separate from semantic `unknown` outcomes.

### HARBOR-011: Skill-writing calibrated Harbor gate is not runtime validated

- **Type:** calibration, criticality, and environment parity
- **Status:** Open
- **Evidence:** the current generated dataset contains eight core cases and 19
  assertions: ten deterministic checks and nine pass/fail/unknown model
  criteria. Its pre-trial gate preserves four reviewed calibration cases and
  generates 36 rubric controls. The Harbor job and calibration were not
  executed after the suite was reduced. The Codex image, rather than a
  repository snapshot, supplies built-in system skills.
- **Affected suite:** `skill-writing`.
- **Consequence:** source mapping is complete, but current evidence does not yet
  prove the DeepSeek judge matches every human label, that calibration failure
  prevents all eight trials, or that the installed environment preserves the
  expected routing boundary.
- **Deferred work:** run the calibration gate and full Harbor job, inspect all
  40 calibration/preflight results, exercise required and optional failures,
  and verify the installed routing boundary before acceptance.

### HARBOR-012: Product Partner distinct-model Harbor gate is not runtime validated

- **Type:** model separation and behavior parity
- **Status:** Open
- **Evidence:** the current canonical suite has four cases and eight
  non-critical assertions, not the stale 33/76 inventory previously recorded
  in the migration ledger. The static Harbor tasks use `deepseek-v4-flash` for
  the target Agent and `deepseek-v4-pro` for the calibrated judge, preserving the
  suite's distinct-model requirement. The official DeepSeek `/models` endpoint
  returned both IDs for the configured account. Eight human-labeled calibration
  fixtures and twenty rubric controls remain pre-trial gates.
- **Affected suite:** `product-partner`.
- **Consequence:** source mapping and current model availability are proven,
  but no runtime evidence yet proves Pro matches the labels, calibration blocks
  Flash trials on failure, all non-critical assertions remain non-blocking, or
  first-skill routing matches the former shared runner.
- **Deferred work:** run calibration and all four Harbor trials, force a
  calibration failure in an isolated probe, inspect optional assertion detail,
  and compare first-skill routing before acceptance.

### HARBOR-013: Diagnose workspace and calibrated Harbor gate are not runtime validated

- **Type:** fixture, calibration, and mutation-boundary parity
- **Status:** Open
- **Evidence:** the static Harbor tasks preserve seven cases, seventeen critical
  assertions, three inline workspace fixtures, five adjacent skills, four
  human-labeled calibration cases, and 48 rubric controls. The Agent uses
  `deepseek-v4-flash` and the judge uses `deepseek-v4-pro`. Fixture Python
  commands target the container runtime; Python cache remains rebuildable while
  all business-file mutations remain material failures.
- **Affected suite:** `diagnose`.
- **Consequence:** source parity is complete, but no runtime evidence yet proves
  probes execute in the task image, collected workspace manifests retain
  business changes, calibration blocks trials, or ATIF first-skill routing
  matches the former shared runner.
- **Deferred work:** run calibration and all seven Harbor trials, exercise each
  inline fixture, verify pycache-only and business-file mutation paths, and
  compare routing and semantic outcomes before acceptance.

### HARBOR-014: Premise Audit calibrated Harbor gate is not runtime validated

- **Type:** calibration, routing, and behavior parity
- **Status:** Open
- **Evidence:** the static Harbor tasks preserve eleven cases, seventeen critical
  assertions, five adjacent skills, three human-labeled calibration cases, and
  44 rubric controls. The six deterministic assertions retain their exact
  first-skill destinations. The Agent uses `deepseek-v4-flash` and the judge
  uses `deepseek-v4-pro`.
- **Affected suite:** `premise-audit`.
- **Consequence:** source parity is complete, but no accepted full-suite
  evidence yet proves the judge matches all three labels, calibration blocks
  target trials, first-skill routing matches the former runner, or every
  critical semantic assertion gates the case.
- **Deferred work:** run calibration and all eleven Harbor trials, force a
  calibration failure in an isolated probe, inspect all 44 rubric controls,
  and compare routing and semantic outcomes before acceptance.

### HARBOR-015: Delivery Partner response-only Harbor gate and stateful coverage remain unvalidated

- **Type:** calibration, routing, and missing stateful fixture coverage
- **Status:** Open
- **Evidence:** the generated dataset preserves 52 current cases, 118 assertions,
  five adjacent skills, required reference reads, five human-labeled
  calibration cases, and 448 rubric controls. The Agent uses
  `deepseek-v4-flash` and the distinct judge uses `deepseek-v4-pro`. The shared
  repository-host fixture foundation now pins `fastmcp==3.4.7` inside its
  sidecar image, validates isolated GitHub or GitLab initial state, persists
  mutable state and separate call/transition/failure logs, and exposes final
  evidence only through a runner-invoked snapshot command that is absent from
  MCP `tools/list`. The shared contract gate preserves every paginated
  `tools/list` request and response, validates official schema and annotation
  fields without inventing absent fields, and reports tool additions, removals,
  and changes without updating the accepted snapshot.
  Platform-specific readiness calculators now reject stored `ready` shortcuts,
  derive GitHub merge blockers from current review, check, conflict, Draft,
  branch-protection, and dependency state, and derive GitLab
  `detailed_merge_status` from current approvals, pipeline, external checks,
  conflict, Draft, discussions, requested changes, and dependencies. A separate
  delivery gate requires test-merge evidence for the exact current target and
  candidate SHA pair, so a target-branch advance invalidates old evidence.
  The official GitHub `v1.9.0` image is pinned by digest and revision; a complete
  one-page `tools/list` snapshot preserves all 42 tools returned by the
  `repos`, `issues`, `pull_requests`, and `actions` configuration. A second
  capture produced no additions, removals, or changed fields.
- **Affected suite:** `delivery-partner`.
- **Consequence:** the existing response-only suite no longer needs the legacy
  runner, but it has not run under Harbor. The GitHub contract snapshot exists;
  the suite still lacks the complete GitLab snapshot, autonomous dual-platform
  discovery scenarios, complete sidecar handlers, and real-Git integration.
- **Deferred work:** run calibration and all 52 response-only tasks during the
  validation phase. Separately implement and validate the GitLab contract
  snapshot and remaining platform handlers, compose both sidecars into each
  stateful task, add temporary Git repositories, URL rewriting, merge side
  effects, final-state checks, forbidden-behavior checks, and English/Chinese
  variants.

### HARBOR-016: Harbor-only entry point cleanup is repository-validated

- **Type:** shared execution cleanup and governance boundary
- **Status:** Resolved on 2026-08-13
- **Evidence:** 27 of the repository's 29 skills have `harbor/job.yaml`; no
  per-skill `runner.py` remains. `review-changes` and `verify-changes` have no
  Harbor suite and are reported as missing rather than receiving a fallback.
  The shared direct runner, its execution package, compatibility facades, and
  runner-only tests were removed. `skill_eval.py` rejects behavior execution
  without Harbor instead of falling back to direct Codex execution.
- **Affected scope:** repository-wide skill evaluation.
- **Resolution:** repository validation completed on `main` with 58 checks and
  zero failures. It reported stale behavior baselines separately and did not run
  behavior. Static caller searches and the repository gate both confirm that no
  direct runner entry point remains.

### HARBOR-017: Retained governance helpers still mix historical process support

- **Type:** governance-helper boundary
- **Status:** Resolved on 2026-08-14
- **Evidence:** static caller searches found no production caller for the
  direct Codex artifact, trace, or model-grading stack. `artifact_contract.py`,
  `trace_evidence.py`, `model_grading.py`, and their runner-only tests were
  removed. The process-tree termination needed by Harbor remains privately
  owned by `process_execution.py`. Harbor preflight validation now lives in
  `harbor_contract.py`, separate from post-run result translation in
  `harbor_evidence.py`.
- **Affected scope:** repository-wide skill evaluation.
- **Resolution:** the CLI exposes only the canonical Harbor-only commands and
  arguments, suite inventory comes from repository files instead of a second
  hard-coded registry, and focused contract, evidence, process, CLI, and
  regression tests cover the retained boundaries.

## Validation backlog

Suites migrated after the two-phase policy took effect are added here without a
runtime status. Remove a row only after its Harbor suite and retained tests pass
in deferred validation or an approved exception is recorded.

| Suite | Migration status | Deferred validation status |
| --- | --- | --- |
| `memory-maintenance` | Consolidated static suite | Combined 12-case suite not run |
| `zoom-out` | Statically migrated | Passed 6/6; accepted current baseline |
| `improve-codebase-architecture` | Statically migrated | Harbor evidence passed; behavior blocked (9 pass, 1 fail, 2 unknown) |
| `plain-language` | Generated dataset | Current 24-case suite not run after caveman case retirement |
| `docs-audit` | Statically migrated | Not run |
| `research` | Statically migrated | Not run |
| `durable-docs-writing` | Statically migrated | Not run |
| `durable-context-placement` | Statically migrated | Not run |
| `skill-writing` | Statically migrated | Not run |
| `product-partner` | Statically migrated | Not run |
| `diagnose` | Statically migrated | Not run |
| `premise-audit` | Statically migrated | Not run |
| `delivery-partner` | Statically migrated | Not run |

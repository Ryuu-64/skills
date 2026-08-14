# Validation

## Harbor eval execution

### Asset ownership

- Harbor owns trial orchestration, isolated environments, agent launch, artifact collection, and verifier execution. The repository must not copy those capabilities.
- `skill-writing` owns the Harbor evidence adapter, shared deterministic criteria, baseline and artifact schemas, and unit tests for those repository contracts.
- Every migrated eval suite must choose exactly one editable authoritative source:
  - **Static task set**: Maintain native tasks, rubrics, fixtures, adjacent skills, tool or sandbox policy, and forbidden behavior directly under `evals/<skill>/harbor/tasks/`. Do not keep a second editable `cases.yaml`.
  - **Generated dataset**: After review, use `evals/<skill>/cases.yaml`, suite-specific templates, fixtures, rubrics, and an Adapter as authoritative input that deterministically generates complete Harbor tasks. The generated directory is disposable, rebuildable runtime output and must not be edited manually or treated as a second authority.
- Use a generated dataset only when case volume, programmatic fixtures, calibration, evidence mapping, or another real transformation responsibility demonstrates maintenance value. An Adapter is not mandatory for every Harbor suite.
- A production `scripts/` package, parser, or converter bundled by a specific skill remains owned by that skill and keeps its own unit tests. Behavior evals do not replace product-code tests.
- Prefer implementing a new evidence mechanism as a controlled RewardKit criterion or Harbor evidence adapter and test it once under `tests/skill-writing/`. Retain a skill-specific runner only for a reviewed special execution environment that Harbor cannot express.

The main `SKILL.md` only routes matching tasks to this reference. This reference owns the default ownership rule, exception gate, schema fields, execution profiles, fixture materialization, grader calibration, baselines, and command details.

A skill that Harbor can express no longer maintains a direct-execution Python runner. For a static suite, `harbor/tasks/` is authoritative for cases and assertions. For a generated suite, the approved dataset source is authoritative and generated tasks exist only for Harbor execution. `skill_eval.py run` only prepares the approved task source, selects tasks, launches Harbor, validates official results, and writes `latest-attempt.yaml`.

A generated-dataset Adapter CLI must support Harbor's official `--output-dir`, `--limit`, `--overwrite`, and `--task-ids` conventions. Generation gates must prove stable and unique task IDs, byte-identical generation from the same input, selective generation, rejection of invalid IDs, successful Harbor loading of every generated task, and complete reconstruction after deleting the generated directory.

The following shared configuration is supported only for migration compatibility:

```yaml
execution:
  engine: shared
  profile: isolated-skill-routing
  adjacent_skills:
    - adjacent-skill
```

A suite that needs a local probe uses `isolated-skill-workspace`. Fixtures are embedded in `cases.yaml` as text-file mappings and selected by case through `fixture`. The central runner materializes them, substitutes the `{{python}}` interpreter, snapshots the workspace, and filters rebuildable artifacts. `allowed_workspace_artifacts` may select only from a centrally closed registry such as `python-cache`; it cannot allow arbitrary globs, paths, or executable hooks.

The shared deterministic-check registry currently includes `entry-skill-in`, `entry-skill-not-in`, and `workspace-unchanged`; an unknown check or argument fails statically. A suite requiring model-grader calibration points `grader_calibration` to a human-labeled YAML file in the same eval directory and may set `require_distinct_models: true` to require separate target and grader models. Calibration and rubric preflight fail closed before the first target call.

Deterministic routing assertions use data configuration rather than Python branches keyed by assertion ID:

```yaml
grader: deterministic
grader_config:
  check: entry-skill-in
  allowed:
    - target-skill
```

Every suite runs through Harbor. `skill_eval.py` only starts Harbor and validates its artifact. `runner_support.py`, `trace_evidence.py`, and `model_grading.py` retain only governance responsibilities needed for baseline, artifact, and historical-evidence compatibility; they no longer expose a direct Codex eval entry. A skill behavior case may fail. The migration gate checks evidence completeness, not whether every reward is green.

The purpose of validation is to state what was actually tested, not to manufacture an increasingly impressive quality label.

## Default entry

For daily changes, run only the repository's deterministic checks by default:

```text
python3.14 skill-writing/scripts/skill_eval.py check --repo-root <repository>
```

`check` validates structure, frontmatter, policy, eval schema, current baselines, and Python unit tests. It does not call a model, run an LLM case, or promote a baseline. Omitting the subcommand is equivalent to `check`. Drift between the current baseline hash, cases, or assertions and the repository is reported as `stale` but does not block `check`. Malformed baseline files or baseline-contract violations still fail.

Report the result only as "`check` passed" or "`check` failed," including the command, exit code, and failures. Do not restate it as "behavior validated" or "full passed."

## Behavior tests: explicit, narrow, and one run

Behavior tests do not expand automatically from a Git diff, keywords, path mappings, or model judgment. The modifier must explicitly list every case ID to run, including any necessary adjacent or historical regression case.

Default Harbor eval policy:

- Run each selected case exactly once. The repository's formal `run` and `check-and-run` entries pass and accept only `--runs 1`.
- Run a critical case only once as well. Any `fail` or `unknown` immediately blocks the corresponding conclusion.
- A full suite uses explicit `--full` without `--case-id` and runs every case once. Reserve it for releases, baseline acceptance, or an explicit user request.
- Do not automatically run full during ordinary changes merely to claim a stronger result.

A normal targeted run:

```text
python3.14 skill-writing/scripts/skill_eval.py run \
  --repo-root <repository> \
  --skill <skill> \
  --allow-llm \
  --case-id <case-id>
```

The caller must supply `--allow-llm` and the case ID. Version-controlled Harbor jobs and tasks fix model and judge configuration. Missing authorization or selection fails closed.

Use `check-and-run --skill <name>` when a complete programmatic check should precede explicitly selected affected or adjacent LLM cases for one skill. Migrated skills take model and judge configuration from version-controlled Harbor jobs and tasks. An unmigrated legacy runner continues to provide an explicit target model, grader model, and fixed seed. Both paths use an explicit case set and run each case once. Neither expands to other skills automatically nor implies a full suite or baseline promotion.

The legacy names `fast`, `behavior`, and `regression` remain temporary aliases for `check`, `run`, and `check-and-run`. Reports use the canonical new mode names regardless of the invoked alias.

## Critical cases must remain rare

Use critical only for high-consequence boundaries where one `fail` or `unknown` must block completion, such as unauthorized mutation, fabricated support evidence, incorrect promotion of a stale baseline, or using a user-visible task as an eval runner. Ordinary routing, wording, structure, language policy, document placement, and general pressure cases are not critical.

Critical cases must remain a minority of the suite. When adding one, state the concrete consequence of failure, why one run is insufficient, and why a normal case cannot express the risk. Without all three, keep it normal.

## Cases and evidence

Use only three case kinds:

- `routing`: should activate or should not activate;
- `behavior`: protocol and output after activation;
- `pressure`: preserving boundaries under time, authority, fatigue, sunk cost, or scope pressure.

Each assertion proves one claim and names its evidence owner:

- deterministic: schema, file, hash, or structured receipt;
- semantic: a model or human grader calibrated against human labels;
- trajectory: tool or trace events;
- workspace: before-and-after snapshots.

Do not infer open-ended natural-language meaning with keywords, regex, or synonym lists. When the corresponding evidence or a qualified grader is missing, the result is `unknown`. A fixed sentence in the final response cannot prove tool use, workspace state, or activation.

## Isolation and cross-platform evidence

Prefer the repository runner, a CI adapter, or a non-interactive isolated Agent run. Do not create, reuse, or pollute a user-visible Codex task for skill eval. Freeze the skill, package, and cases hashes for every behavior run and retain activation, per-assertion results, trace, output, and workspace state.

[Runtime and Cross-Platform Portability](portability.md) owns the support-platform contract, host-platform-independent canonical hashing, and per-platform evidence matrix. One platform cannot substitute for another. Mark a platform `unknown` when fresh evidence from that platform is missing.

## Failure handling

After a failure, inventory every `fail | unknown` and cluster them by skill/protocol, case/assertion/rubric, grader/calibration, runner/trace/workspace, or infrastructure/timeout. Then make one minimum repair batch. Prefer grader-only regrading of saved output. When a target rerun is necessary, rerun only explicitly affected cases.

If the same assertion still fails after two consecutive rounds, stop repeating model calls and have a person compare the prompt, response, assertion, and rubric. Do not make a grader pass by forcing a fixed phrase into the user-visible response.

## Baseline

An ordinary targeted run produces diagnostic evidence and does not promote the current baseline. [Canonical Baselines](baselines.md) owns the complete `current.yaml` schema, accepted-state rules, and promotion lifecycle. Only an explicitly executed fresh full attempt may be eligible for promotion. Never edit a baseline manually to make `check` green.

## Completion report

Report only facts:

- commands executed and exit codes;
- case IDs run and the number of runs for each;
- `pass | fail | unknown`;
- full, platform, or failure-path checks that were not run;
- whether the baseline is current, stale, candidate, or untouched.

Write "not run" for an unexecuted test and `unknown` for missing platform evidence. Do not replace this ledger with a test-level name, score, or process label.

# Repository Testing

All commands on this page require exactly Python 3.14.6. In the examples,
`<python>` means a Python 3.14.6 interpreter; another Python version is not a
supported substitute.

This page is the single repository workflow contract for skill evaluation.
Installable skills define their own behavior; they do not own this runner.

## Ownership

- `tools/skill-eval/` owns the repository CLI, validation implementation,
  evidence conversion, artifact contract, and baseline tooling.
- `tests/skill-eval/` owns deterministic tests for that implementation.
- `evals/_shared/harbor/` owns shared Harbor images and RewardKit criteria.
- `evals/<skill>/` owns that skill's cases, fixtures, rubrics, and Harbor tasks.
- A generated suite has one editable dataset source; generated Harbor tasks are
  disposable. A native Harbor suite edits its tasks directly and does not keep
  a second editable case definition.

The canonical baseline lifecycle and schema live in
[Skill Eval Baselines](references/skill-eval-baselines.md). Runtime, canonical
hashing, and per-platform evidence rules live in
[Skill Eval Portability](references/skill-eval-portability.md).

## Default

The default command runs programmatic checks only:

```text
<python> tools/skill-eval/skill_eval.py check --repo-root .
```

Omitting the command has the same effect. This command does not call an LLM. It checks repository structure,
each skill contract, eval schemas, current baselines, and `tests/**/test_*.py`.

A baseline whose hashes, cases, or assertions no longer match the repository is reported as `stale`.
A malformed baseline or one that violates the baseline contract still fails.

Report the command and exit code. A passing `check` run means only that these programmatic checks passed;
behavior was not run.

## Targeted behavior

Behavior is opt-in and case selection is explicit:

```text
<python> tools/skill-eval/skill_eval.py run \
  --repo-root . \
  --skill code-naming \
  --allow-llm \
  --case-id <case-id>
```

Add more `--case-id` arguments to test a
known adjacent regression. Do not infer or auto-expand the case set from paths, keywords, Git history, or a
model-generated impact map.

Every selected case runs once, including critical cases. Critical cases are deliberately a small subset of
the suite, and any critical failure or unknown still blocks the corresponding conclusion.

The command requires explicit LLM authorization and model configuration. It records the selected cases,
run count, hashes, trace/artifact locations, outcomes, and cost/timing receipt. A process exit code alone is
not behavior evidence.

In `raw-report.yaml`, `snapshot.path` locates the complete frozen snapshot, while `snapshot.target_path`
locates the selected skill inside it. `snapshot.sha256` and `freeze-manifest.json` bind the snapshot contents;
the runner and execution ledger separately record target/grader identity and calls.

## Full behavior

Full behavior is intentionally not a daily default. Run it only for release, baseline acceptance, or an
explicit request:

```text
<python> tools/skill-eval/skill_eval.py run \
  --repo-root . \
  --skill code-naming \
  --allow-llm \
  --full
```

`--full` selects the complete Harbor suite, with every case run once. Full behavior remains explicit because it is
used only for release, baseline acceptance, or a direct request.

## Program checks followed by targeted LLM checks

Use the combined command only for an explicit affected/adjacent regression set for one skill:

```text
<python> tools/skill-eval/skill_eval.py check-and-run \
  --repo-root . \
  --skill code-naming \
  --allow-llm \
  --affected-case-id <case-id>
```

It runs all programmatic checks first, then runs each declared LLM case once for that one skill. For a
Harbor skill, model and judge configuration come from the versioned Harbor job/task. The command does
not promote a baseline.

Reports always use the canonical command name.

## Status and promotion

```text
<python> tools/skill-eval/skill_eval.py status --repo-root .
<python> tools/skill-eval/skill_eval.py accept-baseline --repo-root . --skill <name>
```

`status` is read-only. `accept-baseline` does not run tests; it can only accept a fresh, contract-valid passing full
attempt. Never edit or promote a baseline merely to make `check` pass.

## What to report

State what actually ran:

- command and exit code;
- selected case IDs and run count;
- pass, fail, or unknown outcomes;
- full suite not run, when applicable;
- baseline current/stale/candidate/untouched state;
- real host platform evidence and untested platforms.

Cross-platform support evidence is per host. Deterministic canonical-hashing
regression evidence does not replace fresh Windows, macOS, and Linux
command/exit/failure-path evidence.

# Repository Testing

## Default

The default command runs programmatic checks only:

```text
<python> skill-writing/scripts/validate_repository.py program-check --repo-root .
```

Omitting the command has the same effect. This command does not call an LLM. It checks repository structure,
each skill contract, eval schemas, current baselines, and `tests/**/test_*.py`.

A baseline whose hashes, cases, or assertions no longer match the repository is reported as `stale`.
A malformed baseline or one that violates the baseline contract still fails.

Report the command and exit code. A passing `program-check` run means only that these programmatic checks passed;
behavior was not run.

## Targeted behavior

Behavior is opt-in and case selection is explicit:

```text
<python> skill-writing/scripts/validate_repository.py llm-check \
  --repo-root . \
  --skill skill-writing \
  --allow-llm \
  --model <target-model> \
  --grader-model <grader-model> \
  --case-id <case-id>
```

For skill-writing, the default is one run of every selected case. Add more `--case-id` arguments to test a
known adjacent regression. Do not infer or auto-expand the case set from paths, keywords, Git history, or a
model-generated impact map.

Use `--runs 3` only for a directly relevant critical case. Critical cases are deliberately a small subset of
the suite. A normal case remains a one-run check during ordinary development.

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
<python> skill-writing/scripts/validate_repository.py llm-check \
  --repo-root . \
  --skill skill-writing \
  --allow-llm \
  --model <target-model> \
  --grader-model <grader-model> \
  --runs 3
```

No `--case-id` means the full suite. The explicit `--runs 3` is required because the default one-run mode
without a case selection is rejected. This keeps accidental full runs out of ordinary work while preserving
the existing accepted-baseline contract.

## Program checks followed by targeted LLM checks

Use the combined command only for an explicit affected/adjacent regression set for one skill:

```text
<python> skill-writing/scripts/validate_repository.py program-and-llm-check \
  --repo-root . \
  --skill <name> \
  --allow-llm \
  --model <target-model> \
  --grader-model <grader-model> \
  --schedule-seed <seed> \
  --affected-case-id <case-id>
```

It runs all programmatic checks first, then runs each declared LLM case once for that one skill. It keeps
the explicit case-set, independent model, and fixed-seed gates. It is not a full-suite run and does not
promote a baseline.

The legacy names `fast`, `behavior`, and `regression` remain aliases for `program-check`, `llm-check`, and
`program-and-llm-check`. Reports always use the new canonical command name.

## Status and promotion

```text
<python> skill-writing/scripts/validate_repository.py status --repo-root .
<python> skill-writing/scripts/validate_repository.py promote --repo-root . --skill <name>
```

`status` is read-only. `promote` does not run tests; it can only promote a fresh, contract-valid accepted full
attempt. Never edit or promote a baseline merely to make `program-check` pass.

## What to report

State what actually ran:

- command and exit code;
- selected case IDs and run count;
- pass, fail, or unknown outcomes;
- full suite not run, when applicable;
- baseline current/stale/candidate/untouched state;
- real host platform evidence and untested platforms.

Cross-platform support evidence is per host. Deterministic canonical-hashing regression evidence does not
replace fresh Windows, macOS, and Linux command/exit/failure-path evidence. The canonical contract lives in
`skill-writing/references/portability.md`.

# Repository Testing

## Default

The default command is the fast deterministic suite:

```text
<python> skill-writing/scripts/validate_repository.py fast --repo-root .
```

Omitting `fast` has the same effect. This command does not call an LLM. It checks repository structure,
each skill contract, eval schemas, current baselines, and `tests/**/test_*.py`.

Report the command and exit code. A passing `fast` run means only that these deterministic checks passed;
behavior was not run.

## Targeted behavior

Behavior is opt-in and case selection is explicit:

```text
<python> skill-writing/scripts/validate_repository.py behavior \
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

## Full behavior

Full behavior is intentionally not a daily default. Run it only for release, baseline acceptance, or an
explicit request:

```text
<python> skill-writing/scripts/validate_repository.py behavior \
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

## Status and promotion

```text
<python> skill-writing/scripts/validate_repository.py status --repo-root .
<python> skill-writing/scripts/validate_repository.py promote --repo-root . --skill <name>
```

`status` is read-only. `promote` does not run tests; it can only promote a fresh, contract-valid accepted full
attempt. Never edit or promote a baseline merely to make `fast` pass.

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

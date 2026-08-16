# Repository Evaluation Adapter

This repository uses the installable `evaluate-skills` package for evaluation.
The package owns reusable validation, Harbor execution, evidence, portability,
and baseline mechanics. This page records only this repository's layout and
commands.

Use Python 3.11 or newer with the dependencies in
`evaluate-skills/scripts/requirements.txt`.

## Repository layout

- Root directories containing `SKILL.md` are repository skills.
- `evals/<skill>/` owns repository-maintained cases, fixtures, Harbor tasks,
  accepted records, and ignored run artifacts for that target.
- A skill may instead own a portable `evals/smoke.yaml` in its package. Do not
  duplicate that case source under the repository `evals/` tree.
- `evaluate-skills/tests/` tests the evaluator implementation. Repository
  target-specific tests remain under `tests/`.

The evaluator's canonical contracts are
[`evaluation-contract.md`](../evaluate-skills/references/evaluation-contract.md),
[`portability.md`](../evaluate-skills/references/portability.md), and
[`baselines.md`](../evaluate-skills/references/baselines.md).

## Deterministic repository check

```text
<python> evaluate-skills/scripts/evaluate.py check --repo-root .
```

This command does not call a model. It checks repository structure, skill and
suite schemas, Harbor task contracts, current baseline records, and repository
unit tests. Report the command and exit code. A pass proves only those
deterministic checks; behavior remains `not_run`.

## Explicit behavior run

```text
<python> evaluate-skills/scripts/evaluate.py run \
  --repo-root . \
  --skill <name> \
  --allow-llm \
  --case-id <case-id>
```

Use additional `--case-id` arguments only for an explicitly selected adjacent
scope. Use `--full` instead of case IDs only for release or baseline work. The
caller must authorize the disclosed cases, backend, models, run count,
credentials, and material cost before the run.

`check-and-run` is the repository convenience adapter for a deterministic check
followed by an explicit affected and adjacent case set. It does not infer cases
or promote a baseline.

## Status and baseline promotion

```text
<python> evaluate-skills/scripts/evaluate.py status --repo-root .
<python> evaluate-skills/scripts/evaluate.py accept-baseline \
  --repo-root . \
  --skill <name>
```

`status` is read-only. `accept-baseline` runs no tests and requires separate
authorization; it can only promote a fresh, contract-valid full attempt.

Report selected cases, run count, pass/fail/unknown/not_run outcomes, target and
suite hashes, models, platform, artifact locations, baseline state, and any
untested platforms.

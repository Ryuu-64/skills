# Evaluation Contract

Use this contract to choose cases, evidence, and the strongest supported
conclusion for one target skill.

## Inputs

- `target`: exact directory containing `SKILL.md`;
- `suite`: optional explicit case definition or native Harbor dataset;
- `comparison`: optional no-skill or previous-skill baseline;
- `policy`: optional caller-owned structural policy;
- `artifacts`: output directory outside the target;
- `backend`: deterministic checks or an explicitly authorized Agent backend.

The target may be in a repository, an installed skill directory, or an ordinary
standalone folder. Repository and Git metadata are optional context, not
preconditions.

## CLI modes

Structure-only validation accepts any skill directory and writes nothing:

```text
<python> scripts/evaluate.py validate --skill-path <skill> [--suite <cases.yaml>]
```

Portable behavior execution requires a target, an explicit Harbor suite, and
an artifact directory outside the target:

```text
<python> scripts/evaluate.py run \
  --skill-path <skill> \
  --suite-path <suite> \
  --artifact-dir <output> \
  --allow-llm \
  --case-id <case-id>
```

`check`, `status`, `check-and-run`, and `accept-baseline` are repository-shaped
workspace adapters retained for suites that use `evals/<skill>/`. They are not
preconditions for evaluating a standalone target. `run` materializes that
shape under the artifact directory when a portable target is supplied.

## Claims and cases

Select the smallest case set that can disprove the requested claims:

- routing: should-use and should-not-use requests;
- behavior: observable change after the skill is available;
- boundary: work the skill must leave to another owner;
- pressure: a demonstrated high-consequence shortcut or conflicting demand.

Prefer two representative positive requests, two adjacent negative requests,
one core behavior request, and one boundary request. Add cases only for a
distinct material claim or known failure.

## Evidence

Use deterministic evidence for files, schemas, snapshots, and explicit runtime
records. Use trajectory evidence for skill reads and tool use. Use workspace
evidence for mutations and preservation. Use a calibrated model or human grader
only for meaning that structured evidence cannot decide.

Missing required evidence produces `unknown`; a case that was not selected or
executed produces `not_run`. A process exit code or valid frontmatter alone is
not behavioral evidence.

## Result boundary

Bind results to the target and suite snapshots, backend, model, platform, case
selection, run count, and artifact locations. State exactly what ran. Do not
turn a targeted result into a full-suite conclusion or a passing structure
check into a validated behavior claim.

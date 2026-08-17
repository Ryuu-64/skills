# Testing

This repository separates the portable `evaluate-skills` package from
repository-owned evaluation datasets.

## Portable evaluator

The installable Skill lives under `evaluate-skills/`. Its implementation tests
are run with:

```text
<python> -m pytest -q evaluate-skills/tests
```

Validate any Agent Skill without requiring this repository:

```text
<python> evaluate-skills/scripts/evaluate.py validate \
  --skill-path <path-to-skill>
```

The behavior command reads the target's `evals/evals.json` by default. Without
`--allow-agent-calls` it emits a read-only execution plan. With authorization it
materializes a temporary Harbor dataset outside the target and runs paired
with-skill and without/previous-skill jobs.

The canonical portable contracts are documented in
[`evaluation-contract.md`](../evaluate-skills/references/evaluation-contract.md),
[`harbor.md`](../evaluate-skills/references/harbor.md), and
[`portability.md`](../evaluate-skills/references/portability.md).

## Repository-owned suites

Specialized Harbor datasets, adapters, fixtures, and historical evidence under
`evals/` belong to this repository. They may use shared helpers under
`evals/_shared/harbor/`, but those helpers are not part of the installable
evaluator's public contract.

Repository-specific validation and release gates belong in repository CI, not
inside `evaluate-skills`.

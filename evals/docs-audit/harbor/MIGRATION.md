# docs-audit Harbor migration

`evals/docs-audit/cases.yaml` remains the single maintained case source. The
adapter expands its 20 cases into ignored runtime tasks under
`evals/docs-audit/artifacts/generated-tasks/`.

The old runner's 46 deterministic assertions and document fixture builders
remain repository-owned in `docs_audit_harbor_adapter.contract`. Harbor now owns
trial isolation, Codex execution, trajectory collection, retries, and reward
aggregation. The adapter records each initial fixture manifest so the preserved
read-only checks compare Harbor's collected final workspace with the exact
initial files.

`validate_generated_tasks.py` is the migration gate. It checks deterministic
generation, exact case/prompt/activation/assertion mapping, fixture identity,
TOML parsing, and complete deterministic-grader coverage. Runtime validation is
deferred until all suites have migrated, as required by the repository migration
Goal.

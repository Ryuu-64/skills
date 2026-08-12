# Durable docs writing Harbor migration

The adapter preserves all 25 case IDs, prompts, fixtures, activation
expectations, critical flags, and 61 assertion statements. Generated tasks are
ignored runtime artifacts; `cases.yaml`, the adapter, and its fixture builder
remain the maintained sources.

## Effective grader mapping

The legacy case file labels 29 assertions `deterministic`, 18 `model`, and 14
`human`. The legacy runner did not dispatch on those labels: all 61 assertions
were passed to its programmatic `grade_assertion` function, and both model and
calibration call counts were always zero. Harbor therefore records every
effective assertion as `deterministic` and retains the original stale labels in
`legacy_grader_metadata` for auditability. This preserves executed behavior.

Several open-language assertions still use keyword-based programmatic checks.
That verifier quality problem is deferred until after migration; changing them
to calibrated model or human graders here would change what the suite measures.

The empty legacy `grader-calibration.yaml` is removed because no model grader
was executed or calibrated. Runtime validation remains deferred under the
repository migration policy.

The legacy runner copied `llm-wiki` from a user installation when the repository
did not contain that skill. Generated Harbor tasks instead use the fixed
repository-owned llm-wiki routing fixture already maintained by the research
suite. The affected assertion only checks that durable-docs-writing remains
inactive; it does not exercise llm-wiki's implementation workflow.

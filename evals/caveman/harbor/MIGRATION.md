# Caveman Harbor Migration

The eleven Harbor tasks preserve the legacy case IDs, prompts, critical flags,
activation expectations, and twenty assertion IDs. Each assertion is evaluated
by the same keyword, regular-expression, length, or routing rule previously
implemented by `evals/caveman/runner.py`.

The legacy `cases.yaml` labeled sixteen behavior assertions as `model`, but the
runner never invoked a model grader. It passed every assertion directly to its
deterministic `grade_assertion` function, and the historical evidence records
the resulting deterministic rule descriptions. The Harbor manifests therefore
label those assertions `deterministic`. This corrects the stale grader metadata
without changing the executed behavior.

Each task runs once with zero retries. Harbor owns trial execution and artifact
collection; the task verifier owns the preserved Caveman-specific rules.

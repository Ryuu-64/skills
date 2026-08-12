# Research Harbor migration

`evals/research/cases.yaml` remains the only maintained case source. The adapter
expands it into ignored, independent Harbor tasks under
`evals/research/artifacts/generated-tasks/`.

Deterministic assertions remain trajectory checks. Model assertions use the
shared three-state RewardKit judge. Human assertions are written to a separate
manual-review manifest and remain `pending` / `unknown`; they are never sent to
the model. A pending critical manual review keeps the overall numeric reward at
zero while preserving the automated result separately.

The later repository acceptance step still needs a reviewed way to ingest a
human decision and combine it with the unmodified Harbor result. This migration
does not invent that decision or collapse `unknown` into `fail`.

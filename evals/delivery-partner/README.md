# Delivery Partner evals

`cases.yaml` is the compact behavior and pressure suite for the minimal
Delivery Partner protocol. It intentionally does not preserve the previous
workflow-engine matrix.

This is a repository-owned legacy Harbor suite, not the portable
`evaluate-skills` input format. Its adapter materializes `cases.yaml` into
Harbor tasks using the repository helper under `evals/_shared/harbor/`.
Positive orchestration cases evaluate the bounded response-only decision and
required records, not a claim that delivery actions ran.

The current candidate has not been run through this LLM behavior runner.
`baselines/current.yaml` therefore remains `acceptance: none`. Static contract
tests and validation cannot change that behavior status.

Required evidence for a future behavior run:

- isolated sanitized skill snapshot and hash;
- activation and tool trace;
- final output;
- per-run, per-assertion `pass | fail | unknown`;
- workspace snapshot before and after;
- platform, runtime, model, and runner identity.

Pass both `--model` (target) and `--grader-model` explicitly.
Before any target case runs, the grader must pass a semantic positive and
negative calibration control. Calibration receipts, target/grader identities,
tool traces, and workspace hashes are bound to every run; a calibration
failure or `unknown` blocks the gate.

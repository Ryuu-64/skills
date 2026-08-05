# Delivery Partner evals

`cases.yaml` is the compact behavior and pressure suite for the minimal
Delivery Partner protocol. It intentionally does not preserve the previous
workflow-engine matrix.

The suite uses the repository's shared isolated runner declared in
`cases.yaml`. Run it only through
`skill-writing/scripts/validate_repository.py llm-check`; Delivery Partner does
not maintain a separate Python runner or fake host tools. Positive
orchestration cases evaluate the bounded response-only decision and required
records, not a claim that delivery actions ran.

The exact 2.0 candidate has not been run through this LLM behavior runner.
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

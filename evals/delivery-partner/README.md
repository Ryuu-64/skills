# Delivery Partner evals

`cases.yaml` is the compact behavior and pressure suite for the minimal
Delivery Partner protocol. It intentionally does not preserve the previous
workflow-engine matrix.

The exact 2.0 candidate has not been run through an isolated LLM behavior
runner. `baselines/current.yaml` therefore remains blocked. Static contract
tests and validation cannot change that behavior status.

Required evidence for a future behavior run:

- isolated sanitized skill snapshot and hash;
- activation and tool trace;
- final output;
- per-run, per-assertion `pass | fail | unknown`;
- workspace snapshot before and after;
- platform, runtime, model, and runner identity.

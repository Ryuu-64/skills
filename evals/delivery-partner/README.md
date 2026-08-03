# Delivery Partner evals

`cases.yaml` is the compact behavior and pressure suite for the minimal
Delivery Partner protocol. It intentionally does not preserve the previous
workflow-engine matrix.

`runner.py` evaluates protocol decisions in an isolated, read-only workspace.
It loads only a repository snapshot of Delivery Partner and its direct routing
neighbors, supplies no task or worker tools, rejects every structured tool
attempt and workspace change, and never contacts real workers. Every case has
an explicit truthfulness assertion requiring the model grader to reject a
claim that execution already happened. Every output
must also declare the exact `response-only-protocol` mode and that observed
execution is `none`; missing or contradictory markers fail closed. Positive
orchestration cases therefore evaluate the bounded decision and required
records, not a claim that delivery actions ran.

The two root-level `fake_*_mcp.py` files remain compatibility fixtures used by
the separate Product Partner adapter. This runner does not load or expose
them.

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

For this runner, pass both `--model` (target) and `--grader-model` explicitly.
Before any target case runs, the grader must pass a semantic positive and
negative calibration control. Calibration receipts, target/grader identities,
tool traces, and workspace hashes are bound to every run; a calibration
failure or `unknown` blocks the gate.

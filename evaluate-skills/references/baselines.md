# Baselines

Load this reference only when the user asks to compare behavior with a recorded
result or explicitly accept a new baseline. A baseline is a reviewable summary
for one exact target, suite, runner, model, and artifact snapshot. It is not the
case definition or raw trace.

## Ownership

- The target or external evaluation package owns cases and rubrics.
- `evaluate-skills` owns the reusable schema, validation, evidence conversion,
  and promotion gate.
- Harbor owns trials, trajectories, verifier outputs, and reward artifacts.
- The caller owns the artifact and baseline destination outside the target.

Keep one editable current record. `latest-attempt.yaml` is generated evidence;
`current.yaml` is the accepted comparison record; retained historical formats
belong under a read-only `legacy/` directory. Do not keep two editable current
records or edit hashes by hand.

## Required binding

A baseline records:

- target name, version, package hash, and case-set hash;
- exact case and assertion IDs;
- runner, runtime, host platform, target model, grader model, and run count;
- stable artifact run ID and relative or caller-owned artifact location;
- per-case `pass`, `fail`, `unknown`, or `not_run` results;
- gate status, blockers, limitations, and acceptance state.

`accepted` requires a full run, a passing gate, no blockers, matching target and
suite hashes, every expected case and assertion, one independent run per case,
no critical failure or unknown, and retained artifacts. A targeted run remains
a candidate and cannot be combined with older evidence to manufacture a full
pass. Missing evidence blocks acceptance.

## Safe lifecycle

1. Run the explicitly authorized full suite against a frozen workspace.
2. Write the generated result to `latest-attempt.yaml` outside the target.
3. Validate the schema, target/suite hashes, case set, runner identity, and
   artifact location.
4. Review the evidence and limitations.
5. Only after separate authorization, promote the qualified attempt to
   `current.yaml` with `promote_baseline.py`.

Promotion never runs tests and never repairs a stale record. Historical-format
conversion is a project migration, not a permanent evaluator capability; keep
such one-off migration code with the project that owns the legacy format.

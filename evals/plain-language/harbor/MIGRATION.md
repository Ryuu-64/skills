# Plain Language Harbor Migration

## Status

The legacy `plain-language` evaluation suite is statically migrated to Harbor.
It contains 25 independent Harbor tasks and preserves all 35 legacy assertions.
The suite has not been executed during the migration phase.

## Formal trials

[`job.yaml`](job.yaml) runs one isolated Harbor trial per legacy case with:

- Codex `0.147.0`;
- `deepseek/deepseek-v4-flash`;
- `reasoning_effort: high`;
- one attempt and zero retries;
- the target skill and the five adjacent skills exposed by the legacy runner.

Each task preserves the legacy user prompt, activation expectation, assertion
statement, grader, and `critical` flag in its `case.yaml`. The instruction also
preserves the response-only protocol, including the exact two-line response
marker and the standalone complete `SKILL.md` read requirement.

The task-local deterministic criterion checks the final workspace, protocol
markers, tool use, complete skill read, and expected route. Semantic assertions
remain RewardKit Agent-as-a-Judge criteria evaluated by Codex with DeepSeek.

## Calibration gate

Formal trials must be started through
[`run_calibrated_harbor.py`](run_calibrated_harbor.py). The entry point:

1. runs the repository-owned RewardKit calibration in the pinned
   `local/skills-harbor-rewardkit:0.1.7` image;
2. stops if any labeled calibration or generated rubric-preflight control does
   not match;
3. starts the Harbor job only after that gate succeeds.

RewardKit TOML supports only binary, Likert, and numeric judge output.
RewardKit 0.1.7 also exports the public `OutputFormat` protocol and retains the
raw judge answer. The calibration gate and formal semantic verifier use that
API to require exactly `pass`, `fail`, or `unknown`. Only `pass` satisfies the
numeric gate; `unknown` remains visible as a distinct semantic result.

Judge timeouts, process failures, parse failures, and other execution errors
are not semantic `unknown` results. They prevent a normal reward from being
written, so Harbor treats the verifier run as invalid rather than as evidence
that the skill failed an assertion.

The retained [`grader-calibration.yaml`](../grader-calibration.yaml) remains the
human-owned calibration source. Formal task `case.yaml` files are the source
for generated rubric-preflight controls, so the gate does not maintain a
second formal case list.

## Removed legacy execution

Harbor and RewardKit replace the old runner's Agent execution, concurrency,
retry ownership, trajectory capture, result aggregation, and formal semantic
grading. The old `cases.yaml`, `runner.py`, and runner-only unit test were
removed after the static mapping passed.

The shared legacy grading support remains because pending legacy suites still
call it.

## Deferred validation

The migration phase did not run Harbor, RewardKit, Codex, or repository tests.
Deferred validation must first exercise the three-state calibration controls,
then run all 25 formal trials through the calibrated entry point. The blocked
historical baseline cannot establish current Harbor behavior.

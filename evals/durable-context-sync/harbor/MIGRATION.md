# Durable context sync Harbor migration

The adapter preserves all 24 case IDs, prompts, fixtures, activation
expectations, critical flags, and 57 assertion statements. `cases.yaml` remains
the single case-data source; generated Harbor tasks are ignored runtime
artifacts.

## Grader mapping

The old runner actually sent all 39 `model` assertions to its model grader and
evaluated all 18 `deterministic` assertions programmatically. Harbor preserves
that split: model assertions use the repository's three-state RewardKit judge,
while deterministic assertions use the task-local trajectory and workspace
contract.

The old report incorrectly recorded zero model and calibration calls even
though model grading ran for every case that had model assertions. Those audit
counts are not behavior and are not carried forward. The empty
`grader-calibration.yaml` did not calibrate anything, so it is removed. Real
judge calibration and runtime parity remain deferred until the repository-wide
validation phase.

The old runner's fail-closed execution, trace, context-access, activation, and
workspace checks remain explicit RewardKit criteria. Common and case-specific
fixture trees are merged byte-for-byte into each generated task.

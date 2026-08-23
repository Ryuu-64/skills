# Plain-language Harbor migration

## Maintained sources

`evals/plain-language/cases.yaml` is the only maintained case data source for
the hidden Harbor suite. The separate public smoke suite is maintained in
`plain-language/evals/smoke.yaml`. Public and hidden cases may test the same
responsibility with different prompts, but neither suite is generated from the
other.

The adapter under `harbor/adapter/` combines the hidden cases with two template
overlays:

- `routing` supplies the response-only routing verifier;
- `semantic` adds the three-state model judge.

Common instruction, task, environment, RewardKit, and test files are maintained
once under `task-template/common/`. Generated tasks are written to the ignored
`evals/plain-language/artifacts/generated-tasks/` directory. Harbor still sees
one complete, independent task per hidden case at runtime; the repository no
longer stores hand-expanded copies.

## Execution

The `evaluate-skills` behavior command is the supported entry point.
It performs these steps in order:

1. calibrates the DeepSeek RewardKit judge against human labels and generated
   rubric controls;
2. removes the previous generated task directory;
3. generates all tasks from `cases.yaml`;
4. validates unique IDs, deterministic output, task count, Harbor loading, and
   semantic criterion counts;
5. runs Harbor against the generated task directory.

The shared adapter runner owns task generation and static validation before it
delegates execution to Harbor. The repository evidence adapter then checks the
new Harbor `result.json`; a zero Harbor CLI exit code is not accepted when a
trial errored, was cancelled, or did not complete. A normal trial with reward
zero remains a valid behavior result.

Each trial uses Codex `0.147.0`, `deepseek/deepseek-v4-flash`, one attempt, zero
retries, and the target skill plus five adjacent skills. Semantic assertions
preserve `pass`, `fail`, and `unknown`; only `pass` satisfies the reward gate.
Verifier execution errors do not become semantic `unknown` results.

## Validation evidence

The migration was validated on 2026-08-12 with Harbor 0.20.0:

- two representative cases, one routing and one semantic: 2 completed trials,
  0 exceptions, one attempt per case;
- the full suite: 25 completed trials, 0 exceptions, 0 retries, one attempt per
  case;
- before deleting the old runner, the migration-only equivalence gate compared
  old and new routing outcomes over normalized route and integrity samples;
- the full run produced activation reward zero for every case because the
  tested Agent selected skills outside the isolated registry. This is recorded
  as a behavior failure, not a migration or fixture failure.

The ignored Harbor artifacts retain the detailed trajectories and verifier
results locally. The old plain-language runner, its runner-only tests, and the
hand-expanded task tree were deleted only after the checks and full Harbor run
completed without infrastructure exceptions.

The Harbor 0.21.0 validation run on 2026-08-13 matched all four reviewed
calibration labels and 92 generated rubric controls, then completed all 25
trials with no errors or retries. The repository evidence adapter recorded all
35 preserved assertions from the nested three-state details. All 25 cases
remained behavior failures because the response-only route/protocol activation
gate failed; the semantic assertions were not misclassified as missing
evidence. A deterministic failure probe also confirms that calibration failure
stops before task generation or Harbor startup.

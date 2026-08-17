# Skill-writing Harbor migration

This is a generated-dataset suite. `evals/skill-writing/cases.yaml` and its
grader calibration are the editable behavior source. The adapter converts that
source into ignored Harbor tasks and must not introduce independent prompts,
assertions, or expected outcomes.

Reusable runner, evidence, baseline, and RewardKit contracts are owned by the
`evaluate-skills` package. Repository-specific adapter commands remain with
their suites under `evals/`; none of these mechanics are skill-writing behavior.

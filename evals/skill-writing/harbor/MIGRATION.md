# Skill writing Harbor migration

The adapter preserves all 29 cases, 83 assertions, prompts, activation
expectations, critical flags, generated workspace fixtures, and the legacy
read-only target-workspace boundary. The canonical case and calibration YAML
files remain the only maintained data sources; generated tasks are ignored.

Seventeen deterministic assertions remain trajectory/workspace checks. Sixty-six
model assertions remain pass/fail/unknown RewardKit criteria. Non-critical model
criteria are marked optional and semantic aggregation uses `required_pass`,
preserving the old rule that only critical assertion failures block a case.

Before formal Harbor trials, the entry point runs the four reviewed calibration
fixtures and 264 generated rubric controls. Calibration or preflight failure
blocks all target trials. Runtime execution is deferred under the repository
migration policy.

The Codex agent image supplies the built-in `skill-creator` system skill. The
adapter therefore snapshots only the repository-owned `skill-writing` skill,
matching Harbor's normal installed-skill environment without copying a
machine-specific Codex installation into the repository.

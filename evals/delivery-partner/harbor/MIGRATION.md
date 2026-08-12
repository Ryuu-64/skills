# Delivery Partner Harbor migration

The current canonical response-only suite contains 52 cases and 118 assertions.
The adapter preserves every prompt, activation expectation, required reference
read, assertion statement, grader, critical flag, adjacent skill, and the
read-only workspace boundary. The canonical case and calibration YAML files
remain the maintained data sources; generated tasks are ignored.

Six deterministic assertions retain first-skill routing, workspace, and exact
Codex task-link checks. The 112 model assertions remain pass/fail/unknown
RewardKit criteria. Non-critical criteria are optional, while activation,
required reads, trajectory integrity, workspace immutability, and all critical
assertions gate each case.

The target Agent uses `deepseek-v4-flash`; the distinct semantic judge uses
`deepseek-v4-pro`. Before target trials, five reviewed calibration fixtures and
448 generated rubric controls must pass. Runtime execution is deferred under
the repository migration policy.

This migration covers the existing response-only suite. The separately
approved GitHub/GitLab sidecar and real-Git scenarios remain follow-up fixture
work; they are not silently substituted for these cases.

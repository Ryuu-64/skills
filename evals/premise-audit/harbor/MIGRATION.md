# Premise Audit Harbor migration

The current canonical suite contains eleven cases and seventeen critical
assertions. The adapter preserves all prompts, activation expectations,
statements, grader metadata, critical flags, adjacent skills, and the read-only
workspace fixture.

The tested Codex Agent uses `deepseek-v4-flash`; calibration and semantic
grading use `deepseek-v4-pro`. Both IDs are currently available from the
official DeepSeek API and remain distinct as required by the source suite.
The available model IDs were verified against the official
[`GET /models`](https://api-docs.deepseek.com/api/list-models) contract.

Before formal trials, three reviewed calibration fixtures and forty-four
generated rubric controls must pass. Every assertion remains blocking, together
with activation, trajectory integrity, and the read-only workspace. Runtime
validation is deferred under the repository migration policy.

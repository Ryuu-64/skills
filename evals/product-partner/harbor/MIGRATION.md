# Product Partner Harbor migration

The current canonical suite contains four cases and eight non-critical
assertions. The adapter preserves all prompts, activation expectations,
statements, grader metadata, critical flags, adjacent skills, and the read-only
workspace fixture.

The tested Codex Agent uses `deepseek-v4-flash`; calibration and semantic
grading use `deepseek-v4-pro`. Both IDs are currently available from the
official DeepSeek API and remain distinct as required by the source suite.
The available model IDs were verified against the official
[`GET /models`](https://api-docs.deepseek.com/api/list-models) contract.

Before formal trials, eight reviewed calibration fixtures and twenty generated
rubric controls must pass. All assertions remain recorded but non-blocking;
activation, trajectory integrity, and the read-only workspace still gate each
case. Runtime validation is deferred under the repository migration policy.

# Premise Audit Harbor migration

The canonical suite consists of eleven static Harbor tasks and seventeen
critical assertions. Each task owns its prompt, activation expectation,
statements, grader metadata, critical flags, adjacent skills, read-only
workspace fixture, and verifier code.

The tested Codex Agent uses `deepseek-v4-flash`; calibration and semantic
grading use `deepseek-v4-pro`. Both IDs are currently available from the
official DeepSeek API and remain distinct as required by the source suite.
The available model IDs were verified against the official
[`GET /models`](https://api-docs.deepseek.com/api/list-models) contract.

The shared `skill_eval.py run` entry point requires three reviewed calibration
fixtures and forty-four rubric controls to pass before formal trials start.
Every assertion remains blocking, together with activation, trajectory
integrity, and the read-only workspace.

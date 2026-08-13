# Product Partner Harbor migration

The canonical suite consists of four static Harbor tasks and eight non-critical
assertions. Each task owns its prompt, activation expectation, statements,
grader metadata, critical flags, adjacent skills, read-only workspace fixture,
and verifier code.

The tested Codex Agent uses `deepseek-v4-flash`; calibration and semantic
grading use `deepseek-v4-pro`. Both IDs are currently available from the
official DeepSeek API and remain distinct as required by the source suite.
The available model IDs were verified against the official
[`GET /models`](https://api-docs.deepseek.com/api/list-models) contract.

The shared `skill_eval.py run` entry point runs eight reviewed calibration
fixtures and twenty rubric controls before it starts Harbor. A failed or
unavailable calibration prevents the formal trials from starting. All
assertions remain recorded but non-blocking; activation, trajectory integrity,
and the read-only workspace still gate each case.

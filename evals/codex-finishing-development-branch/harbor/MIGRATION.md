# Harbor migration

This suite preserves all 7 legacy cases and all 13 assertions. The generated
read-only `AGENTS.md` workspace fixture is now part of every Harbor task. The
`using-git-worktrees` routing fixture is retained under `harbor/fixtures` and
installed beside the same adjacent skills used by the legacy runner.

Routing remains trajectory-based. The four reclamation cases require the target
skill to be read first and `references/reclamation.md` to be read afterward;
that legacy integrity gate is preserved by a task-local deterministic activation
criterion. The nine model-graded assertions are RewardKit semantic criteria.

Every task declares `/app` as a Harbor artifact. This lets the separate
verifier inspect the Agent's collected workspace rather than the verifier
container's fresh `/app` directory.

The full migration run on 2026-08-11 completed all 7 trials with zero errors
and zero retries. All 13 preserved assertions passed with explicit outcomes;
the four reclamation cases also passed the complete reference-read integrity
gate. The Harbor evidence gate passed, so the duplicated legacy cases, runner,
fixture copy, and runner-only tests were removed. The retained Harbor fixture
test verifies the task workspaces, reference copies, routing fixture, and
artifact transport declarations.

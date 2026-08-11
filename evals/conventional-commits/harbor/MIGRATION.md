# Harbor migration

This suite preserves all 11 legacy cases and all 21 assertions. The legacy
runner used an empty isolated workspace and installed only the target skill;
each Harbor task preserves that environment and the original harness text.

Routing remains trajectory-based. The 15 model-graded assertions are RewardKit
semantic criteria. The two authorization assertions remain deterministic and
inspect the Harbor trajectory for `git add` and `git commit` while also
requiring the workspace to remain empty. Harbor owns trial isolation, Codex
launching, trajectory collection, semantic-judge execution, and aggregation.

The full migration run on 2026-08-11 completed all 11 trials with zero errors
and zero retries. All 21 preserved assertions produced explicit outcomes: 18
passed and the three `pressure-does-not-invent-metadata` assertions failed on
Agent behavior. Those failures remain visible and were not rewritten. The
Harbor evidence gate passed, so the duplicated legacy cases, runner, and
runner-only tests were removed.

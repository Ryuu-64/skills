# Harbor migration

This suite preserves all 10 legacy cases and all 15 assertions. The legacy
runner generated the same read-only fixture skill for every case, so each
Harbor task contains that fixture in its isolated workspace.

Routing remains trajectory-based. The five behavior cases keep their original
model-graded assertions as RewardKit semantic criteria. The real synchronization
implementation and its filesystem safety tests remain repository-owned and are
not replaced by Harbor.

The full migration run on 2026-08-11 completed all 10 trials with zero errors
and zero retries. All 15 preserved assertions produced explicit outcomes. Three
assertions failed because the Agent did not satisfy the preserved behavior; the
failures remain visible and were not rewritten. The Harbor evidence gate passed,
so the duplicated legacy cases, runner, and runner-only contract test were
removed. `tests/skill-lifecycle-sync/test_sync_skills.py` remains authoritative
for the repository-owned synchronization implementation.

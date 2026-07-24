# Codex Task Create Baselines

No behavior baseline is currently accepted for `codex-task-create` version
`1.1.0`.

The previous 2026-07-23 baseline covered the old mandatory-handoff protocol,
used user-visible Codex tasks as its runner, and referenced an older skill
snapshot. It was removed after task bootstrapping was separated from session
continuation handoff.

A replacement baseline must use an isolated runner or adapter with a fake
task-creation tool, preserve trace evidence for every assertion, and satisfy
the current `skill-writing` Validation gate without creating user-visible
validation tasks.

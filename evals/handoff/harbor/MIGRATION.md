# Handoff Harbor Migration

The nine Harbor tasks preserve every legacy case ID, prompt, kind, critical flag,
activation expectation, and assertion. Harbor owns isolated trial execution,
concurrency, trajectory capture, and artifact collection. RewardKit evaluates
the existing model criteria and the repository-owned trajectory rules.

The deterministic checks preserve the legacy meanings: the first recognized
skill read determines activation, the parallel-splitting reference must be read
after Handoff activation where required, task or thread creation calls remain
forbidden in the applicable case, and the intentionally empty workspace must
remain unchanged.

Each task runs once with zero retries. The legacy runner and runner-only tests
are removed only after task discovery, prompt mapping, verifier discovery, and
one Harbor run confirm the native replacement.

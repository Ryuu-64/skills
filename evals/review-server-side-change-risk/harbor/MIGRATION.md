# Server-Side Change Risk Review Harbor Migration

The eight Harbor tasks preserve every legacy case ID, prompt, kind, critical
flag, activation expectation, repository fixture, and assertion. Harbor owns
trial isolation, concurrency, trajectory capture, and artifact collection.
RewardKit retains the repository-owned routing and keyword checks.

The four assertions in `behavior-covers-secondary-server-risks` were labeled
`model` in the legacy YAML, but the legacy runner never invoked a model grader.
It always applied its deterministic keyword rules. With the user's confirmation,
the Harbor manifests label these assertions `deterministic` and preserve those
rules unchanged.

The legacy runner recorded workspace hashes but did not use file changes to
grade any case. Every migrated case therefore declares
`workspace_policy: unconstrained`: Harbor still records the trajectory and
evaluates routing and behavior, while workspace mutations do not change the
case result. Harbor cases that omit this field retain the repository default
of requiring an empty or unchanged workspace.

Each task runs once with zero retries. The legacy runner and runner-only tests
are removed only after exact mapping, verifier discovery, and a Harbor run.

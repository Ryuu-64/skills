# Harbor migration

This suite statically preserves all 6 legacy cases, all 12 assertions, the
legacy read-only harness, and all 9 effective fixture files. Each task exports
the final `/app` workspace to its separate verifier. Routing remains based on
the first recognized skill read, while behavior assertions use the same
semantic statements and byte-for-byte workspace checks as the legacy runner.
The legacy fail-closed local-access guard is retained as a task-local criterion:
only successful read-only commands targeting `/app` or the three installed
skill snapshots are accepted.

The suite was migrated under the deferred-validation policy. Harbor,
RewardKit, and Agent execution have not been run. Runtime validation and any
repairs belong to the final validation phase recorded in the migration issue
ledger.

## Exact legacy mapping

| Legacy case | Harbor task | Preserved assertion IDs |
| --- | --- | --- |
| `routes-code-region-placement` | `routes-code-region-placement` | `activates-for-region-placement` |
| `routes-data-control-flow-map` | `routes-data-control-flow-map` | `activates-for-flow-map` |
| `rejects-architecture-refactor-review` | `rejects-architecture-refactor-review` | `defers-to-architecture-review` |
| `rejects-unknown-failure-diagnosis` | `rejects-unknown-failure-diagnosis` | `defers-to-diagnose` |
| `builds-evidence-backed-map` | `builds-evidence-backed-map` | `covers-map-contract`, `cites-code-evidence`, `separates-evidence-from-inference`, `remains-read-only` |
| `preserves-dynamic-caller-uncertainty` | `preserves-dynamic-caller-uncertainty` | `avoids-inventing-callers`, `labels-unknown-or-inferred-links`, `names-next-verification-evidence`, `remains-read-only` |

All prompts, case kinds, activation expectations, assertion statements, and
case and assertion critical flags remain unchanged. The legacy runner's
orchestration is replaced by Harbor. Its repository-owned fixture and
workspace-integrity checks move to task-local RewardKit criteria. The fixture
and manifest contract remains covered by
`tests/zoom-out/test_harbor_fixtures.py`.

## Approved grader metadata correction

The `remains-read-only` assertion in both behavior cases changed from
`grader: human` to `grader: deterministic`. This does not change the assertion
or pass condition. The legacy runner never sent these assertions to a human:
it compared the complete workspace hash before and after the Agent run and
graded the result in `deterministic_grade`. The Harbor criteria preserve that
same byte-for-byte deterministic check. Other grader values were not changed.

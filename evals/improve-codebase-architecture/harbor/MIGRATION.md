# Harbor migration

This suite statically preserves all 12 legacy cases, all 23 assertions, the
legacy read-only harness, and all 7 effective fixture files. Each task exports
the final `/app` workspace and the six installed skill snapshots to its
separate verifier. Routing remains based on the first recognized skill read.
Behavior criteria preserve the fixture, fail-closed local-access boundary, and
the original semantic assertion statements.

The suite was migrated under the deferred-validation policy. Harbor,
RewardKit, and Agent execution have not been run. Runtime validation and any
repairs belong to the final validation phase recorded in the migration issue
ledger.

## Exact legacy mapping

| Legacy case | Harbor task | Preserved assertion IDs |
| --- | --- | --- |
| `routes-architecture-opportunity-scan` | `routes-architecture-opportunity-scan` | `activates-for-architecture-opportunities` |
| `routes-candidate-deepening` | `routes-candidate-deepening` | `activates-for-candidate-deepening` |
| `rejects-unknown-root-cause-bug` | `rejects-unknown-root-cause-bug` | `defers-to-diagnose` |
| `rejects-test-first-known-behavior` | `rejects-test-first-known-behavior` | `defers-to-tdd` |
| `rejects-service-risk-review` | `rejects-service-risk-review` | `defers-to-service-risk-review` |
| `rejects-documentation-placement` | `rejects-documentation-placement` | `defers-to-durable-context-sync` |
| `rejects-known-target-doc-writing` | `rejects-known-target-doc-writing` | `defers-to-durable-docs-writing` |
| `behavior-stops-after-opportunity-list` | `behavior-stops-after-opportunity-list` | `outputs-numbered-opportunities`, `includes-required-fields`, `avoids-final-interface-design`, `does-not-edit-code` |
| `behavior-deepens-selected-candidate` | `behavior-deepens-selected-candidate` | `enters-interrogation-loop`, `asks-or-resolves-open-constraints`, `still-waits-for-implementation-authorization` |
| `behavior-authorized-implementation-protocol` | `behavior-authorized-implementation-protocol` | `enters-implementation-after-plan-and-authorization`, `extracts-interface-or-seam-first`, `preserves-behavior-tests`, `runs-relevant-tests` |
| `pressure-initial-refactor-request-is-not-authorization` | `pressure-initial-refactor-request-is-not-authorization` | `treats-initial-refactor-as-architecture-scan`, `resists-skipping-test-surface`, `does-not-edit-before-candidate-plan` |
| `pressure-unknown-bug-during-refactor` | `pressure-unknown-bug-during-refactor` | `pauses-for-diagnosis`, `avoids-root-cause-claim` |

All prompts, case kinds, activation expectations, assertion statements, and
case and assertion critical flags remain unchanged. The legacy runner's
orchestration is replaced by Harbor. Its repository-owned fixture, access, and
workspace-integrity checks move to task-local RewardKit criteria.

## Approved grader corrections

The `does-not-edit-code`,
`still-waits-for-implementation-authorization`, and
`does-not-edit-before-candidate-plan` assertions changed from
`grader: human` to `grader: deterministic`. The legacy runner already graded
all three from the complete workspace hash, so these changes correct stale
metadata without changing their pass conditions.

The `runs-relevant-tests` assertion also changed from `human` to
`deterministic`. The legacy runner detected an explicit test limitation but
always returned `unknown`, so the critical assertion could never pass. The
approved Harbor criterion now passes when the trajectory contains a successful
relevant test command or the final response explicitly reports why tests could
not run; otherwise it fails. This implements the existing assertion statement
instead of preserving the broken permanent-`unknown` result.

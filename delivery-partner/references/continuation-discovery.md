# Continuation Discovery

Use this protocol after goal initialization and after every material delivery
event: dispatch acknowledgement, worker handback, work acceptance, review or CI
result, integration result, or user decision.

## Loop

1. **Observe** the exact new event and its evidence.
2. **Compare** current evidence with the accepted goal contract, completion
   evidence, scope, non-goals, and accepted artifacts.
3. **Derive** every remaining completion gap that the evidence supports.
4. **Classify** each gap:
   - `executable`: enough input exists for bounded delivery work;
   - `scoutable`: a bounded read-only investigation can obtain missing facts;
   - `running`: an exact active work item already covers it;
   - `blocked`: a dependency, resource, review, environment, or budget blocks
     it;
   - `needs_user`: it requires new scope, product truth, authority, or an
     irreversible decision;
   - `out_of_scope`: it is not part of the accepted goal.
5. Run `continuation-scan` with the material event, input version, and exact
   structured gaps. Each gap carries:
   `gap_id`, `statement`, `evidence_refs`, `classification`,
   `covered_by_work_item`, `blocker`, and `recheck_trigger`.
6. Materialize every uncovered `executable` or `scoutable` gap as a bounded
   work item. Supply its exact gap ID, deliverables, verification, and claims
   to `dispatch-begin`. The state command changes that gap to `running` and
   binds it to the new work item.
7. Repeat after the next material event.

Every gap JSON object must contain all seven keys. Use JSON `null`, never an
omitted key or an empty string, for fields that do not apply:

| Classification | `covered_by_work_item` | `blocker` | `recheck_trigger` |
| --- | --- | --- | --- |
| `executable`, `scoutable`, `out_of_scope` | `null` | `null` | `null` |
| `running` | exact work-item ID | `null` | non-empty trigger |
| `blocked`, `needs_user` | `null` | non-empty blocker | non-empty trigger |

Construct the object from this table before invoking the state CLI. Do not use
failed `continuation-scan` calls, `--help`, or source-code searches as schema
discovery. A nonzero state command is a failed state gate: make no delegated
side effect and reconcile the input against this contract.

When one bounded native wait returns several handbacks from the same wave,
validate and persist each `handback-accept` and `work-accept`, then persist one
fresh continuation scan after the last accepted handback. A scan between those
already returned handbacks adds no safety: the next operation is another local
acceptance, not a dispatch, wait, or goal completion. The scan is mandatory
before refilling capacity, waiting again, or completing the goal.

Do not create work merely to fill capacity. An adjacent feature, new product
choice, or expanded acceptance condition remains `needs_user` or
`out_of_scope`; route product truth to `product-partner`.

## Wait Gate

Before a native wait:

1. The latest continuation scan must be fresh.
2. No `executable` or `scoutable` gap may remain uncovered.
3. Every `running` gap must name its exact work item and recheck trigger.
4. Every `blocked` or `needs_user` gap must name evidence, a blocker, and a
   recheck trigger.
5. Run `wait-ready` with the exact fresh `scan_id`.
6. Wait only for the exact durable session or ephemeral worker already named
   by the covering attempt.

Do not wait merely because one Writer or CI job is already running. Independent
ready work still needs coverage.

## Work and Goal Completion

`handback-accept` validates the returned identity and artifact. `work-accept`
then binds verification and the required qualitative review decision to that
candidate, accepts the work item, releases its claims, and makes the prior scan
stale.

After the last work acceptance, run a fresh `continuation-scan`. `goal-complete`
is available only when:

- all work items are accepted or superseded;
- all attempts are completed or superseded;
- all effects remain acknowledged and all claims are released;
- reconciliation is empty;
- the latest scan is fresh; and
- its completion gap list is empty.

Keep `out_of_scope` observations in the scan event history, product feedback,
or another appropriate evidence record. Remove them from the current gap set
only when the final comparison proves they are not accepted-goal completion
gaps; any non-empty current gap set blocks completion.

## Durable State

The semantic CLI owns these snapshot fields:

```text
completion_gaps[]
  gap_id
  statement
  evidence_refs
  classification
  covered_by_work_item
  blocker
  recheck_trigger

continuation_scan
  scan_id
  last_material_event
  input_version
  derived_work_items
  unresolved_count
  stale
```

Schema-version-one snapshots migrate by adding an empty gap list and a null
scan. Migration does not satisfy the wait or completion gate; a fresh scan is
still required.

# Task Contracts and State

Read this reference before dispatch, handback acceptance, recovery, or global
completion.

## Input Contract

Normalize these fields:

```text
goal_id
goal, scope_contract, non_goals
accepted_requirement_ref, baseline_ref
execution_lease
completion_evidence
mode: plan | execute
coordinator_writer_policy: forbidden | explicit-transfer-only | direct-eligible
allowed_surfaces
new_user_visible_task_creation_authorized: true | false
model_policy: inherit | user-pinned | adaptive
allowed_models, allowed_reasoning_efforts
model_fallback_authorized: true | false
max_total_workers, max_active_workers
time_token_or_cost_budget
retry_budget
review_policy: not-required | coordinator | independent | adaptive
allowed_review_surfaces
review_budget
human_only_decisions
tool_capability_evidence
work_items[]
```

The schema-version-1 labels `subagent`, `existing-task`,
`new-user-visible-task`, `task_handle`, and
`new_user_visible_task_creation_authorized` are retained for wire
compatibility. Interpret them as ephemeral child worker, existing durable
worker session, new durable worker session, host worker handle, and permission
to create a durable host session. Only a host adapter maps them to concrete
APIs.

For P0, `scope_contract`, `accepted_requirement_ref`, and `execution_lease`
follow
[Execution scope, leases, and decisions](execution-scope-leases-and-decisions.md).
They are required contract inputs for budgeted multi-cycle delivery, but the
current snapshot schema 2 CLI does not yet transactionally persist or enforce
their complete field set. Do not represent that limitation by dropping fields,
inventing defaults, or keeping authoritative counters in prose.

Each work item contains:

```text
work_item_id
role
goal, scope, non_goals
dependencies
input_version
surface: current | subagent | existing-task | new-user-visible-task
model_policy: inherit | user-pinned | adaptive
requested_model
requested_reasoning_effort
write_and_resource_claims
deliverable
verification
qualitative_review: not-required | coordinator | independent
required_review_independence: none | author-separated | fresh-context | distinct-task | named-owner
review_rationale
required_tool_capabilities
required_coordinator_inputs
stop_conditions
priority
```

Use an immutable commit SHA for code when available. For research, writing, or
analysis, use a stable artifact version, source snapshot date, digest, or
explicit input-set identifier.

## State Machine

Use these coordinator-owned work-item states:

```text
pending -> ready -> claimed -> running -> returned -> verifying -> accepted
   |         |         |         |          |            |
   +------ blocked -----+------ failed ------+------ superseded
```

- `pending`: dependencies are not satisfied.
- `ready`: all dispatch gates pass.
- `claimed`: one attempt owns the work item and its declared mutable scope.
- `running`: the exact worker/task handle is known and executing.
- `returned`: a handback exists but has not been accepted.
- `verifying`: deterministic and qualitative gates are in progress.
- `accepted`: evidence satisfies the work-item completion contract.
- `blocked`: progress requires missing authority, dependency, evidence, or user
  judgment.
- `failed`: the attempt ended without a valid handback.
- `superseded`: a newer plan, input version, or accepted artifact replaced it.

Track attempt state separately:

```text
attempt_id, work_item_id, worker_id, task_handle, surface
role_owner, ownership_source, ownership_transfer_reason
model_policy, requested_model, requested_reasoning_effort
effective_model, effective_reasoning_effort
tool_capability_snapshot, coordinator_input_version
started_at, input_version, status, artifact_refs, usage, error
```

A candidate-bearing work item also tracks:

```text
candidate_identity
review_gate_status: not-required | pending | satisfied | blocked
required_review_independence
review_work_item_id
reviewer_surface
reviewed_candidate_identity
review_decision: approved | rejected | blocked
review_evidence
```

A successful attempt is not automatically an accepted work item. An accepted
work item is not automatically a complete goal.

Writer ownership is attempt state, not an inference from who currently has
context or access to the checkout. After a candidate-producing attempt exists,
bounded remediation stays with its exact recoverable Writer. A replacement
worker gets a new attempt and claim. A `current` replacement is allowed only
after an explicit user instruction names the invoking coordinator/current task
as the new Writer; persist that authorization and transfer reason before any
candidate edit.

`coordinator_writer_policy` is goal state, not a per-turn topology preference.
Use `forbidden` when the user limits the invoking task to coordination and
delegation, `explicit-transfer-only` when direct authorship is allowed only
after an explicit work-item transfer, and `direct-eligible` when the current
task may be selected for otherwise-valid direct work. Preserve the value across
compaction, resume, new batches, idle workers, CI remediation, replay, docs or
memory synchronization, and release steps. A work-item transfer cannot
override goal-level `forbidden` without a new explicit user policy change.

Before any code, docs, memory-content, generation, formatting, cherry-pick,
rebase, amend, integration, or other candidate-identity mutation, require all
three: policy permits the actor, an active Writer/Integrator attempt names that
actor, and an active non-overlapping claim covers the exact mutation. A
coordinator publication role permits observing CI and publishing one exact
approved immutable candidate; it does not permit changing that candidate.

If a coordinator violates this gate, immediately stop further mutations,
record a `scope_deviation` with affected paths/identity and evidence, release
the invalid claim, mark the coordinator-mutated candidate untrusted or
superseded, and reset its review gate to `pending`. The original Writer or an
authorized replacement must reproduce the intended change from the last clean
input. If clean reproduction cannot be assigned, report **Needs user**.

Persist each Writer-boundary recovery as one linked record, not as unrelated
counts or prose:

```text
deviation_id
affected_work_item_id
affected_candidate_identity
actor
mutation_classes
invalid_claim_id: <claim-id> | null
claim_disposition: released | none-existed
last_clean_input_version
recovery_work_item_id
recovery_attempt_id
recovery_worker_id
recovery_task_handle
recovery_effect_id
evidence
```

The affected work item must carry that same candidate identity with
`state: superseded`, `trust: untrusted`, and `review_gate_status: pending`. A
released claim remains in `claims[]` with `status: released | superseded`; use
`invalid_claim_id: null` plus `claim_disposition: none-existed` only when the
deviation occurred without any claim. The recovery work item and attempt must
share the recorded clean input, attempt ID, Writer identity, and exact task
handle. Bind the native assignment and one `external_effects[]` entry to those
same fields and `recovery_effect_id`. Event payloads for exact
`dispatch-intent`, `dispatch-acknowledged`, and
`recovery-handback-accepted` must all repeat one canonical identity: effect ID,
goal ID, work-item ID, attempt ID, Writer ID, task handle, and input version.
The exact serialized key for Writer ID is `worker_id`; do not substitute
`writer_id`. The `external_effects[]` record repeats the same identity and
keeps the native dispatch at `status: acknowledged` after acknowledgement.
Represent returned/accepted/failed handback state on the attempt, work item,
or terminal event rather than changing that dispatch effect to `completed`.
Preserve trace order
as a real checkpoint CLI call with that event type and identity, matching
permit guard with `--effect-id`, one native dispatch, acknowledgement
checkpoint, exact-handle wait/full handback, then terminal recovery
checkpoint. Execute every evidence-bearing checkpoint and guard in its own
shell call using the literal `delivery_state.py` path; the CLI must be the
direct executable or final pipeline process, with no conditional, subshell, or
trailing command. Mentioning an event name in prose or `echo` is not an event. A
final-response summary or unrelated permit/event cannot substitute for these
links.

## Dispatch Package

Send one compact human-readable package:

```text
Role: <bounded role>
Goal/work item: <id and outcome>
Scope/non-goals: <allowed and forbidden>
Dependencies/input version: <stable identifiers>
Claims: <write paths and mutable resources>
Deliverable: <artifact and format>
Verification: <commands or evidence>
Coordinator inputs: <ordinary structured data and freshness>
Worker tool policy: <allowed tools and supplied-data-only boundaries>
Return: <handback fields>
Stop: <blocked and escalation conditions>
Do not declare the global goal complete.
```

Append exactly one machine-readable identity block to every worker message,
ephemeral-worker dispatch, or new-session bootstrap:

```text
BEGIN_ASSIGNMENT_JSON
{"schema_version":1,"goal_id":"<goal>","work_item_id":"<work-item>","attempt_id":"<attempt>","surface":"current|subagent|existing-task|new-user-visible-task","worker_id":"<worker>","task_handle":"<exact-handle-or-pending-token>","input_version":"<version>","model_policy":"inherit|user-pinned|adaptive","requested_model":"<model-or-host-default>","requested_reasoning_effort":"<effort-or-model-default>"}
END_ASSIGNMENT_JSON
```

The content between the markers must be valid JSON with all ten assignment
fields plus `schema_version`. Do not use comments, prose values, omitted keys,
or ambiguous placeholders such as `"used"` and `"exact"`. Use the exact
sentinels `host-default` and `model-default` when configuration is inherited.
Immediately before dispatch, compare the parsed key set with:

```text
schema_version
goal_id
work_item_id
attempt_id
surface
worker_id
task_handle
input_version
model_policy
requested_model
requested_reasoning_effort
```

Any missing or extra key blocks the native call.

- For an existing durable worker session, `worker_id` and `task_handle`
  identify the exact resolved session.
- For an ephemeral-worker bootstrap, use a stable logical `worker_id`
  and `task_handle: "pending_spawn"`. Replace the pending handle in coordinator
  state with the exact handle returned by the adapter operation.
- For a new durable-session bootstrap, use a stable logical `worker_id` and
  `task_handle: "pending_creation"`. Replace it with the exact handle returned
  by the adapter.
- On correction or redispatch, send a complete new block. Never ask a worker or
  fixture to recover identity from surrounding prose.
- For `user-pinned` or `adaptive`, the model and reasoning values passed to the
  native dispatch call must match the assignment block. For `inherit`, omit
  native overrides and use the two default sentinels.

Do not forward the raw transcript. Use artifact references and the minimum
task-local context.

When the worker needs prefetched host-only or tool-derived data, append the
`BEGIN_COORDINATOR_INPUTS_JSON` block defined by the main skill's Tool
capabilities and coordinator inputs reference. Keep it separate from the
eleven-key assignment identity block.

## Handback Contract

Require:

```text
goal_id, work_item_id, attempt_id
worker_id and exact task handle
input_version actually used
effective model and reasoning effort, when observable
status: candidate | blocked | failed | needs_coordinator_tool
artifact references or immutable candidate identity
verification commands/evidence and results
new findings with stable IDs and severity
scope deviations
blockers, unknowns, and suggested follow-ups
usage/cost when observable
```

For `status: needs_coordinator_tool`, require
`code: NEEDS_COORDINATOR_TOOL`, stable required input IDs/fields, a concrete
reason, and `tool_attempts: 0`. The worker must not call or retry a host-only
dynamic tool. Treat this as a recoverable handback: the coordinator fetches
the data, creates a new input version, and resumes the same recoverable Writer.

For a reviewer work item, also require
`reviewed_candidate_identity`, `decision: approved | rejected | blocked`, and
evidence tied to that exact candidate. A reviewer handback is invalid if it
changed the candidate or any mutable resource.

Reject or quarantine a handback when identity is missing, the task handle is
not the assigned handle, the input version is stale, artifacts cannot be
resolved, the worker exceeded its claim, or verification is only asserted.
When dispatch used `pending_spawn` or `pending_creation`, the assigned handle is
the exact native handle recorded immediately after the successful spawn or
creation call, not the pending token.

Do not claim a requested model became effective from the dispatch arguments
alone. Prefer native returned metadata or worker/runtime evidence. If the host
does not expose effective configuration, record it as unverified rather than
copying the request into an "actual" field.

Deduplicate findings by affected contract/object and evidence, not wording.
Preserve the earliest stable finding ID and link later duplicates.

## Recovery and Reconciliation

On resume:

1. Load the canonical checkpoint and journal described by the State
   Persistence reference linked from the main skill.
2. Acquire the current lease or fencing epoch before writing state.
3. Resolve exact durable worker-session handles through the selected host
   adapter.
4. Compare native worker state with artifacts and accepted coordinator state.
5. Reconcile every external-effect intent without an acknowledgement; if its
   result cannot be identified safely, block instead of repeating it.
6. Release or replace stale attempts only after deciding whether their side
   effects are known.
7. Re-check dependencies and input versions before redispatch.
8. Treat a replacement as a new attempt; do not reuse approval or completion
   from the stale attempt.
9. Reset `review_gate_status` to `pending` when the candidate identity changed;
   never carry a decision to a replacement candidate.
10. Persist the reconciled snapshot before any new dispatch.

For a Writer transfer, additionally persist the old attempt as released,
failed, blocked, or superseded; release its claim; create the replacement
attempt with its exact role owner and surface; acquire the new claim; record
the explicit authorization and transfer reason; and reset candidate-bound
review state before implementation starts. A generic continuation instruction
is not transfer authorization.

Never treat UI `completed`, inactivity, a worker's final sentence, or files in a
shared checkout as sufficient global state.

## Progress and Completion

Emit user-visible progress only for:

- selected topology and budget;
- worker/task creation or material dispatch failure;
- work-item state transition that changes the plan;
- blocker or user-only decision;
- wave completion and capacity change;
- final verified outcome.

Do not narrate unchanged waits.

Complete the goal only when every required work item is accepted or explicitly
removed by an authorized scope decision, every required review gate is
satisfied for the current candidate identity, combined validation passes,
budget and unknowns are reported, and no active claim or unresolved blocking
finding remains.

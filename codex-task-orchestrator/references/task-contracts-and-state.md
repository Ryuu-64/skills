# Task Contracts and State

Read this reference before dispatch, handback acceptance, recovery, or global
completion.

## Input Contract

Normalize these fields:

```text
goal_id
goal, scope, non_goals
completion_evidence
mode: plan | execute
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
subagent spawn prompt, or new-task bootstrap:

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

- For an existing user-visible task, `worker_id` and `task_handle` identify the
  exact resolved task.
- For a current-session subagent bootstrap, use a stable logical `worker_id`
  and `task_handle: "pending_spawn"`. Replace the pending handle in coordinator
  state with the exact handle returned by the spawn operation.
- For a new user-visible task bootstrap, use a stable logical `worker_id` and
  `task_handle: "pending_creation"`. Replace it with the exact handle returned
  by task creation.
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
reason, and `tool_attempts: 0`. The worker must not call or retry an App-hosted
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
3. Resolve exact user-visible task handles through native task tools.
4. Compare native task state with artifacts and accepted coordinator state.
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

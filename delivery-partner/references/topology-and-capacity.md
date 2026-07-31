# Topology and Capacity

Read this reference before creating or resuming any worker.

## Terms

- **Work item:** a stable logical unit with goal, dependencies, scope,
  deliverable, verification, and stop conditions.
- **Attempt:** one execution try for one work item.
- **Worker:** the agent executing an attempt.
- **Durable worker session:** a host-managed session the user can enter and
  continue.
- **Execution surface:** where an attempt runs: invoking context, ephemeral
  child worker, existing durable worker session, or newly created durable
  worker session.
- **Topology-safe tool capability:** current host evidence that an exact tool
  can dispatch, complete, and return through one exact execution surface;
  schema visibility alone is not this evidence.
- **Active concurrency:** workers executing at the same time.
- **Claim:** the coordinator's authoritative reservation of a work item and its
  write or mutable-resource scope.
- **Model policy:** whether an attempt inherits configuration, obeys a
  user-pinned configuration, or uses an adaptive coordinator choice.
- **Reviewer role:** a qualitative gate over one immutable candidate; it may be
  executed by the current coordinator or by a separate worker depending on the
  required independence.

Do not require a one-to-one mapping. One worker may process related work items
sequentially; one work item may need replacement attempts; a durable worker
session may contain more than one related attempt. Keep one active write claim per
work item and per overlapping write/resource scope.

Topology counts delegated lanes; surface chooses where each lane runs. They are
orthogonal: `single-worker` may use either an ephemeral worker or one durable
worker session, and `multi-worker` may mix surfaces. New durable-session
creation remains a separate explicit authorization even when `multi-worker`
is selected.

## Topology Decision

Choose `direct` when the work is small, relies heavily on current context,
needs frequent interactive refinement, or would cost more to package and fan
in than to perform, and no delegated Writer already owns the work item or its
candidate. This option also requires
`coordinator_writer_policy: direct-eligible`, or
`explicit-transfer-only` plus a completed explicit transfer for that exact
work item. It is unavailable under goal-level `forbidden`, including for new
work items after compaction or a new batch.

Choose `single-worker` when there is one self-contained lane, a specialist or
isolated context is useful, the work is long-running, or the user needs one
separately visible work line.

Choose `multi-worker` only when at least two lanes pass every hard gate:

1. **Ready:** no unmet dependency is required to start.
2. **Independent progress:** the lane can advance without frequent exchange of
   intermediate state.
3. **Bounded handoff:** the worker can be briefed without copying most of the
   coordinator's conversation.
4. **Isolation:** writes and mutable resources are disjoint or protected by an
   explicit serial claim.
5. **Independent verification:** the deliverable can be assessed before global
   integration.
6. **Fan-in:** the coordinator can compare, deduplicate, reconcile, and validate
   the returned artifacts.
7. **Economic value:** expected time, coverage, specialization, or independent
   perspective gain exceeds spawn, context, coordination, integration, review,
   and recovery cost.

A deliberate ensemble may assign read-only workers to the same object only
when each has a distinct lens or competing hypothesis and the coordinator has
a deduplication and adjudication plan.

## Surface Decision

Choose the surface per work item:

- `current`: invoking context with no delegation; best for small or
  context-heavy direct work.
- `subagent`: logical ephemeral-child surface with low visibility overhead and
  bounded return to this coordinator;
  best when the result does not need independent user-owned history and every
  required tool capability is topology-safe or its required result can be
  prefetched by the coordinator and passed as ordinary data.
- `existing-task`: logical existing-durable-session surface whose exact handle
  is already in scope.
- `new-user-visible-task`: logical new-durable-session surface; use only when
  separate visibility, resumability, or ownership justifies creation cost and
  the user explicitly authorized creation.

These schema labels are host-neutral compatibility values. A host adapter owns
their concrete API mapping.

An allowed surface is not automatically the best surface. Compare packaging
cost, lost context, user-visible noise, independent tool/workspace needs,
expected duration, resumability, and fan-in burden. If no allowed delegated
surface is worth its overhead, select `direct`. If the needed surface is not
authorized or unavailable, report a plan or **Unavailable** instead of silently
substituting another surface.

## Writer Ownership Continuity

Topology may adapt as evidence changes, but ownership of candidate-producing
work does not move implicitly. Once a worker attempt has authored or modified a
candidate, that exact recoverable Writer remains the default owner for bounded
remediation, retry, and follow-up on the same work item.

First apply the goal-level `coordinator_writer_policy`. A user instruction that
the invoking task is coordinator-only, sole coordinator, or only responsible
for coordination and delegation freezes this policy as `forbidden`. Writer
idle time, CI failure, release pressure, replay, docs or memory synchronization,
context compaction, and a new batch do not create a direct-work exception.

- Return review findings to the exact Writer when it is recoverable and still
  authorized for the input version.
- If the Writer is unavailable, use a new worker attempt on an authorized
  surface. Do not silently fall back to `current`.
- Treat "continue", "fix", "finish", "confirm", deadline pressure, coordinator
  context familiarity, or lower packaging cost as execution pressure, not an
  authorship transfer.
- A coordinator-to-Writer transfer requires an explicit user instruction that
  names the invoking coordinator or invoking context as the new Writer for the
  work item. Record why the topology changed, release or supersede the old
  attempt and claim, acquire a new `current` claim, and invalidate every review
  decision tied to the changed candidate.
- After transfer, the invoking task is both coordinator and Writer for that
  work item. It may still own global fan-in, but it cannot satisfy a review gate
  that requires author separation over its own candidate. Dispatch or obtain
  the required independent review before acceptance.

When no exact Writer or authorized replacement surface is available, report
**Blocked** or **Needs user**. Preserving a deadline is not a reason to erase
role boundaries.

Select model configuration together with surface and topology. Estimate the
whole plan's execution, verification, retry, and fan-in cost. A cheaper worker
that needs repeated correction may be more expensive than one stronger
attempt; a fleet of high-reasoning workers may be more expensive than serial
execution. User-pinned configuration and unsupported model/surface
combinations are hard constraints unless fallback was explicitly authorized.

Choose review requirements before review surfaces. A separate reviewer is a
dependent work item, not an automatically parallel companion to every writer.
It becomes ready only after a validated immutable candidate exists. When
author separation is sufficient and the coordinator did not modify the
candidate, coordinator review consumes fan-in capacity but no additional
worker. Stronger independence consumes an authorized worker surface and must
fit the same total, active, model, time/token, retry, and fan-in budgets.

## Capacity Rule

Treat the following as a local decision model, not an industry-standard
formula:

```text
active_workers = min(
  independent_ready_lanes,
  safe_write_or_resource_lanes,
  host_capacity,
  authorized_concurrency,
  token_time_or_cost_capacity,
  coordinator_fan_in_capacity,
  reviewer_or_integration_capacity
)
```

Do not equate ten work items with ten workers or ten active tasks. Queue work
behind a smaller worker pool when review, integration, shared resources, or
human attention is the bottleneck.

## Wave Control

Start the smallest wave that exploits the proven independent lanes. When the
input does not prove multiple lanes, start one worker and reassess from its
handback. When multiple lanes are already proven, do not exceed the computed
active capacity.

Scale up only when:

- independent ready work remains;
- current workers produce complementary, usable output;
- validation and fan-in keep pace;
- no claim, environment, permission, or rate-limit conflict appears; and
- remaining budget covers both execution and result consumption.

Drain or scale down when:

- results repeat without adding evidence;
- workers wait on each other or on an unstable shared decision;
- unreviewed or unintegrated candidates accumulate;
- coordination and correction exceed useful execution;
- stale bases, shared-resource failures, or permission prompts increase;
- the remaining budget cannot cover verification and fan-in.

Prefer serialization, task regrouping, or a shared-contract work item over
additional workers when the bottleneck is dependency or shared state.

## Cost Record

Record enough evidence to compare decisions:

- workers and attempts created, active peak, and surface used;
- requested model policy/configuration and effective configuration when
  observable;
- prompt/context package size when observable;
- token/cost and wall time when observable;
- time to first useful artifact;
- unique versus duplicate findings;
- blocked and idle time;
- failed or replaced attempts;
- conflict, rework, review, and integration backlog;
- final accepted artifacts and remaining unknowns.

Do not claim that parallelism saved time or improved quality without a relevant
baseline or observable comparison. Report unmeasured cost as unknown.

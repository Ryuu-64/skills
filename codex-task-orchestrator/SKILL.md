---
name: codex-task-orchestrator
description: "Use only when the user explicitly asks the current Codex task to orchestrate one goal across delegated Codex workers and authorizes it to choose the worker topology. Select direct, single-worker, or bounded multi-worker execution; choose authorized execution surfaces and model configurations; and own the global work graph, capacity, fan-in, and completion state. Prefer codex-task-create for creation-only requests, codex-task-manage for one-off existing-task actions, and codex-task-write-review-loop for one fixed writer/reviewer pair. 中文触发：由一个 coordinator 自主决定不开、开一个还是多个 Codex worker，并选择获授权的 task/subagent 与模型配置后统一协调。"
compatibility: "Requires Python 3.9+ with stdlib SQLite and a writable CODEX_HOME or explicit state root for the bundled local checkpoint CLI. The CLI is validated on macOS only and does not support shared multi-host coordination."
metadata:
  version: "1.2.0"
  source: "Original by Ryuu"
---

# Codex Task Orchestrator

Choose and run the smallest sufficient worker topology for one goal. Keep the
invoking task as the sole coordinator and global state owner.

## Entry Contract

1. Require an explicit orchestration request. Treat planning-only language as
   authorization to propose a topology, not to create, message, or resume
   workers.
2. Establish:
   - goal, scope, non-goals, completion evidence, and stop conditions;
   - allowed execution surfaces: current task, current-session subagents,
     existing user-visible tasks, newly created user-visible tasks, or an
     explicit subset;
   - whether creation of new user-visible tasks is explicitly authorized;
   - model policy: inherit host/user defaults, user-pinned configuration, or
     adaptive coordinator selection; include allowed models, reasoning
     efforts, and fallback policy when the user constrains them;
   - qualitative review policy: `not-required`, `coordinator`, `independent`,
     or `adaptive`; required independence, allowed review surfaces, named
     reviewers, and any human-only approval;
   - worker budget: maximum total workers, maximum active workers, time/token
     or cost boundary, retry boundary, and review boundary;
   - write sets, shared mutable resources, dependencies, required isolation,
     and human-only decisions.
3. Use `goal-framer` when missing goal fields would change decomposition or
   completion. Do not turn an already accepted goal into a second contract.
4. Confirm the current host exposes every required task or delegation
   capability and every required model override. Finish **Unavailable** for a
   missing required capability rather than substituting local session files,
   guessed task state, or an unverified model.
5. When no explicit budget is supplied, use a local conservative ceiling of
   ten total workers, three active workers, and one replacement attempt per
   work item. These are safety defaults, not universal optimal values.
6. Treat topology and execution surface as separate decisions. A
   `multi-worker` plan may mix subagents and user-visible tasks in one wave.
   General execute-mode orchestration authorizes only surfaces already allowed
   by the entry contract. It never implies permission to create new
   user-visible tasks.
7. A user-pinned model or reasoning effort is a hard constraint unless the user
   explicitly authorizes fallback. Adaptive selection is permitted only for
   unpinned fields and only when the chosen surface exposes a supported
   override.

## Core Protocol

1. **Model the work.** Create stable work-item IDs, dependencies, write/resource
   claims, deliverables, verification, and priority. Keep work items separate
   from attempts, workers, sessions, and user-visible tasks.
2. **Select the state backend.** Read
   [State persistence](references/state-persistence.md). For execute-mode work
   expected to span waves, compaction, or coordinator sessions, require a
   structured durable checkpoint backend before dispatch. Use the bundled
   local SQLite backend for one local coordinator when no qualifying native
   checkpoint exists. Treat task transcripts, project docs, memories, worker
   files, and resume exports as non-authoritative observations.
3. **Choose the topology before dispatch.** Read
   [Topology and capacity](references/topology-and-capacity.md), then select
   `direct`, `single-worker`, or `multi-worker`. Start with the least complex
   topology that can satisfy the goal; worker availability alone is not a
   reason to fan out. This initial choice does not authorize a later
   coordinator-to-Writer role switch after a delegated attempt exists.
4. **Choose the execution surface.**
   - Keep work in the current task when it is small, tightly coupled to current
     context, or cheaper than delegation, provided no delegated Writer already
     owns that work item or candidate.
   - Use current-session subagents for bounded results that should return here
     without user-owned task history. The coordinator may choose this surface
     autonomously when delegation is authorized, the surface is not excluded,
     and the host exposes it.
   - Use existing user-visible tasks only after resolving exact handles through
     `codex-task-manage`; messaging them must be within the authorized
     orchestration scope.
   - Use `codex-task-create` only when the request explicitly authorizes new
     user-visible tasks. Pass one complete bootstrap package per task and do
     not retry a failed creation automatically.
   - Choose per work item, not once for the whole goal. Prefer the cheapest
     allowed surface that preserves the required visibility, isolation,
     resumability, context boundary, and tool access.
   - Preserve Writer ownership after delegation. A rejected candidate,
     remediation finding, retry, or follow-up for the same work item returns
     to its exact recoverable Writer by default. If that Writer cannot
     continue, create a new worker attempt on an authorized surface or report
     **Blocked**/**Needs user**. Coordinator familiarity, deadline pressure,
     convenience, and generic instructions such as "continue", "fix", or
     "confirm" do not transfer Writer ownership to the current task.
   - Transfer Writer ownership to the invoking coordinator only when the user
     explicitly names the coordinator or current task as the new Writer for
     that work item. Before direct implementation, persist the transfer reason,
     stop or release the former Writer attempt and claim, create a new
     `current` attempt and claim, and reset any candidate-bound review decision
     to `pending`. The coordinator must not qualitatively approve the candidate
     it then modifies; satisfy the resulting review gate on an authorized
     independent surface.
5. **Choose model configuration per attempt.**
   - Preserve user-pinned model and reasoning fields exactly.
   - For adaptive fields, use the lowest-cost supported configuration that can
     satisfy the work item's ambiguity, risk, tool use, context, verification,
     and latency needs. Prefer lighter configurations for bounded extraction,
     scans, and repeatable transformations; prefer stronger models or higher
     reasoning for ambiguous planning, high-risk review, reconciliation, and
     difficult implementation.
   - Optimize the joint plan, not worker count and model depth separately. One
     capable worker may cost less than several weak attempts; many
     high-reasoning workers may erase any parallel speed gain.
   - Inspect the live surface capability before applying an override.
     Subagents may accept per-spawn configuration; existing tasks may accept a
     per-message override; a new user-visible task may require the user to name
     the specific model before its creation tool permits an override. When an
     adaptive override is not permitted, inherit the configured default and
     record that the coordinator did not choose it.
6. **Checkpoint and dispatch one bounded wave.** Claim only `ready` work. Give
   each worker one
   role, allowed scope, input version, deliverable, verification, handback
   schema, and stop conditions. Include the exact machine-readable assignment
   block from [Task contracts and state](references/task-contracts-and-state.md)
   in every message, spawn prompt, or task bootstrap. Permit only one active
   write claim for a work item or overlapping write/resource scope.
   Before calling the native tool, preflight the block: exactly one marker
   pair, valid JSON, exactly eleven keys including `schema_version: 1`, values
   consistent with the selected surface and native model arguments, and no
   unresolved handle token except the permitted spawn/creation token. Do not
   dispatch an invalid block and rely on a corrective message.
   Before the native call, persist the claim, attempt ID, pending handle, and
   intended external effect. Immediately after success, persist the exact
   returned handle and dispatch acknowledgement. If either checkpoint cannot
   be written, stop dispatch and reconcile rather than guessing or repeating
   the side effect.
7. **Monitor quietly.** Batch waits when the host supports them. Report
   topology decisions, material state changes, blockers, user decisions, wave
   completion, and final results; do not emit unchanged polling snapshots.
8. **Validate every handback.** Read
   [Task contracts and state](references/task-contracts-and-state.md). Reject
   wrong task/work-item IDs, stale input versions, missing artifacts, scope
   violations, or unsupported completion claims.
9. **Select and satisfy the qualitative review gate.** Read
   [Review gates](references/review-gates.md). Coordinator validation of
   identity, scope, artifacts, deterministic evidence, and global completion
   is always required; qualitative review is a separate conditional gate.
   Model reviewer work as a role and dependent work item before choosing who or
   what surface executes it. The current coordinator may perform bounded
   qualitative review only when it did not modify the candidate and the
   required independence is no stronger than author separation. Dispatch a
   read-only reviewer after an immutable candidate exists when fresh context,
   distinct identity, named expertise, explicit independent review, or the
   candidate's consequence and semantic uncertainty require it. Bind the
   decision to that exact candidate identity; a changed candidate invalidates
   it.
10. **Control capacity after every material event.** Scale up only while
   independent ready work and fan-in capacity remain. Drain or scale down on
   duplicate output, dependency waits, write/resource conflicts, review or
   integration backlog, rate limits, budget pressure, or rising coordination
   cost.
11. **Fan in through the coordinator.** Deduplicate findings, reconcile
   contradictions against evidence, validate combined output, and create
   follow-up work items rather than silently expanding a worker's scope.
12. **Apply specialized subflows without copying them.** Use
   `codex-task-write-review-loop` for one exact writer/reviewer pair. Keep its
   snapshot, role, and round gates intact; its approval is one work-item gate,
   not global completion.
13. **Finish from coordinator evidence only.** A worker or successful attempt
    produces a candidate. Only the coordinator may mark the goal **Complete**,
    **Blocked**, **Needs user**, or **Unavailable**.

Return a compact coordinator record:

```text
Topology: direct | single-worker | multi-worker
Surfaces: <surface by work item>
Models: <requested policy/configuration -> effective configuration or unknown>
Budget: <total, active, retry, and measured usage>
Work: <accepted, running, blocked, superseded IDs>
Ownership: <Writer continuity or explicit transfer by work item>
Evidence: <artifacts and verification>
Reviews: <gate, candidate identity, reviewer surface, decision or blocker>
State: Complete | Blocked | Needs user | Unavailable
```

## State and Recovery

Use the state machine and handback fields in
[Task contracts and state](references/task-contracts-and-state.md) and the
checkpoint protocol in
[State persistence](references/state-persistence.md). Persist every material
state transition, external-effect intent and acknowledgement, exact handle,
accepted artifact, budget change, blocker, and reconciliation result.

A replacement coordinator must load the checkpoint, acquire the current lease
epoch when the backend uses fencing, and reconcile native task state,
artifacts, Git, reviews, CI, and other recorded external effects before sending
new work. Persist that reconciled snapshot first. Never infer a missing task
handle from a shared checkout, title, recency, task transcript, memory, or
worker-written file.

## Stop and Escalate

Stop automatic dispatch and report **Blocked** or **Needs user** when:

- authorization, task identity, goal ownership, or completion criteria are
  ambiguous;
- no safe independent ready lane exists;
- an active claim overlaps another write or mutable-resource claim;
- a required artifact, input version, validation result, or deterministic gate
  is missing;
- a required qualitative review gate has no authorized sufficient surface, or
  its decision names a stale or changed candidate;
- the worker, concurrency, time/token, retry, or review/integration budget is
  exhausted;
- two completed waves add no material new evidence, or repeated findings cannot
  be deduplicated or resolved;
- workers produce irreconcilable conclusions without a decisive evidence test;
- a permission prompt, irreversible action, production access, or policy
  decision requires the user;
- continued execution would require a disallowed surface or broader scope.

Do not add workers to escape a blocker. Re-plan, serialize, narrow scope, or
escalate instead.

## Boundaries

- Use `codex-task-create` when the complete request is only to create tasks.
- Use `codex-task-manage` for one-off lookup, status, wait, message, resume, or
  lifecycle actions over existing tasks.
- Use `codex-task-write-review-loop` directly when the complete topology is one
  fixed writer/reviewer pair.
- Use `goal-framer` when the requested outcome is only a goal contract.
- Own only the bounded checkpoint protocol for the active orchestrated goal.
  Do not act as a general distributed scheduler, merge queue, project tracker,
  shared multi-host persistence service, or durable project knowledge base.
- Do not let peer-to-peer worker messages become a second state owner. Route
  through the coordinator unless the host provides a reliable mailbox and the
  task contract explicitly allows direct communication.

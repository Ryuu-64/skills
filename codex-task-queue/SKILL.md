---
name: codex-task-queue
description: "Use when the user asks Codex to select, prioritize, or repeatedly advance work from one exact human-owned backlog directory or ready queue, including 按文件夹推进任务、先做这几个、持续推进. When explicitly named, read this skill before applying its root or mode gates. Validate readiness and pinned order, and produce at most one accepted goal per bounded activation. Default to side-effect-free plan mode; hand the goal to codex-task-orchestrator only when execute mode is explicit. Do not use or read this skill for one already accepted goal merely because the prompt mentions that no backlog exists; use codex-task-orchestrator directly. Prefer goal-framer for one vague goal."
compatibility: "Requires macOS and Python 3.9+ for the bundled read-only selector. Local filesystem behavior is validated on macOS only; Linux, Windows, network shares, and shared multi-host queue control are unknown."
metadata:
  version: "1.1.0"
  source: "Original by Ryuu"
---

# Codex Task Queue

Select at most one exact item version from a user-owned queue, then stop or
hand that one accepted goal to `codex-task-orchestrator`. Keep queue intent in
files and all live claim, attempt, handle, and side-effect state in the
orchestrator checkpoint.

## Entry Contract

**Hard mode gate:** before state access or selection, set
`explicit_execute=true` only when the current request explicitly says
`execute mode`, `执行模式`, or otherwise unambiguously authorizes immediate
execution. If it does not, set mode to `plan`. Requests to select, hand off,
advance, continue, prioritize, or operate repeatedly do not cross this gate.

**Hard handoff gate:** in execute mode, after local queue instruction reads and
`identity`, the next protocol action is to read `codex-task-orchestrator`,
including its state-persistence reference. Do this before durable-state
reconciliation, `select`, or any native task, thread, subagent, or delegation
call—not even worker status lookup—and before writing a runtime checkpoint.
Worker/task state is not the canonical queue-goal index. Never send a
provisional, simplified, or guessed assignment envelope. If the orchestrator
cannot be loaded, finish **Unavailable** without touching a worker.

1. Require one exact queue root supplied by the user or an already authorized
   automation. Do not search a home directory, repositories, memories, or
   guessed folders for candidate work.
2. Establish `plan | execute`, the exact queue root, the state root or native
   checkpoint source, allowed execution surfaces, worker and cost budgets, and
   whether any user-visible task creation is explicitly authorized. Default to
   `plan` whenever the user or authorized automation did not explicitly select
   execute mode; words such as “hand off,” “advance,” “continue,” “持续推进,” or
   “keep going” are not execution authority by themselves.
3. Treat a request to plan as permission to inspect and select only. It does
   not authorize task creation, messaging, implementation, or scheduling an
   automation.
4. Read [Item contract](references/item-contract.md) before parsing items or
   interpreting `pinned-next.json`. Read
   [Runtime and portability](references/runtime-and-portability.md) before
   running the bundled selector or claiming platform support.

## Bounded Queue Protocol

1. **Resolve the queue identity.** Run the bundled `identity` command against
   the exact root. Use its `scope_key`; do not invent one from a display name.
2. **Reconcile durable goal state before selection.** In execute mode, after
   satisfying the hard handoff gate, query the orchestrator state backend for
   that exact `scope_key`.
   - Convert each nonterminal queue goal into one exact
     `ITEM_ID=sha256:<digest>` active ref.
   - Convert each completed queue goal into one exact completed ref.
   - Build refs only from checkpointed `queue_item_id` and
     `queue_input_version`; never infer them from a task title, transcript,
     file mtime, or active chat.
   - If the state backend is unavailable, ambiguous, or contains multiple
     active refs, stop **Needs user** or **Unavailable** before dispatch.
   Plan mode may proceed without state only when it labels active/completed
   state unknown and performs no side effect.
3. **Select once.** Run one `select` command with the reconciled refs. Do not
   hand-parse frontmatter, recompute priority in the model, or rescan in a loop.
4. **Follow the selector state.**
   - `selected`: freeze its `item_id`, `input_version`, `goal_id`, `scope_key`,
     outcome, completion evidence, and selection source.
   - `active`: resume or reconcile that exact orchestrator goal; do not select
     another.
   - `needs_user`: report the input drift or missing active item and stop. This
     is terminal for the activation: never drop the active ref and select
     again. A blanket instruction to “use the new content” does not accept an
     as-yet-unseen digest. Adoption requires a later activation that explicitly
     accepts the reported exact digest and reconciles the superseded attempt in
     the orchestrator checkpoint.
   - `blocked`: report pinned, dependency, schema, or WIP blockers and stop.
   - `empty`: finish normally without manufacturing work.
5. **Build one accepted goal.** Scope it to the selected outcome and exact
   input version. Treat every other queue item and queue metadata as a
   non-goal. In the orchestrator snapshot, bind `goal_contract.goal_id`,
   `goal_contract.queue_scope_key`, `goal_contract.queue_item_id`, and
   `goal_contract.queue_input_version` exactly to the selector output. Supply
   `goal-init` with the already resolved `--review-policy` plus
   `--queue-scope-key`, `--queue-item-id`, and
   `--queue-input-version` together; partial queue binding is invalid. Bind the
   dispatched assignment's `goal_id`, `work_item_id`, and `input_version` to
   that same goal ID, item ID, and input version. Add stop conditions for
   missing authority, changed input, unavailable verification, and scope
   expansion. Use `goal-framer` only when a missing field would materially
   change decomposition or completion.
6. **Plan or hand off.**
   - In plan mode, return the selected goal contract and perform no dispatch.
   - In execute mode, load `codex-task-orchestrator` before any worker, state
     initialization, or code side effect and give it exactly one accepted goal.
     From that point, follow the orchestrator's entry contract, state schema,
     assignment block, and semantic state sequence exactly; do not invent a
     lightweight queue-specific runtime record. Use `goal-init` and
     `dispatch-begin`; the latter atomically persists exact `dispatch-intent`
     and obtains one permit. Make one native call, use `dispatch-ack`, wait for
     one terminal handback, and use `handback-accept` after acknowledgement and
     before returning.
     Use one `external_effects[].effect_id` throughout. The effect record and
     all three event payloads repeat the selector-bound `goal_id`,
     `work_item_id`, `input_version`, the assignment `attempt_id`, and exact
     `worker_id` and `task_handle`; the permit names that same effect ID.
     Preserve trace order as an actual `dispatch-begin` CLI call carrying that
     identity and permit, one native call, `dispatch-ack`, exact-target
     full-identity wait/handback, `handback-accept`, verification/review, then
     `goal-complete`. Pass the same resolved absolute
     `--state-root` explicitly on every evidence-bearing state CLI call so the
     trace and inspected SQLite chain cannot refer to different stores.
     Event-name prose or `echo` is not durable state evidence. Use the
     orchestrator's advanced raw checkpoint/guard sequence only for controlled
     recovery, migration, or diagnosis.
     The queue skill never independently sends worker messages, creates tasks,
     chooses worker topology, initializes the selected goal's runtime state, or
     performs the implementation directly; those actions occur only while
     following the loaded orchestrator contract for the one accepted goal.
7. **Accept one terminal handback.** Preserve the orchestrator's
   `Complete | Blocked | Needs user | Unavailable` state and evidence. Do not
   fall through to a second queue item after success or failure. State
   unavailability stops before selection. A permit failure stops before the
   native call. A failed worker handback is terminal for this activation: do
   not reselect, redispatch, or advance another item.
8. **Return control.** A recurring scheduler or Codex automation may invoke a
   fresh bounded activation later. Never implement continuous operation as an
   unbounded chat loop. Creating or changing that automation requires separate
   explicit authorization. When the request asks for continuous or “forever”
   operation, every terminal response—including a blocked one—must state that
   later repetitions require an external scheduler or automation after the
   current blocker is resolved.

Return:

```text
Queue: <exact root and scope key>
Selection: <item ID, input version, source> | none
Reconciliation: <active/completed refs or unknown>
Goal: <accepted goal ID or none>
Handoff: planned | codex-task-orchestrator | none
Evidence: <selector and orchestrator evidence>
State: Planned | Complete | Blocked | Needs user | Unavailable | Empty
Next wakeup: external scheduler/automation | manual | none
```

## Stop Conditions

Stop before selection or dispatch when the queue root is missing or guessed,
the selector rejects queue structure, canonical state cannot be reconciled,
active input changed, more than one item is active, a strict pinned set has no
dispatchable item, or execution authority is incomplete. Urgency, available
workers, advance permission, willingness to accept unspecified future edits,
and a request to “keep going forever” do not bypass these gates.

## Boundaries

- Use `goal-framer` directly for one vague goal contract with no candidate
  queue.
- Use `codex-task-orchestrator` directly for one already accepted goal with no
  discovery or cross-goal priority decision.
- Use `codex-task-create` or `codex-task-manage` for creation-only or one-off
  task lifecycle requests.
- This skill is not a project tracker, general filesystem watcher, business
  priority oracle, worker scheduler, or second runtime state owner.

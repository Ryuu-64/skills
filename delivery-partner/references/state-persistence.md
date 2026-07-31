# State Persistence

Read this reference before any delegated execute-mode side effect.

## Contents

- Authority Model
- Checkpoint Contents
- Fresh Initialization and Controlled Bootstrap
- Primary Semantic Interface
- Advanced Raw Write Protocol
- Dispatch Guard
- Resume Protocol

## Authority Model

Keep one canonical checkpoint per `scope_key + goal_id`.

The current snapshot schema 2 and database schema 3 are the active runtime
format. They do not yet contain the full Product scope, execution lease,
cycle, usage, or pending-decision records. Read
[Execution scope, leases, and decisions](execution-scope-leases-and-decisions.md)
for the P0 contract-only boundary and the fail-closed schema 3/database 4
migration required in P1. Do not add those fields to a caller-built schema 2
snapshot or claim that the current CLI enforces them.

- Use a host-native backend only when it exposes structured, durable,
  queryable work items, attempts, claims, exact handles, versions, budgets,
  blockers, external-effect intents, and reconciliation state. A task
  transcript or UI history does not qualify.
- Use `local-sqlite` by default for one user and one local coordinator when no
  qualifying native backend exists.
- Require a shared transactional service or tracker-backed implementation for
  team or multi-host coordination. The bundled CLI does not implement this
  backend.
- Use `none` only for direct or single-session work that cannot outlive the
  current context and has no unresolved external side effect.

The host-neutral path requires an explicit runtime root. A host adapter may
supply a documented local default; the Codex mapping lives in
[Codex host adapter](codex-host-adapter.md). Do not put active coordinator
state in the skill directory, a project repository or its docs, host memory
stores, worker output, or a worker/session transcript. Those surfaces may
retain stable knowledge, evidence links, or observations, but never own live
state.

Choose a stable, non-secret `scope_key`. For repository work, derive it from a
configured logical project identity or a digest of the canonical remote plus
logical environment. Do not use a worktree path alone. Keep `goal_id` stable
across coordinator sessions.

## Checkpoint Contents

Persist a sanitized snapshot containing:

```text
schema_version, goal_status, goal_contract, topology
work_items, attempts, claims, external_effects, reviews
budget, artifacts, blockers, pending_reconciliation
coordinator_writer_policy, scope_deviations
completion_gaps, continuation_scan
```

Both Writer-policy fields are required in every new snapshot. Never omit
`coordinator_writer_policy` and rely on a default. A database upgrade may add a
missing legacy value only as `forbidden`, the fail-closed choice; it must not
infer that an old coordinator is eligible for direct or transferable Writer
ownership.

For `local-sqlite`, include:

```text
topology.state_backend: local-sqlite
topology.dispatch_frozen: true | false
```

A reconstruction after coordinator activity began without a checkpoint also
includes:

```text
topology.bootstrap.mode: reconstructed
topology.bootstrap.history_complete: false
```

Keep external side effects as intent/acknowledgement records with stable
attempt IDs and idempotency identifiers when the native surface supports them.
Store artifact references and immutable identities, not full outputs. Never
store raw prompts, transcripts, messages, credentials, secrets, or customer
data.

The SQLite store is authoritative. `exports/.../resume.json` is an atomic,
human-inspectable derived view and must not be edited or used as a second write
path.

## Fresh Initialization and Controlled Bootstrap

Use `init-goal` only when the goal has not yet produced any coordinator-owned
native side effect. Its initial snapshot must name `local-sqlite` and start
with `dispatch_frozen: false`. It rejects a reconstructed bootstrap snapshot.

Use `bootstrap-goal` when the goal is already in flight but no canonical
checkpoint exists. First freeze all new native side effects. Reconstruct only
the current state supported by native task queries, exact handles, artifacts,
Git/PR/CI, reviews, and other authoritative systems. The bootstrap snapshot
must:

- set `topology.state_backend: local-sqlite`;
- set `topology.dispatch_frozen: true`;
- set `topology.bootstrap.mode: reconstructed`;
- set `topology.bootstrap.history_complete: false`; and
- contain at least one `pending_reconciliation` item.

The first journal event is `state_bootstrapped`, not `goal_initialized`.
Missing history remains explicitly unknown; never synthesize a fake event
timeline. Read-only observation may continue while frozen. New native side
effects may not.

## Primary Semantic Interface

Use `scripts/delivery_state.py` with Python 3.9 or newer. The common path
does not accept a caller-built snapshot, event payload, expected state version,
or lease epoch. Each command reads the current authoritative state and performs
one typed transition in a single SQLite transaction:

```text
optional handoff-accept -> goal-init -> dispatch-begin -> native dispatch
                        -> dispatch-ack -> continuation-scan -> wait-ready
                        -> exact-handle wait -> handback-accept -> work-accept
                        -> continuation-scan -> dispatch again or goal-complete
```

- `handoff-accept` binds one exact Product handoff and planned goal identity,
  then returns an idempotent legacy `handoff_receipt`. The same handoff or goal
  ID cannot be rebound to changed requirement, revision, digest, receiver, or
  goal identity. Snapshot schema 2 does not persist the P0 scope contract or
  scope version, so this command cannot acknowledge a version 2 scope-bound
  handoff.
- `goal-init` builds the initial snapshot from the bounded goal contract and
  requires one resolved semantic review policy: `not-required` or
  `coordinator`. Goals that require independent review remain on the advanced
  raw path until a candidate-bound semantic review transition exists.
  A work-root-selected goal also supplies `--queue-scope-key`, `--queue-item-id`,
  and `--queue-input-version` together; the command rejects a partial set.
  A Product-handoff goal also supplies the accepted `--handoff-id`; a reserved
  goal ID cannot initialize without its exact handoff binding.
  Its present `2 total / 1 active / 1 replacement` defaults are the canonical
  P0 safety defaults. This command does not yet accept or enforce the full
  execution lease contract.
- `dispatch-begin` validates the active coordinator and Writer policy, records
  the work item, attempt, claims, typed dispatch intent, and one-time permit
  atomically.
- `dispatch-ack` requires that exact permit and records the returned target
  handle without asking the caller for a state version or lease epoch.
- `handback-accept` binds the terminal handback to the same effect identity,
  keeps the dispatch effect `acknowledged`, and advances the work item/attempt.
  A completed handback requires a non-empty candidate identity and at least
  one artifact reference before the transition is committed.
- `work-accept` records verification and the candidate-bound review decision,
  accepts one returned work item, and releases its claims. Coordinator review
  requires author separation. `not-required` records no review decision.
- `continuation-scan` records evidence-backed completion gaps after each
  material event. `dispatch-begin --gap-id` covers one ready gap and requires
  its deliverables, verification, and claims. Covering a gap makes the prior
  scan stale; scan again after the dispatch acknowledgement before waiting.
- `wait-ready` rejects stale scans and uncovered `executable` or `scoutable`
  gaps before a native wait.
- `goal-complete` supports multiple accepted work items and requires a fresh
  scan with an empty completion gap list. Independent review still fails closed
  on the semantic work-accept path.

Every success emits a small receipt with
`ok`, `action`, `state_version`, `identity`, and `next_action`;
`dispatch-begin` also returns `permit_id`. Full snapshots and event bodies stay
inside SQLite and are available through `show` for reconciliation.

Example common path:

```bash
python3 scripts/delivery_state.py \
  --state-root "/absolute/runtime/root" handoff-accept \
  --scope-key "<stable-scope>" --handoff-id "<handoff-id>" \
  --requirement-id "<requirement-id>" --revision 1 \
  --payload-digest "<immutable-digest>" --goal-id "<goal-id>" \
  --receiver-id "<exact-delivery-receiver>"

python3 scripts/delivery_state.py \
  --state-root "/absolute/runtime/root" goal-init \
  --scope-key "<stable-scope>" --goal-id "<goal-id>" \
  --coordinator-id "<coordinator-id>" --objective "<objective>" \
  --handoff-id "<handoff-id>" \
  --scope "<bounded-scope>" --completion-evidence "<evidence>" \
  --stop-condition "<stop>" --writer-policy forbidden \
  --review-policy coordinator

python3 scripts/delivery_state.py \
  --state-root "/absolute/runtime/root" dispatch-begin \
  --scope-key "<stable-scope>" --goal-id "<goal-id>" \
  --coordinator-id "<coordinator-id>" --work-item-id "<work-item>" \
  --attempt-id "<attempt>" --worker-id "<worker>" \
  --task-handle "<exact-or-pending-handle>" --surface existing-task \
  --input-version "<immutable-input>" --effect-id "<effect>" \
  --role writer --deliverable "<deliverable>" \
  --verification "<work-item verification>" --claim "<bounded-claim>"

python3 scripts/delivery_state.py \
  --state-root "/absolute/runtime/root" dispatch-ack \
  --scope-key "<stable-scope>" --goal-id "<goal-id>" \
  --coordinator-id "<coordinator-id>" --effect-id "<effect>" \
  --task-handle "<returned-exact-handle>"

python3 scripts/delivery_state.py \
  --state-root "/absolute/runtime/root" continuation-scan \
  --scope-key "<stable-scope>" --goal-id "<goal-id>" \
  --coordinator-id "<coordinator-id>" --scan-id "<scan-id>" \
  --material-event "dispatch-ack:<effect>" \
  --input-version "<scan-input>" \
  --gap '{"gap_id":"<gap>","statement":"<remaining work>","evidence_refs":["<evidence>"],"classification":"running","covered_by_work_item":"<work-item>","blocker":null,"recheck_trigger":"worker handback"}'

python3 scripts/delivery_state.py \
  --state-root "/absolute/runtime/root" wait-ready \
  --scope-key "<stable-scope>" --goal-id "<goal-id>" \
  --coordinator-id "<coordinator-id>" --scan-id "<scan-id>"

python3 scripts/delivery_state.py \
  --state-root "/absolute/runtime/root" handback-accept \
  --scope-key "<stable-scope>" --goal-id "<goal-id>" \
  --coordinator-id "<coordinator-id>" --effect-id "<effect>" \
  --outcome completed --candidate-identity "<candidate>" \
  --artifact-ref "<artifact>"

python3 scripts/delivery_state.py \
  --state-root "/absolute/runtime/root" work-accept \
  --scope-key "<stable-scope>" --goal-id "<goal-id>" \
  --coordinator-id "<coordinator-id>" --effect-id "<effect>" \
  --verification "<fresh evidence>" --review-decision approved \
  --reviewer-surface coordinator

python3 scripts/delivery_state.py \
  --state-root "/absolute/runtime/root" continuation-scan \
  --scope-key "<stable-scope>" --goal-id "<goal-id>" \
  --coordinator-id "<coordinator-id>" --scan-id "<final-scan>" \
  --material-event "work-accepted:<effect>" \
  --input-version "<final-scan-input>"

python3 scripts/delivery_state.py \
  --state-root "/absolute/runtime/root" goal-complete \
  --scope-key "<stable-scope>" --goal-id "<goal-id>" \
  --coordinator-id "<coordinator-id>"
```

## Advanced Raw Write Protocol

The raw `init-goal`, `bootstrap-goal`, `checkpoint`, and
`assert-dispatchable` commands remain for migration, controlled bootstrap,
reconciliation, and diagnostics. They are not the default LLM Interface.
`--state-root` is a global option: when supplied, place it immediately after
`delivery_state.py` and before the subcommand.

1. Establish the goal with `init-goal` or the controlled `bootstrap-goal`
   path. Both create state version `1` and lease epoch `1`.
2. Before every material external side effect, write a checkpoint with the
   attempt, claim, pending handle, and one unique intended `effect_id`. Set the
   matching external effect's status to exactly `intent`,
   `pending_creation`, or `pending_dispatch`; the dispatch guard rejects a
   generic `pending` status.
3. Run `assert-dispatchable` for that exact state version, lease epoch, and
   effect ID. Before a bounded wave, reject duplicate attempt IDs, effect IDs,
   or target handles. Perform exactly one named native call for each returned
   permit.
4. Immediately checkpoint its exact handle, returned identity, and
   acknowledgement using `--expected-version` and a mandatory `--event` JSON
   file under the runtime root. If the native call returned success but this
   checkpoint fails, treat the side effect as already executed: reconcile it
   by exact identity and never call the target again.
5. Checkpoint handbacks, verification, candidate/review identity, claim
   release, budget changes, blockers, and final status.
6. Renew the lease during long waits. Release it at an intentional handoff or
   terminal state.

Feed sanitized snapshot JSON on stdin with `--snapshot -` when practical. If a
temporary snapshot or event file is needed, stage it under the runtime root
and remove it after the checkpoint. Never create `.orchestrator`, checkpoint
helper files, or synthesized scratch artifacts in a project/workspace unless
the user explicitly requested them as deliverables.

Construct and validate the complete JSON object before the CLI call. Pipe it
into the same command, for example
`<snapshot-producing-command> | python3 scripts/delivery_state.py
--state-root "/absolute/runtime/root" init-goal ... --snapshot -`. Do not run
`init-goal`, `bootstrap-goal`, or
`checkpoint` with a bare `--snapshot -`: that sends empty stdin, fails with an
input error, and is not a valid capability or storage preflight.

Example entry points:

```bash
python3 scripts/delivery_state.py \
  --state-root "/absolute/runtime/root" list-goals \
  --scope-key "<stable-scope>"

python3 scripts/delivery_state.py \
  --state-root "/absolute/runtime/root" init-goal \
  --scope-key "<stable-scope>" --goal-id "<goal-id>" \
  --coordinator-id "<coordinator-id>" --snapshot -

python3 scripts/delivery_state.py \
  --state-root "/absolute/runtime/root" bootstrap-goal \
  --scope-key "<stable-scope>" --goal-id "<goal-id>" \
  --coordinator-id "<coordinator-id>" --snapshot -

python3 scripts/delivery_state.py \
  --state-root "/absolute/runtime/root" checkpoint \
  --scope-key "<stable-scope>" --goal-id "<goal-id>" \
  --coordinator-id "<coordinator-id>" --lease-epoch 1 \
  --expected-version 1 --event-type dispatch-intent \
  --event "/absolute/runtime/root/dispatch-intent-event.json" \
  --snapshot -

python3 scripts/delivery_state.py \
  --state-root "/absolute/runtime/root" assert-dispatchable \
  --scope-key "<stable-scope>" --goal-id "<goal-id>" \
  --coordinator-id "<coordinator-id>" --lease-epoch 1 \
  --expected-version 2 --effect-id "<effect-id>"
```

Provide exactly one sanitized snapshot JSON object on stdin for each command.
For evidence-bearing `checkpoint` and `assert-dispatchable` calls, use one
shell execution per state CLI call, pass the same resolved absolute
`--state-root` explicitly, name the literal script path, and leave the state
CLI as the direct executable or final process in the pipeline. Do not append
release, cleanup, inspection, or another command; do those in a later shell
execution. A compound shell's final zero exit cannot prove an earlier state
call succeeded.

All commands emit one JSON object. Validation/configuration errors exit `2`,
optimistic version conflicts exit `3`, lease/fencing failures exit `4`, and
storage errors exit `5`. Dispatch-policy rejections exit `6`. On any nonzero
exit, stop dispatch and reconcile.

## Dispatch Guard

`assert-dispatchable` runs inside an immediate SQLite transaction. It requires:

- the exact goal and current unexpired coordinator lease epoch;
- the caller's exact current state version;
- `goal_status: running`;
- `topology.state_backend: local-sqlite`;
- `topology.dispatch_frozen: false`;
- an empty `pending_reconciliation` list; and
- exactly one matching pending external-effect intent.

On success it records and returns one deterministic one-time permit for
`scope + goal + state version + lease epoch + effect ID`. The same tuple cannot
receive a second permit. `show` exposes permit history for recovery. A permit
is narrow evidence that the state gate passed; it is not an acknowledgement
from the native system and cannot prove whether the following call occurred.

The primary `dispatch-begin` command applies these same checks while recording
the typed intent and permit atomically. Call `assert-dispatchable` separately
only on the advanced raw path.

Call the native tool immediately after receiving the permit. If execution
stops before an acknowledgement checkpoint, the next coordinator must
reconcile the permitted intent and must not simply request another permit or
repeat the side effect.

The dispatch-permit journal is database schema v2. The bundled CLI upgrades a
local v1 database in place by adding the journal before opening it for normal
work. Unknown versions fail closed. Older CLIs reject the upgraded database
instead of silently coordinating without the permit gate.

## Resume Protocol

1. Derive the stable `scope_key` before state lookup. Call `list-goals` with
   that exact `--scope-key`; never invoke it without the required scope. Then
   use `show` with the exact scope, goal, and coordinator IDs to load the
   canonical snapshot and journal.
2. Acquire the lease. A takeover increments the fencing epoch; an old
   coordinator cannot checkpoint after that.
3. Reconcile every `pending_reconciliation` item and any intent without a
   confirmed acknowledgement against native task handles, artifact identity,
   Git/PR/CI state, and other recorded systems.
4. If a native side effect may have happened but cannot be identified safely,
   record **Needs user** or **Blocked**. Do not repeat it.
5. Re-check dependencies, input versions, claims, budgets, candidate identity,
   and review gates.
6. Write a reconciled checkpoint with the current lease epoch. Clear
   `pending_reconciliation` and set `topology.dispatch_frozen: false` only when
   the evidence supports doing so.
7. Record the next exact effect intent and obtain a fresh one-time dispatch
   permit before dispatching the next bounded wave.

SQLite provides durable local restart recovery, not distributed consensus.
Never mount one SQLite file as a shared multi-host coordinator backend.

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

Snapshot schema 3 and database schema 4 are the active runtime format. They
persist the exact Product scope, accepted requirement, execution lease,
cycles, usage, and decisions used by the bundled local budget controller. Read
[Execution scope, leases, and decisions](execution-scope-leases-and-decisions.md)
for the enforced identity and budget rules. Older snapshots migrate frozen
with `execution-lease-required`; migration never infers missing authority.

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
scope_contract, accepted_requirement_ref, execution_lease
cycles, usage_records, pending_decisions, cancellation_intents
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

Use semantic `goal-init` for every fresh active goal. It constructs active
authority from the exact Product scope, accepted requirement, and execution
lease. Raw `init-goal` cannot create active authority: it accepts only a
lease-less reconstructed recovery snapshot with `dispatch_frozen: true`,
incomplete history, and pending reconciliation that requires a new execution
lease.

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

The option contracts and examples in this section are the canonical
model-facing schema. Do not run the top-level CLI or any semantic subcommand
with `--help`, and do not inspect or search `delivery_state.py` source to
discover arguments. If this section does not cover a required semantic call,
stop **Blocked** and report the documentation gap.

```text
optional handoff-accept -> goal-init -> dispatch-begin -> native dispatch
                        -> dispatch-ack -> continuation-scan -> wait-ready
                        -> exact-handle wait -> handback-accept -> work-accept
                        -> cycle-close -> continuation-scan
                        -> dispatch again or goal-complete
```

- `handoff-accept` binds one exact Product handoff and planned goal identity,
  then returns an idempotent `handoff_receipt`. The same handoff or goal
  ID cannot be rebound to changed requirement, revision, digest, receiver, or
  goal identity. A scope-bound handoff also binds its exact scope-contract
  digest. A Product-impacting resolution binds feedback revision, payload
  digest, and selected option.
- `goal-init` builds the initial snapshot from the bounded goal contract and
  requires one resolved semantic review policy: `not-required` or
  `coordinator`. Goals that require independent review remain on the advanced
  raw path until a candidate-bound semantic review transition exists.
  A work-root-selected goal also supplies `--queue-scope-key`, `--queue-item-id`,
  and `--queue-input-version` together; the command rejects a partial set.
  Every goal supplies an exact `--scope-contract`, requirement identity, and
  `--execution-lease`. A Product-handoff goal also supplies the accepted
  `--handoff-id`; a reserved goal ID cannot initialize without the exact
  handoff, requirement, and scope-digest binding. Worker and attempt ceilings
  are derived from the lease rather than caller defaults.
- `dispatch-begin` validates the active coordinator and Writer policy, records
  the cycle, budget reservation, work item, attempt, claims, typed effect
  intent, and one-time permit atomically. It rejects expired, revoked,
  exhausted, identity-drifted, decision-blocked, or usage-unknown continuation
  before any native call.
- `dispatch-ack` requires that exact permit and records the returned target
  handle without asking the caller for a state version or lease epoch.
- `handback-accept` binds the terminal handback to the same effect identity,
  keeps the dispatch effect `acknowledged`, and advances the work item/attempt.
  A completed handback requires a non-empty candidate identity and at least
  one artifact reference before the transition is committed. Host-verified
  usage may be supplied as one structured record; absent fields remain
  `unknown`, never zero.
- `work-accept` records verification and the candidate-bound review decision,
  accepts one returned work item, and releases its claims. Coordinator review
  requires author separation. `not-required` records no review decision.
- `cycle-close` records the structured progress delta, releases unused
  reservations, computes remaining budget, and returns one of
  `continue | wait | reframe | stop | complete`. Two consecutive no-progress
  cycles stop automatic continuation.
- `decision-open` deduplicates immutable human/Product decision identities and
  freezes only affected work/effects. `decision-resolve` requires an exact
  user choice or a feedback-bound Product handoff receipt; generic continuation
  cannot resolve it.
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
  --receiver-id "<exact-delivery-receiver>" \
  --scope-contract-digest "<exact-scope-digest>"

python3 scripts/delivery_state.py \
  --state-root "/absolute/runtime/root" goal-init \
  --scope-key "<stable-scope>" --goal-id "<goal-id>" \
  --coordinator-id "<coordinator-id>" --objective "<objective>" \
  --handoff-id "<handoff-id>" \
  --scope-contract "/absolute/runtime/root/product-scope.json" \
  --requirement-id "<requirement-id>" --requirement-revision 1 \
  --requirement-payload-digest "<immutable-digest>" \
  --execution-lease "/absolute/runtime/root/execution-lease.json" \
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
  --cycle-id "<cycle>" --effect-class dispatch \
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
  --state-root "/absolute/runtime/root" cycle-close \
  --scope-key "<stable-scope>" --goal-id "<goal-id>" \
  --coordinator-id "<coordinator-id>" --cycle-id "<cycle>" \
  --terminal-state progressed --new-candidate-identity "<candidate>"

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

Decision and revocation commands use the same exact state root and immutable
decision identity:

```bash
python3 scripts/delivery_state.py \
  --state-root "/absolute/runtime/root" decision-open \
  --scope-key "<stable-scope>" --goal-id "<goal-id>" \
  --coordinator-id "<coordinator-id>" \
  --decision-class delivery-human-gated --decision-key "<decision-key>" \
  --decision-revision 1 --decision-payload-digest "<digest>" \
  --input-version "<input-version>" --affected-work-item "<work-item>" \
  --authorized-effect "<effect-class>" \
  --option "<option-a>" --option "<option-b>"

python3 scripts/delivery_state.py \
  --state-root "/absolute/runtime/root" decision-resolve \
  --scope-key "<stable-scope>" --goal-id "<goal-id>" \
  --coordinator-id "<coordinator-id>" \
  --decision-class delivery-human-gated --decision-key "<decision-key>" \
  --decision-revision 1 --decision-payload-digest "<digest>" \
  --input-version "<input-version>" --selected-option "<option-a>" \
  --resolution-source user-explicit

python3 scripts/delivery_state.py \
  --state-root "/absolute/runtime/root" execution-lease-revoke \
  --scope-key "<stable-scope>" --goal-id "<goal-id>" \
  --coordinator-id "<coordinator-id>" --reason "<revocation reason>"
```

## Advanced Raw Write Protocol

The raw `init-goal`, `bootstrap-goal`, and `checkpoint` commands remain for
migration, controlled bootstrap, reconciliation, and diagnostics. They are
not the default LLM interface. Raw `init-goal` accepts only lease-less frozen
recovery state. `bootstrap-goal` may preserve evidence-backed bounded state,
but it also requires frozen reconstructed state and cannot synthesize new
authority.
For schema 3 bounded goals, raw checkpoint cannot change goal status,
topology, reconciliation, scope, lease, work, attempt, effect, budget, cycle,
usage, or decision state. `assert-dispatchable` rejects bounded goals; only
semantic `dispatch-begin` may reserve budget and issue a permit.
`--state-root` is a global option: when supplied, place it immediately after
`delivery_state.py` and before the subcommand.

1. Establish fresh active authority with semantic `goal-init`. Use raw
   `init-goal` or `bootstrap-goal` only for a frozen recovery snapshot. All
   three create state version `1` and lease epoch `1`.
2. Reconstruct only evidence-backed legacy state and keep
   `dispatch_frozen: true` with explicit reconciliation.
3. Bind `snapshot.goal_contract.goal_id` exactly to CLI `--goal-id`; an
   identity mismatch must create no goal, event, or coordinator lease.
4. Do not add an execution lease or reset a bounded counter through raw
   checkpoint. Use `goal-init`, `dispatch-begin`, `handback-accept`,
   `work-accept`, `cycle-close`, and decision commands.
5. Renew the coordinator lease during long recovery waits. Release it at an
   intentional handoff or terminal state.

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
  --expected-version 1 --event-type reconciliation-observed \
  --event "/absolute/runtime/root/reconciliation-event.json" \
  --snapshot -
```

Provide exactly one sanitized snapshot JSON object on stdin for each command.
For evidence-bearing `checkpoint` calls, use one shell execution per state
CLI call, pass the same resolved absolute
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

Semantic `dispatch-begin` runs inside an immediate SQLite transaction. It
requires:

- the exact goal and current unexpired coordinator lease epoch;
- an active, unexpired, identity-matched execution lease;
- `goal_status: running`;
- `topology.state_backend: local-sqlite`;
- `topology.dispatch_frozen: false`;
- an empty `pending_reconciliation` list;
- authorized Writer, surface, claim, and effect identities;
- no affected unresolved decision; and
- available cycle, worker, active, attempt, review, wall-time, and observable
  request/token budget.

On success it records and returns one deterministic one-time permit for
`scope + goal + state version + lease epoch + effect ID` while atomically
recording the cycle reservation, attempt, claims, and effect intent. The same tuple cannot
receive a second permit. `show` exposes permit history for recovery. A permit
is narrow evidence that the state gate passed; it is not an acknowledgement
from the native system and cannot prove whether the following call occurred.

`assert-dispatchable` remains only as a fail-closed compatibility/diagnostic
entry point and rejects schema 3 bounded goals. It cannot bypass
`dispatch-begin`.

Call the native tool immediately after receiving the permit. If execution
stops before an acknowledgement checkpoint, the next coordinator must
reconcile the permitted intent and must not simply request another permit or
repeat the side effect.

The active ledger is database schema 4. Older databases migrate in place;
legacy snapshots remain frozen until exact scope and execution authority are
accepted. Unknown versions fail closed.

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

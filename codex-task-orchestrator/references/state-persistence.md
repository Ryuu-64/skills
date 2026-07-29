# State Persistence

Read this reference before execute-mode dispatch that may cross a wave,
compaction boundary, coordinator session, or process restart.

## Contents

- Authority Model
- Checkpoint Contents
- Write Protocol
- Resume Protocol

## Authority Model

Keep one canonical checkpoint per `scope_key + goal_id`.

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

Runtime data belongs under `${CODEX_HOME}/orchestrator/` by default, or under an
explicit runtime root. Do not put active coordinator state in the skill
directory, a project repository or its docs, `.codex/memories`, AgentMemory,
worker output, or a user-visible task transcript. Those surfaces may retain
stable knowledge, evidence links, or observations, but never own live state.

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
```

Keep external side effects as intent/acknowledgement records with stable
attempt IDs and idempotency identifiers when the native surface supports them.
Store artifact references and immutable identities, not full outputs. Never
store raw prompts, transcripts, messages, credentials, secrets, or customer
data.

The SQLite store is authoritative. `exports/.../resume.json` is an atomic,
human-inspectable derived view and must not be edited or used as a second write
path.

## Write Protocol

Use `scripts/orchestrator_state.py` with Python 3.9 or newer. It uses only the
standard library.

1. Initialize the goal with `init-goal`; this creates state version `1` and
   lease epoch `1`.
2. Before every material external side effect, write a checkpoint with the
   attempt, claim, pending handle, and intended effect.
3. Perform the native call once.
4. Immediately checkpoint its exact handle, returned identity, and
   acknowledgement using `--expected-version`.
5. Checkpoint handbacks, verification, candidate/review identity, claim
   release, budget changes, blockers, and final status.
6. Renew the lease during long waits. Release it at an intentional handoff or
   terminal state.

Feed sanitized snapshot JSON on stdin with `--snapshot -` when practical. If a
temporary snapshot or event file is needed, stage it under the runtime root
and remove it after the checkpoint. Never create `.orchestrator`, checkpoint
helper files, or synthesized scratch artifacts in a project/workspace unless
the user explicitly requested them as deliverables.

Example entry points:

```bash
python3 scripts/orchestrator_state.py init-goal \
  --scope-key "<stable-scope>" --goal-id "<goal-id>" \
  --coordinator-id "<coordinator-id>" --snapshot -

python3 scripts/orchestrator_state.py checkpoint \
  --scope-key "<stable-scope>" --goal-id "<goal-id>" \
  --coordinator-id "<coordinator-id>" --lease-epoch 1 \
  --expected-version 1 --event-type dispatch-intent \
  --snapshot -
```

Provide exactly one sanitized snapshot JSON object on stdin for each command.

All commands emit one JSON object. Validation/configuration errors exit `2`,
optimistic version conflicts exit `3`, lease/fencing failures exit `4`, and
storage errors exit `5`. On any nonzero exit, stop dispatch and reconcile.

## Resume Protocol

1. Use `list-goals` and `show` to load the canonical snapshot and journal.
2. Acquire the lease. A takeover increments the fencing epoch; an old
   coordinator cannot checkpoint after that.
3. Reconcile every `pending_reconciliation` item and any intent without a
   confirmed acknowledgement against native task handles, artifact identity,
   Git/PR/CI state, and other recorded systems.
4. If a native side effect may have happened but cannot be identified safely,
   record **Needs user** or **Blocked**. Do not repeat it.
5. Re-check dependencies, input versions, claims, budgets, candidate identity,
   and review gates.
6. Write a reconciled checkpoint with the current lease epoch.
7. Only then dispatch the next bounded wave.

SQLite provides durable local restart recovery, not distributed consensus.
Never mount one SQLite file as a shared multi-host coordinator backend.

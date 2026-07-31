# Execution Scope, Leases, and Decisions

Read this reference before accepting a new Product handoff, authorizing
multi-cycle execution, handling module scope drift, or opening a technical
decision.

## P0 Contract-Only Boundary

This reference freezes the Product/Delivery contract for the P0 batch. The
bundled state CLI currently enforces coordinator fencing, Writer ownership,
claims, worker caps, retry budget, and candidate-bound review. The full
scope-bound Product handoff, execution lease, cycle, usage, and decision
budgets below are **not transactionally enforced** until P1 changes the SQLite
schema and semantic commands.

Until that implementation exists:

- do not claim hard execution-budget support;
- do not use the legacy `handoff-accept` receipt as proof that a version 2
  Product scope was persisted;
- do not treat this document or an LLM-maintained counter as an authoritative
  runtime ledger;
- keep execution within the existing bounded goal and semantic CLI gates;
- do not automatically renew work across multiple cycles on the strength of
  this contract alone; and
- return **Needs user** when the requested run depends on a P1-only hard gate.

## Scope Identity

Accept one exact Product scope contract:

```yaml
schema_version: 1
kind: product_scope
scope_id: <stable scope ID>
scope_kind: engineering | module
engineering_root: <canonical logical engineering identity>
module_root: <exact module identity or null>
parent_scope_id: <engineering scope ID or null>
allowed_paths:
  - <authorized path or logical owner boundary>
external_dependencies:
  - identity: <dependency identity>
    access: read-only
scope_version: <immutable version or digest>
```

Validate before execution:

- `engineering` requires null module and parent identities.
- `module` requires a module identity, parent engineering scope, and non-empty
  allowed paths.
- External dependencies are read-only unless a later accepted scope version
  explicitly grants mutation authority.
- Worktree paths do not define the engineering identity.
- Scope version drift invalidates the affected lease, candidate review, and
  unaccepted work.

### Module Drift

When module work requires a shared layer, another module, or an engineering
configuration outside `allowed_paths`:

1. stop candidate production and new dispatch for the affected work;
2. preserve genuinely independent lanes only when their inputs, dependencies,
   claims, and remaining budget are still valid;
3. record the affected paths, dependency, reason, risk, and finite options;
4. open one `product-impacting` feedback revision;
5. route the immutable packet to `$product-partner`; and
6. require an explicitly accepted scope revision, exact handoff receipt,
   reconciliation, and a new lease before affected work resumes.

Deadline, test failure, Writer idleness, checkout access, or generic
continuation does not expand module scope.

## Execution Lease

An execution lease is explicit user authorization for one bounded Delivery
goal. It is not a Product requirement, coordinator fencing lease, task
session, or unlimited continuation grant.

```yaml
schema_version: 1
kind: execution_lease
lease_id: <stable unique ID>
goal_id: <bounded Delivery goal>
scope_ref:
  scope_id: <exact scope ID>
  scope_version: <exact scope version>
  contract_digest: <exact product_scope digest>
requirement_ref:
  requirement_id: <accepted requirement ID>
  revision: <accepted revision>
  payload_digest: <immutable accepted payload digest>
baseline_ref: <immutable code or input baseline>
expires_at: <absolute timestamp>
budget:
  max_cycles: <positive integer>
  max_total_workers: 2
  max_active_workers: 1
  max_total_attempts: <positive integer>
  max_attempts_per_work_item: <positive integer>
  max_review_attempts: <positive integer>
  max_wall_time_seconds: <positive integer>
  max_requests: <positive integer or null>
  max_total_tokens: <positive integer or null>
allowed_effects:
  - <authorized effect class>
forbidden_effects:
  - <effect class requiring another decision>
stop_conditions:
  - <deterministic or user-gated condition>
status: active | exhausted | expired | revoked | completed
```

The no-input safety defaults are `max_total_workers: 2`,
`max_active_workers: 1`, and one replacement attempt per work item. They match
the current `goal-init` CLI defaults. They are local safety ceilings, not a
universal optimum. Any larger value must be explicit in the lease.

Rules:

- Worker, active-worker, total-attempt, per-work-item-attempt, review-attempt,
  cycle, and wall-time limits are finite.
- `max_active_workers` cannot exceed `max_total_workers`.
- Required review and final fan-in retain reserved capacity.
- Request and token caps apply only when the host provides trustworthy,
  request-bound usage.
- Missing usage is `unknown`, never zero. Worker, attempt, cycle, and wall-time
  caps remain mandatory proxies.
- Expiry, exhaustion, revocation, or changed scope, requirement, baseline, or
  effect class blocks new dispatch.
- A relaxed limit requires a new lease. Never edit an active lease in place.
- Coordinator fencing epoch and execution lease ID are separate identities.

## Bounded Cycle

One automatic cycle follows:

```text
observe -> reconcile -> select -> reserve -> freeze input -> dispatch
-> accept handback -> verify/review -> record usage -> close
```

The terminal cycle state is one of:

```text
progressed | waiting | blocked | needs_user | superseded | completed
```

Do not use generic `active` or `continue` as a cycle terminal state. A closed
cycle records its input identities, reservation, work/attempt/worker,
candidate, evidence, review, observable usage, progress delta, remaining
budget, and next action.

Until P1 implements `cycle-close`, these fields are contract design only and
cannot authorize another automatic cycle.

## Technical Decision Classes

Classify a technical fork before asking Product or the user:

| Class | Boundary | Owner and route |
| --- | --- | --- |
| `delivery-autonomous` | Inside accepted scope, reversible, low risk, no change to Product truth | Delivery records rationale and continues inside the valid lease |
| `delivery-human-gated` | Product truth unchanged, but irreversible data, security boundary, long-lived architecture, or explicit human-only choice is involved | Delivery asks the user once and records an exact decision |
| `product-impacting` | Product behavior, scope, non-goal, acceptance, business order, timing, or long-term business cost changes | Delivery freezes affected work and sends versioned execution impact to Product |

Do not escalate every reversible implementation detail to Product. Do not
downgrade a Product-impacting change merely because it is easier to implement.

### Delivery-Human-Gated

Bind the pending decision to:

```text
decision identity + input version + affected work + authorized effect
```

Only an explicit user choice that uniquely names or unambiguously answers that
pending decision resolves it. Generic `continue`, `confirm`, `do it`, silence,
or a recommendation does not authorize the effect.

### Product-Impacting

Open one immutable `execution_impact_feedback` revision using the schema in
`product-partner/references/product-contracts.md`.

- Freeze only affected work.
- Preserve Delivery-owned options, cost, technical risks, candidate, review,
  and technical recommendation.
- A required review that is rejected or blocked keeps the decision in
  technical rework or blocked state; do not make Product or the user close an
  unresolved technical gate.
- Deduplicate by `feedback_id + feedback_revision + payload_digest`.
- Changed evidence or options require a greater revision and supersede the
  prior immutable revision.
- Transport acknowledgement requires an exact `execution_impact_receipt`.
  Message-send success is not a receipt and receipt is not Product acceptance.
- If transport is unavailable, return the immutable packet and exact
  `$product-partner` route, keep it pending, and create no new task.

After the user accepts a Product revision, affected execution resumes only
after the new immutable handoff and exact receipt are reconciled. A scope,
requirement, baseline, or effect-class change requires a new execution lease.

## Field Ownership

| Fact | Owner |
| --- | --- |
| Product behavior, scope, non-goals, acceptance, business order, Product recommendation | Product |
| Technical options, candidate, validation evidence, cost, technical risk, Delivery recommendation | Delivery |
| Independent technical risk opinion | Reviewer |
| Product revision acceptance and human-only decisions | User |
| Work items, attempts, claims, lease, budget, cycle, usage, and runtime state | Delivery deterministic state |

No owner rewrites another owner's evidence. Cross-capability transfer uses
immutable payloads and exact receipts, not a conversation summary.

## P1 State and Migration Contract

P1 will implement this contract by moving from current snapshot schema 2 and
database schema 3 to **snapshot schema 3** and **database schema 4**.

Snapshot schema 3 adds at least:

```text
scope_contract
accepted_requirement_ref
execution_lease
cycles
usage_records
pending_decisions
cancellation_intents
```

Migration rules:

- A legacy goal without an exact scope contract and execution lease cannot be
  made dispatchable by inference.
- Import its known state, set `topology.dispatch_frozen: true`, and add one
  `pending_reconciliation` item with reason
  `execution-lease-required`.
- Preserve existing attempts, claims, effects, reviews, and candidate
  identities; do not silently reset budgets or approvals.
- Require explicit scope and lease acceptance before any new dispatch.
- Unknown future database or snapshot versions fail closed.
- P1 must make initialization, permit reservation, usage update, cycle close,
  and decision transitions atomic SQLite operations before this skill claims
  transactional budget enforcement.

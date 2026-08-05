# Product Contracts

Load this reference before publishing an accepted requirement, preparing a
handoff, accepting a receipt, or processing execution impact.

## Invariants

- Product owns what, why, business ordering, scope, non-goals, evidence, risks,
  and explicit user acceptance.
- Product owns the versioned scope contract. Delivery may report scope impact
  but cannot widen `allowed_paths`, change `scope_kind`, or issue a new
  `scope_version`.
- `delivery-partner` mechanically selects accepted work when an exact work
  root is part of the delivery input.
- `delivery-partner` owns how, who, execution, review, verification, and
  completion.
- Delivery owns technical options, candidate identity, implementation cost,
  technical risk, validation evidence, and its technical recommendation.
  Product may append product impact and a Product recommendation but must not
  rewrite those Delivery-owned fields.
- A draft cannot mutate an accepted revision.
- Chat, memory, host state, and execution activity cannot create acceptance.
- Core contracts contain no host task identity or transport API.

## Scope Contract

Use one stable scope identity for both Product and Delivery:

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

Rules:

- `engineering_root` is a logical project identity, not a temporary checkout
  or worktree path.
- `scope_kind: engineering` requires `module_root: null` and
  `parent_scope_id: null`.
- `scope_kind: module` requires a non-null `module_root`, the parent
  engineering scope ID, and non-empty `allowed_paths`.
- `external_dependencies` grant observation and impact analysis only. They do
  not authorize mutation.
- Any change to allowed paths, logical ownership, dependency write authority,
  or side-effect boundary creates a new `scope_version`.
- A changed `scope_version` invalidates the old execution lease and every
  candidate-bound approval in the affected scope.

### Engineering Scope Example

```yaml
schema_version: 1
kind: product_scope
scope_id: search-engineering
scope_kind: engineering
engineering_root: github:example/search
module_root: null
parent_scope_id: null
allowed_paths:
  - "**"
external_dependencies: []
scope_version: sha256:engineering-v2
```

### Module Scope Example

```yaml
schema_version: 1
kind: product_scope
scope_id: billing-refunds
scope_kind: module
engineering_root: github:example/payments
module_root: billing/refunds
parent_scope_id: payments-engineering
allowed_paths:
  - billing/refunds/**
external_dependencies:
  - identity: shared/database-schema
    access: read-only
scope_version: sha256:refunds-v4
```

## Portable Artifact Identity

The accepted requirement must be a versioned portable artifact that Product
and Delivery can read through ordinary filesystem or Git access. Hash the
payload's exact raw bytes; do not normalize line endings, Unicode, or
formatting. Keep the identity envelope outside those hashed bytes.

For a repository artifact use:

```yaml
artifact:
  type: repository
  repository_id: <stable logical repository identity>
  snapshot: git:<full commit> | snapshot:<immutable ID>
  path: <exact snapshot-relative document path>
  content_digest: sha256:<SHA-256 of the document raw bytes>
  digest_basis: raw-bytes
```

When Product and Delivery cannot share a repository artifact, use this
portable inline fallback:

```yaml
artifact:
  type: portable_inline
  package_id: <stable package ID>
  package_revision: <monotonic revision>
  content_digest: sha256:<SHA-256 of the exported payload raw bytes>
  digest_basis: raw-bytes
  export_ref: <immutable retrievable object identity>
  export_owner: <owner responsible for storage and delivery>
  retention: <explicit retention or expiry>
```

A branch, Issue number, URL, chat, task, mutable path, or digest without a
resolvable immutable artifact is optional provenance only. It cannot be the
acceptance authority. Missing portable identity or retrievability leaves the
requirement Draft with Product state **Needs placement**.

## Requirement Revision

Use the same fields as `accepted_requirement`, with `kind:
requirement_revision` and `status: draft`. A Draft may record a recommendation
but must not contain an acceptance confirmation.

## Accepted Requirement

Emit syntactically valid, parseable YAML with this minimum shape:

```yaml
schema_version: 3
kind: accepted_requirement
requirement_id: PRODUCT-001
revision: 3
status: accepted
artifact:
  type: repository | portable_inline
  # Include one complete matching identity from Portable Artifact Identity.
product_scope: <product or project>
scope_ref:
  scope_id: <stable scope ID>
  scope_kind: engineering | module
  scope_version: <immutable version or digest>
  contract_digest: <digest of the exact product_scope object>
scope_contract: <complete matching product_scope object>
problem: <user or business problem>
outcome: <observable desired outcome>
business_order:
  position: <ordered backlog position>
  rationale: <value, urgency, dependency, risk, and learning rationale>
scope:
  - <included behavior or result>
non_goals:
  - <explicit exclusion>
acceptance_signals:
  - signal: <observable product or behavior signal>
    evidence: <how it will be checked>
owner_boundaries:
  - <Product, Delivery, repository, or external-owner boundary>
evidence_ceiling: <what this accepted contract does and does not prove>
constraints:
  - <business, policy, compatibility, timing, or risk constraint>
dependencies:
  - <external decision, system, or prerequisite>
evidence:
  - claim: <claim supporting the requirement>
    source: <source and freshness>
    strength: observed | reported | inferred | unknown
risks:
  - <unresolved product or delivery risk>
supersedes: <requirement@revision or null>
accepted:
  confirmed_by: user
  authority: <explicit Product acceptance authority>
  confirmed_at: <timestamp>
```

Keep the ID stable and increment the revision monotonically. `accepted` means
the exact portable artifact is approved; it does not mean selected,
implemented, verified, released, or outcome-achieved. If artifact identity or
acceptance authority is unresolved, the package remains Draft and Product
state is **Needs placement**.

## Exact Artifact Review

Review is a separate record bound to the same exact artifact identity:

```yaml
schema_version: 1
kind: accepted_requirement_review
review_id: REVIEW-001
reviewer: <independent reviewer identity>
decision: approved | changes-requested
requirement_id: PRODUCT-001
revision: 3
artifact: <complete exact artifact identity>
accepted_status: accepted
acceptance_authority: <same authority as the accepted requirement>
evidence:
  - <review evidence>
```

Any content, path, digest, revision, repository, snapshot, status, or authority
change requires a fresh review. A review of an Issue, URL, branch, Draft, or
conversation cannot be relabeled as approval of the accepted artifact.

## Handoff Envelope

Transport an immutable, self-contained accepted package without embedding
host mechanics:

```yaml
schema_version: 3
kind: accepted_requirement_handoff
handoff_id: HANDOFF-001
accepted_requirement: <complete schema 3 accepted_requirement>
review: <complete approved accepted_requirement_review>
destination:
  capability: delivery-partner
  identity: <resolved receiver identity or unresolved>
state: pending
```

An adapter may map `destination.identity` to a host address. It must not add
acceptance, rewrite content, or replace portable identity with a host task.
The embedded requirement must include the full scope contract, scope,
non-goals, acceptance signals, owner boundaries, and evidence ceiling.
Transport computes SHA-256 over the exact raw handoff document bytes and keeps
that detached `handoff_digest` beside the payload.

An `accepted_requirement` and an `accepted_requirement_handoff` are separate
YAML root documents. Their `schema_version`, `kind`, and contract fields must
be at the document root; do not wrap either one below a label such as
`accepted_requirement:` or `accepted_requirement_handoff:`.

## Handoff Receipt

Only this receipt acknowledges exact delivery:

```yaml
schema_version: 3
kind: handoff_receipt
receipt_id: RECEIPT-001
handoff_id: HANDOFF-001
handoff_digest: <SHA-256 of the exact raw handoff document bytes>
requirement_id: PRODUCT-001
revision: 3
artifact: <same complete artifact identity>
accepted_status: accepted
acceptance_authority: <same authority>
review_id: <same approved review>
scope_ref:
  scope_id: <same stable scope ID>
  scope_version: <same immutable version or digest>
  contract_digest: <same product_scope digest>
receiver:
  capability: delivery-partner
  identity: <exact receiver identity>
received_at: <timestamp>
state: acknowledged
```

A task title, shared file, Issue transition, implementation log, or
message-send success is not a receipt. Missing or mismatched handoff, artifact,
requirement, revision, authority, review, scope, digest, or receiver leaves the
handoff pending.

## Execution Impact Feedback

```yaml
schema_version: 2
kind: execution_impact_feedback
feedback_id: FEEDBACK-001
feedback_revision: 1
payload_digest: <immutable digest of this feedback revision>
legacy_feedback_ref: <schema 1 feedback ID plus artifact digest or null>
requirement_id: PRODUCT-001
accepted_revision: 3
scope_ref:
  scope_id: <exact scope ID>
  scope_version: <exact scope version>
  contract_digest: <exact product_scope digest>
baseline_ref: <immutable baseline identity>
decision:
  class: product-impacting
  state: needs-product-impact
  affected_work_items:
    - WORK-004
  unaffected_work_items:
    - WORK-005
  candidate: <commit, artifact, or null>
  summary: <what Delivery learned>
  options:
    - option_id: A
      technical_change: <bounded technical change>
      cost: <estimate and confidence>
      risks:
        - <technical risk and evidence>
      reversibility: high | medium | low
  delivery_recommendation: <option ID and technical rationale>
review:
  required: true | false
  reviewed_candidate_or_input: <immutable identity or null>
  decision: approved | rejected | blocked | not-required
  evidence:
    - <review evidence reference>
decision_required: true
```

The immutable feedback identity is:

```text
feedback_id + feedback_revision + payload_digest
```

The same `feedback_id + feedback_revision` with changed requirement, scope,
baseline, options, risk, review, or digest must be rejected without modifying
the stored revision. New evidence or a material option change requires a
monotonically greater `feedback_revision`; the prior revision remains
immutable and becomes `superseded`.

For a schema version 2 Product-impacting decision, emit exactly one fenced YAML
document. It has exactly one top-level `delivery_evidence`, exactly one
`product_impact_draft`, and exactly one `decision_basis`, in that order. Do not
split those records across fences or YAML documents. Product appends, but does
not rewrite, this decision basis:

```yaml
delivery_evidence: <the exact immutable execution_impact_feedback object>
product_impact_draft:
  requirement_id: PRODUCT-001
  base_accepted_revision: 3
  feedback_ref:
    feedback_id: FEEDBACK-001
    feedback_revision: 1
    payload_digest: <exact digest>
  status: draft
  affected_work:
    - work_id: WORK-004
      state: needs_user
  handoff_state: change-required
decision_basis:
  execution_feedback:
    feedback_id: FEEDBACK-001
    feedback_revision: 1
    payload_digest: <exact digest>
  selected_option: A | unresolved
  product_impact:
    behavior: <change or none>
    scope: <change or none>
    acceptance: <change or none>
    business_order: <change or none>
    delivery_timing: <estimate and confidence>
  product_recommendation: <option ID and product rationale>
```

The `delivery_evidence` value is a machine-interface copy, not a prose
summary: options, costs, risks, reversibility, recommendation, candidate,
review, and immutable identities must remain nested and unchanged. The Draft
uses the literal field names and shapes shown above; aliases such as
`accepted_revision`, flat feedback fields, or `affected_work_items` are not
interchangeable. It records the affected work as `needs_user` until explicit
acceptance and a new exact handoff receipt. Explanation may follow the complete
YAML document.

Product may create a Draft requirement revision from this basis. The Draft
must remain unaccepted until the user explicitly chooses an exact option for
the exact feedback identity. A Product recommendation is not acceptance.

When required technical review is `rejected` or `blocked`, Product must not
present the option as technically closed. Delivery keeps the feedback in
technical rework or blocked state.

## Execution Impact Receipt

An authorized host adapter uses the existing immutable envelope-and-receipt
transport pattern. The receipt proves exact delivery to Product; it does not
prove acceptance or resolution:

```yaml
schema_version: 1
kind: execution_impact_receipt
receipt_id: IMPACT-RECEIPT-001
feedback_id: FEEDBACK-001
feedback_revision: 1
payload_digest: <same immutable digest>
receiver:
  capability: product-partner
  identity: <exact receiver identity>
received_at: <timestamp>
state: acknowledged
```

If transport is unavailable or the Product receiver identity is unresolved,
Delivery returns the immutable feedback packet and exact
`$product-partner` route. State remains `pending`; no task may be created and
no receipt may be fabricated.

## Decision Return

For `product-impacting` decisions:

1. Product preserves Delivery and Reviewer fields.
2. Product appends product impact and one recommendation.
3. The user explicitly selects an exact option.
4. Product accepts a new requirement revision that references
   `feedback_id + feedback_revision + payload_digest + selected_option`.
5. Product emits a new immutable handoff.
6. Delivery acknowledges the exact new revision and scope with a new receipt.
7. Delivery reconciles the old affected candidate, review, and lease.
8. A scope, requirement, baseline, or effect-class change requires a new
   execution lease before affected dispatch resumes.

Product and Delivery must not ask the user separately about the same immutable
feedback revision when no evidence or option changed.

## Legacy Contract Migration

- Schema version 1 and 2 requirements, handoffs, and receipts may be retained
  as historical evidence. Their old fields keep their original meaning.
- They cannot authorize new Delivery execution as schema 3. Product must emit
  a new portable artifact, obtain explicit acceptance of its exact identity,
  obtain a fresh exact-artifact review, and issue a schema 3 handoff. Do not
  silently reinterpret a tracker source, payload digest, or old receipt as the
  new portable identity or review.
- Never infer `scope_id`, `scope_kind`, `scope_version`, or user acceptance
  from a repository path, prior task, implementation activity, or runtime
  state.
- Existing exact legacy receipts remain evidence only for their original
  handoff. They do not acknowledge a schema 3 artifact, review, or handoff.
- A schema version 1 `execution_impact_feedback` is historical observation
  only. It cannot open or resolve a Product-impacting decision because it lacks
  revision, scope, baseline, digest, option, and review identity.
- To upgrade legacy feedback, Delivery emits a new immutable schema version 2
  feedback at `feedback_revision: 1` and binds
  `legacy_feedback_ref` to the old feedback ID plus an artifact digest.
  Missing required scope, baseline, option, or review facts must remain
  unknown and request corrected Delivery evidence; Product must not infer them.
- Never edit the schema version 1 feedback in place or treat its historical ID
  as an accepted schema version 2 decision.

## Placement Record

```yaml
schema_version: 1
product_scope: <product or project>
authority: repository | tracker | external
backlog_location: <path or object ID>
requirement_location_pattern: <project-owned convention>
decision_location: <path, object ID, or null>
resolved_from:
  - <project rule, tracker policy, or project configuration>
memory_policy: pointers-only
```

Prefer an existing authoritative entry. If none exists, use
`durable-context-sync` to propose an explicitly approved artifact root. Do not
create a universal directory or use memories as a fallback requirement store.

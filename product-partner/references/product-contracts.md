# Product Contracts

Load this reference before publishing an accepted requirement, preparing a
handoff, accepting a receipt, or processing execution impact.

## Invariants

- Product owns what, why, business ordering, scope, non-goals, evidence, risks,
  and explicit user acceptance.
- `delivery-partner` mechanically selects accepted work when an exact work
  root is part of the delivery input.
- `delivery-partner` owns how, who, execution, review, verification, and
  completion.
- A draft cannot mutate an accepted revision.
- Chat, memory, host state, and execution activity cannot create acceptance.
- Core contracts contain no host task identity or transport API.

## Requirement Revision

Use the same fields as `accepted_requirement`, with `kind:
requirement_revision` and `status: draft`. A Draft may record a recommendation
but must not contain an acceptance confirmation.

## Accepted Requirement

Emit syntactically valid, parseable YAML with this minimum shape:

```yaml
schema_version: 1
kind: accepted_requirement
requirement_id: PRODUCT-001
revision: 3
status: accepted
product_scope: <product or project>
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
canonical_source:
  authority: repository | tracker | external
  location: <canonical path or object ID>
  version: <commit, document revision, updated-at, or equivalent>
supersedes: <requirement@revision or null>
accepted:
  confirmed_by: user
  confirmed_at: <timestamp>
```

Keep the ID stable and increment the revision monotonically. `accepted` means
the product baseline is approved; it does not mean selected, implemented,
verified, released, or outcome-achieved. If the canonical source is unresolved,
the package remains Draft and Product state is **Needs placement**.

## Handoff Envelope

Transport an immutable accepted package without embedding host mechanics:

```yaml
schema_version: 1
kind: accepted_requirement_handoff
handoff_id: HANDOFF-001
requirement:
  requirement_id: PRODUCT-001
  revision: 3
  canonical_source:
    location: <path or object ID>
    version: <exact version>
  payload_digest: <digest or equivalent immutable identifier>
destination:
  capability: delivery-partner
  identity: <resolved receiver identity or unresolved>
state: pending
```

An adapter may map `destination.identity` to a host address. It must not add
product acceptance or change the payload.

## Handoff Receipt

Only this receipt acknowledges exact delivery:

```yaml
schema_version: 1
kind: handoff_receipt
receipt_id: RECEIPT-001
handoff_id: HANDOFF-001
requirement_id: PRODUCT-001
revision: 3
payload_digest: <same immutable identifier>
receiver:
  capability: delivery-partner
  identity: <exact receiver identity>
received_at: <timestamp>
state: acknowledged
```

A task title, shared file, implementation log, or message-send success is not a
receipt. Missing or mismatched IDs, revision, digest, or receiver leave the
handoff pending.

## Execution Impact Feedback

```yaml
schema_version: 1
kind: execution_impact_feedback
feedback_id: FEEDBACK-001
requirement_id: PRODUCT-001
accepted_revision: 3
observed_from:
  work_items:
    - WORK-004
  candidate: <commit, artifact, or null>
summary: <what delivery learned>
impact:
  scope: none | future | unstarted | active
  behavior: <behavioral effect or none>
  acceptance: <acceptance effect or none>
  dependencies:
    - <new or changed dependency>
  cost: <estimate and confidence>
  risks:
    - <risk and evidence>
options:
  - option: <keep, revise, split, defer, or cancel>
    consequence: <product and delivery consequence>
recommendation: <delivery recommendation with rationale>
decision_required: true | false
```

Reject or request correction when feedback omits the requirement ID, accepted
revision, evidence basis, affected work, or material consequence.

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

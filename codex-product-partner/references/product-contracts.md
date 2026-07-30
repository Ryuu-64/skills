# Product Contracts

Load this reference before publishing an accepted requirement, handing it to a
Coordinator, or processing implementation-impact feedback.

## Contract Invariants

- Product owns intent, ordering, scope, non-goals, and user-confirmed
  acceptance.
- Coordinator owns implementation work items, workers, write claims, retries,
  reviews, runtime state, and completion evidence.
- A handoff identifies one immutable accepted requirement revision.
- A later draft cannot change an executing baseline.
- Memories and chat may point to the canonical product source but cannot
  replace it.
- Coordinator feedback can trigger a product decision but cannot directly
  rewrite the accepted requirement.

## Accepted Requirement Package

Use this minimum YAML-compatible shape:

```yaml
schema_version: 1
kind: accepted_requirement
requirement_id: PRODUCT-001
revision: 3
status: accepted
product_scope: <product or project>
product_goal: <durable goal>
problem: <user or business problem>
outcome: <observable desired outcome>
priority:
  position: <ordered backlog position>
  rationale: <value, urgency, dependencies, risk, and learning>
scope:
  - <included behavior or result>
non_goals:
  - <explicit exclusion>
acceptance:
  - signal: <observable signal>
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
source:
  authority: repository | tracker | external
  location: <canonical path or object ID>
  version: <commit, document revision, updated-at, or equivalent>
supersedes: <requirement@revision or null>
accepted:
  confirmed_by: user
  confirmed_at: <timestamp>
handoff:
  coordinator: <exact task identity or unresolved>
  state: pending | acknowledged | change-required
  acknowledged_revision: <revision or null>
```

Rules:

- Keep `requirement_id` stable across revisions and increment `revision`
  monotonically.
- Use `status: accepted` only after explicit user confirmation.
- Make acceptance signals behavior- or outcome-oriented. Do not substitute a
  proposed implementation.
- Identify the canonical source by exact location and version. If unresolved,
  the package is not publishable and remains **Needs placement**.
- `accepted` means the product baseline is approved. It does not mean
  implemented, verified, released, or outcome-achieved.

## Execution Impact Feedback

The Coordinator returns:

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
summary: <what implementation learned>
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
recommendation: <Coordinator recommendation with rationale>
decision_required: true | false
```

Reject or request correction when the feedback omits the requirement ID,
accepted revision, evidence basis, affected work, or material consequence.

## Change Matrix

| Change | Product action | Coordinator expectation |
| --- | --- | --- |
| Future backlog only | Reorder or draft a later revision | Current baseline unchanged |
| Unstarted accepted scope | Publish a superseding revision | Re-derive unstarted work |
| Active behavior or acceptance | Request keep/revise/cancel decision | Freeze affected new dispatch |
| Irreversible external effect | Require explicit risk decision and reconciliation evidence | Do not replay or guess |
| Cancellation | Publish cancelled/superseding product state | Stop only after Coordinator acknowledgement |

## Placement Record

Keep the resolved placement alongside the product index or accepted package
when the authoritative system supports it:

```yaml
schema_version: 1
product_scope: <product or project>
authority: repository | tracker | external
backlog_location: <path or object ID>
requirement_location_pattern: <project-owned convention>
decision_location: <path, object ID, or null>
resolved_from:
  - <AGENTS.md, README, tracker policy, or project configuration>
memory_policy: pointers-only
```

Prefer an existing authoritative entry. If the project has no suitable entry,
use `durable-context-sync` to propose an explicit project-approved artifact
root. Do not create a uniform directory across projects and do not use memories
as a fallback requirement store.

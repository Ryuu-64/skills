# Delivery Protocol

Load this reference before dispatching work, accepting a candidate, requesting
review, reintegrating onto a changed target, or completing a Delivery Run.

## Entry

Delivery starts from an existing requirement (需求说明): an Issue, a spec, a
work root, or a user statement. Bind the requirement, its scope, and one
delivery destination. A verified local candidate is not completion when the
bound destination requires a provider-side result.

## Assign Work

Bind the requirement, Writer policy, allowed execution surfaces, review
requirement, and stop condition before dispatch.

- A Researcher answers one bounded question with sources and remaining
  unknowns. Researchers are read-only and never produce the candidate.
- One work item has one Writer and one bounded write or resource scope.
- New user-visible tasks require explicit authority.

Persist an assignment before contacting its worker. After contact, record the
exact handle and effective model configuration, or record `failed` or
`unknown`. Never duplicate an assignment whose outcome is unknown. Accept
handback only from the recorded worker and handle.

Delegation, multiple Writers, cross-session recovery, and explicit audit
require durable state. If required state cannot be written, stop before
dispatch.

## Parallel Work

Parallel Writers require independent, ready work with proven non-overlapping
boundaries; otherwise serialize or replan.

Parallel outputs require one owned integration work item whose dependencies
cover every accepted contributor selected for the run. It produces the only
final candidate; contributor candidates remain immutable.

Before waiting, process returned or failed work and advance other authorized,
independent, ready work. Wait only for active work or an exact dependency,
authority, ownership, capability, state, review, or verification blocker.
Respect an explicit user pause.

## Model Selection

Choose configuration in this order: explicit user setting, project or role
default, then task complexity, risk, and failure evidence. The host adapter
maps the selected profile to an available model and reasoning configuration.

- `fast`: bounded low-risk work with decisive checks;
- `research`: bounded evidence gathering;
- `default`: normal delivery;
- `deep`: difficult diagnosis, architecture, integration, or high uncertainty;
- `review`: independent or high-risk review.

Treat pinned settings as hard constraints unless fallback is authorized.
Record requested and host-reported effective configuration separately; missing
effective metadata remains `unknown`.

## Candidate and Review

Bind every candidate to verification evidence. Explicit review requirements
take precedence. Otherwise:

- Prefer existing project review and verification evidence: PR review,
  CODEOWNERS, required checks, and protected branches. Do not write a parallel
  review record when those exist.
- Size review to risk: zero independent Reviewers only for small, reversible
  direct work with decisive deterministic verification; one independent
  Reviewer for normal risk; two for high-risk boundaries or multi-Writer
  integration.

A Reviewer is read-only, independent of contributing Writers, and reports
against one exact candidate. A candidate change invalidates its earlier review
and verification.

## Target Changes

Preserve every accepted contributor when the target base advances. Apply the
run's recorded policy:

- `rebuild-required`: create a bounded successor run and new Writer candidate;
- `mechanical-only`: allow only conflict-free, no-hand-edit replay with
  recorded content and contract equivalence; or
- `adaptive`: choose mechanical replay, semantic integration, or rework from
  dependency, conflict, equivalence, and scope evidence.

Scope or source identity drift requires renewed acceptance. Otherwise create a
distinct integration candidate on the exact target with one integration
Writer, contributor and target dependencies, equivalence limits, applicable
verification, fresh review, and a publication-base assertion. Old contributor
reviews are provenance only.

If the target advances again, preserve contributors, discard the stale derived
candidate's approval, and repeat on the new target. Immediately before
publication, require the current target to match the recorded assertion. Never
force or overwrite the target.

## Complete

Complete only when all required work is accepted, one integrated final
candidate exists when needed, that candidate is verified, every required
review passes, the publication target still matches when applicable, and no
assignment or blocking finding remains. Otherwise report the exact blocker and
one next action.

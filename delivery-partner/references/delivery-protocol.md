# Delivery Protocol

Load this reference before validating a Product handoff, delegating work,
accepting a candidate, requesting review, reintegrating onto a changed target,
or completing a Delivery Run.

## Product Handoff Gate

Accept only one self-contained schema 3 `accepted_requirement_handoff`. It
must contain either:

- a repository artifact with `repository_id`, immutable `snapshot`, exact
  `path`, `content_digest` over raw bytes, requirement ID, and revision; or
- a `portable_inline` artifact with package ID and revision, raw-byte digest,
  immutable export reference, export owner, and retention.

It must also contain accepted status and acceptance authority, the complete
scope contract and stable requirement fields, and one approved independent
review bound to the same exact artifact identity, status, and authority.

Before initializing Delivery state, re-read the repository artifact at its
immutable snapshot or retrieve the exact inline bytes and recompute SHA-256.
Do not normalize line endings, Unicode, or formatting. The handoff is
self-contained; Delivery does not inherit Product conversation history.

An Issue, URL, task, branch, chat, working-tree file, or other platform-only
identity is provenance only. On missing or mismatched artifact fields, digest,
acceptance authority, scope, or review, fail closed before state creation,
worker contact, dispatch, or candidate mutation. Request a corrected portable
artifact, explicit acceptance of that exact identity, fresh review, and a new
handoff; never reconstruct Product truth from the platform view.

## Delivery Destination

Bind one exact delivery destination from the accepted entry, project rules,
and applicable provider guidance. A verified local candidate is not completion
when the bound destination requires a provider-side result. Complete only after
the exact destination is reached and evidenced.

## Assign Work

Bind the accepted scope, Writer policy, allowed execution surfaces, worker
limit, review requirement, and stop condition before dispatch.

- A Researcher answers one bounded question with sources and remaining
  unknowns. Researchers are read-only and never produce the candidate.
- One work item has one Writer and one bounded write or resource scope.
- The current conversation may write only when Writer policy permits it.
- New user-visible tasks require explicit authority.
- If one allowed surface is unavailable, try another allowed and capable
  surface. The worker limit applies regardless of surface.

Persist an assignment before contacting its worker. After contact, record the
exact handle and effective model configuration, or record `failed` or `unknown`.
Never duplicate an assignment whose outcome is unknown. Accept handback only
from the recorded worker and handle.

Delegation, multiple Writers, cross-session recovery, and explicit audit require
durable state. If required state cannot be written, stop before dispatch.

## Parallel Work

Use the smallest sufficient topology. Parallel Writers require independent,
ready work with proven non-overlapping boundaries. Otherwise serialize or
replan. Capacity alone is not a reason to fan out.

Parallel outputs require one owned integration work item whose dependencies
cover every accepted contributor selected for the run. It produces the only
final candidate; contributor candidates remain immutable.

Before waiting, process returned or failed work and advance other authorized,
independent, ready work. Wait only for active work or an exact dependency,
authority, ownership, capability, state, review, verification, or worker-limit
blocker. Respect an explicit user pause.

## Model Selection

Choose configuration in this order: explicit user setting, project or role
default, then task complexity, risk, and failure evidence. The host adapter maps
the selected profile to an available model and reasoning configuration.

- `fast`: bounded low-risk work with decisive checks;
- `research`: bounded evidence gathering;
- `default`: normal delivery;
- `deep`: difficult diagnosis, architecture, integration, or high uncertainty;
- `review`: independent or high-risk review.

Treat pinned settings as hard constraints unless fallback is authorized.
Record requested and host-reported effective configuration separately; missing
effective metadata remains `unknown`.

## Candidate and Review

Bind every candidate to an immutable identity and verification evidence.
Explicit review requirements take precedence. Otherwise use:

- zero independent Reviewers only for small, reversible direct work with
  decisive deterministic verification;
- one independent Reviewer for normal risk; and
- two for high-risk boundaries or multi-Writer integration.

A Reviewer is read-only, independent of contributing Writers, and reports
against one exact candidate. A candidate change invalidates its earlier review
and verification. Accept work only after the current candidate passes its
required verification and review.

## Target Changes

Preserve every accepted contributor when the target base advances. Apply the
run's recorded policy:

- `rebuild-required`: create a bounded successor run and new Writer candidate;
- `mechanical-only`: allow only conflict-free, no-hand-edit replay with recorded
  content and contract equivalence; or
- `adaptive`: choose mechanical replay, semantic integration, or rework from
  dependency, conflict, equivalence, and scope evidence.

Scope or source identity drift requires renewed Product acceptance. Otherwise
create a distinct integration candidate on the exact target with one integration
Writer, contributor and target dependencies, equivalence limits, applicable
verification, fresh review, and a publication-base assertion. Old contributor
reviews are provenance only.

If the target advances again, preserve contributors, discard the stale derived
candidate's approval, and repeat on the new target. Immediately before
publication, require the current target to match the recorded assertion. Never
force or overwrite the target.

## Complete

Complete only when all required work is accepted, one integrated final candidate
exists when needed, that candidate is verified, every required review passes,
the publication target still matches when applicable, and no assignment or
blocking finding remains. Otherwise report the exact blocker and one next
action.

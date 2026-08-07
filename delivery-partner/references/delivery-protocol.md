# Delivery Protocol

Load this reference before dispatching work, accepting a candidate, requesting
review, reintegrating onto a changed target, or completing a Delivery Run.

## Entry

Delivery starts from an existing requirement statement: an Issue, a spec, a
work root, or a user statement. A verified local result is not completion when
the destination requires a provider-side result.

## Assign Work

Before dispatch, bind the requirement, Writer policy, allowed execution
surfaces, review requirement, and stop condition.

- A Researcher answers one bounded question with sources and remaining
  unknowns.
- One work item has one Writer and one bounded write/resource scope.
- New user-visible tasks require explicit authority.

Record the assignment before contacting the worker. After contact, record the
exact handle and the effective model configuration, or record `failed`/`unknown`.
Never duplicate an assignment whose outcome is unknown. Accept handback only
from the recorded worker and handle.

Durable state is required only for cross-session recovery, explicit audit,
or work that must survive context compaction. Within one continuous session,
the coordinator tracks assignments in its own context. If durable state is
required and cannot be written, stop before dispatch.

## State Records

When durable state is required, use one exact root; the coordinator is the
only writer, and Writer, Researcher, and Reviewer only return handbacks:

- `RUN.md`: run identity and entry, coordinator, Writer policy, new-task
  authority, required review count, reintegration policy, and delivery
  destination. A lone legacy `GOAL.md` is read-only; if `RUN.md` and `GOAL.md`
  coexist, stop; rebuild writes a new v2 run pointing to the legacy run.
- `research/RES-NNN.md`: one Researcher, one bounded question; accepted
  findings are immutable.
- `work/W-NNN.md`: one Writer, bounded scope, exact assignment and handle,
  candidate and verification evidence; unknown dispatch outcome freezes the
  item, and accepted candidates are immutable.
- `reviews/<work>/<candidate>/R-NNN.md`: one read-only Reviewer per candidate,
  `approved` or `changes-requested` with evidence; candidate changes use a new
  directory, records are immutable, and zero required reviews create none.
- `COMPLETE.md`: written last, binds the final candidate, required reviews,
  verification, and delivery-destination evidence; stale when any referenced
  record or identity no longer matches.

## Parallel Work

Parallel Writers need independent, ready work with proven non-overlapping
boundaries; otherwise serialize or replan.

Parallel outputs need one owned integration work item whose dependencies cover
every accepted contributor selected for the run. It produces the only final
candidate; contributor candidates stay immutable.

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

Unless fallback is authorized, treat pinned settings as hard constraints.
Record the requested and host-reported effective configurations separately;
missing effective metadata stays `unknown`.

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

A Reviewer reports against exactly one candidate. A candidate change
invalidates its earlier review and verification.

If a work item's write-review loop reaches 3 rounds without approval, treat it
as failed: stop reworking and confirm the next step with the user. A Researcher
detour back to the Writer does not reset the count.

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

Complete only when all required work is accepted, an integrated final candidate
exists when needed, that candidate is verified, every required review passes,
the publication target still matches when applicable, and no assignment or
blocking finding remains. Otherwise report the exact blocker and one next
action.

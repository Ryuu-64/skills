# Delivery Protocol

Load this reference before assigning work, accepting a candidate, requesting
review, or completing a Delivery Run.

## Delivery Run Contract

When durable state is required, one run records:

- exact run identity and accepted upstream entry or objective;
- optional exact work root;
- coordinator identity;
- Writer policy: `forbidden`, `explicit-transfer-only`, or `direct-eligible`;
- allowed execution surfaces, whether new user-visible tasks may be created,
  and a total/active worker budget;
- model policy: user-pinned fields, permitted adaptive fields, and fallback
  authority;
- required independent review count, including zero when eligible;
- stop condition.

The coordinator may plan and dispatch without becoming a Writer. When the
coordinator is assigned as Writer:

- `forbidden` rejects the assignment;
- `explicit-transfer-only` requires a user-authorized transfer recorded with
  the assignment; and
- `direct-eligible` permits the assignment without an extra transfer.

Ordinary continuation language never changes the stored policy.

Delivery activation, delegation, recovery, and rebuild do not authorize
creating, replacing, pausing, resuming, or clearing a host Goal. An existing
Codex Goal remains an upstream entry; the Delivery Run may reference it but
does not own its lifecycle.

## Research

A Researcher answers one bounded unknown with source-backed evidence.
Researchers are optional and read-only: they may inspect authorized sources
and the candidate workspace, but they never change the candidate or Delivery
state. If the requested output is itself a deliverable, assign it to a Writer
instead.

Before contacting a Researcher, bind its exact question and source boundary.
When a resolvable, content-fixed research contract already defines the fixed
role, handback, and no-mutation boundaries, reference it and record only the
current question, source boundary, and differences. Otherwise record those
fixed boundaries in full once. Several Researchers may investigate different
questions or independently check the same high-risk fact.

Accept a research handback only from the recorded Researcher and handle. It
must separate sources, findings, and remaining unknowns. Missing,
contradictory, or unresolvable evidence remains `unknown`; it cannot silently
become a Product decision, accepted scope, candidate, review, or verification.
An accepted research record is immutable and may be cited by work items.

## Work and Parallelism

Choose the smallest sufficient topology before dispatching Writers:

- `direct`: when a small related change can be safely finished and verified in
  the current conversation, do it there;
- `single-worker`: assign one bounded Writer when isolation, fresh context,
  or a recoverable worker handle is useful; and
- `multi-worker`: use only for independently bounded work items with
  non-overlapping paths or resources, followed by an owned integration item.

Delegate only when work is genuinely independent, needs isolated context, or
can safely run in parallel. Choose a permitted surface per Researcher, Writer,
or Reviewer: current
conversation, current-session subagent, exact existing user-visible task, or
explicitly authorized new user-visible task. Do not create a user-visible task
without explicit authority. Do not fan out merely because capacity is idle.
Confirm that the exact surface exposes the required tools and requested model
override before dispatch; otherwise choose another permitted surface or stop.
Delegated or multi-Writer work must not proceed until its required durable
state exists. If it cannot be written now, report that state as a prerequisite
rather than as absent or optional.

Each work item has one identity, scope or repository-relative allowed paths,
dependencies, accepted research inputs, one current Writer, one assignment
identity, one exact host handle, requested/effective model configuration,
status, and candidate.

Multiple Writers are allowed when all active work items have explicit,
non-overlapping boundaries. Treat missing boundaries as overlapping. One
Writer owns each work item at a time.

Do not build a general claims graph. The coordinator explicitly creates the
small set of work items needed for the current run. If two items begin to
overlap, serialize or re-plan them. Overlap bars concurrent Writers; it does
not by itself bar delegation. Within the bound accepted scope, overlapping
accepted inputs with compatible boundaries and an explicit dependency order
form a single-Writer sequence. Derive and dispatch only its ready head. After
that work item is accepted, derive an eligible successor as a new work item,
bind its dependency to the predecessor's accepted immutable candidate, and
assign it to the same Writer. Each item keeps its own identity, assignment,
candidate, and review evidence. Unknown acceptance, ordering, or compatibility
blocks the sequence until it is resolved or re-planned.

Before waiting only for an active worker's handback, first process every
handed-back record through candidate acceptance or review, route every
changes-requested record to its recorded Writer for a new candidate, and
reconcile or replan every failed assignment. Do not use any of those records
as a reason to wait. Then derive a dispatch class for each record whose Status
is `planned`, `started`, or `unknown`, and persist it in that record's existing
`Next action` field:

- `active` requires `Status: started`, a matching exact host handle, and
  `Next action: await-handback:<assignment @ handle>`;
- `ready` requires `Status: planned`, a current accepted scope and source-task
  digest when applicable, satisfied accepted-candidate dependencies, recorded
  Writer authorization, assignment, execution surface, model/tool capability,
  non-overlap with active Writers, an available active-worker slot, and any
  required future final-integration Writer; persist
  `Next action: dispatch:<assignment>`; and
- `blocked` covers a planned, started, or unknown dispatch whose active or
  ready predicate is not satisfied; persist
  `Next action: wait:<exact dependency, boundary, authority, state,
  capability, integration-ownership, or capacity blocker>`.

`ready`, `active`, and `blocked` are derived scheduling classes, not additional
Work Status values. Accepted work is terminal; failed, handed-back, and
changes-requested work remains outside dispatch classification while its
required processing above occurs. A valid new assignment re-enters
classification at `Status: planned`. Dispatch a `ready` item using the smallest
sufficient topology. Wait only when every dispatch-pending item is `active` or
`blocked` with its exact reason persisted.

This readiness scan applies only to coordinator-chosen waiting. An explicit
user instruction to pause or forbid new dispatch is an authority blocker.
Persist it as `Next action: wait:<user pause or no-new-dispatch instruction>`
for each affected record, and do not reinterpret it as permission to dispatch.

Parallel results do not become the final candidate automatically. Create an
integration work item, give it one Writer, make it depend on the contributing
items, and hand back one integrated candidate.

Define at most one current final-candidate work item. Create it only after all
earlier work is accepted, and require its dependency closure to cover every
earlier work item. Do not add Product work after a final item exists. The only
replacement allowed without re-scoping is a new derived integration item when
the exact target advances before publication; keep the old derived item as
stale provenance and preserve every accepted contributor. Any other added work
stops and reframes rather than building a general continuation engine.

## Target-Base Advance and Reintegration

An accepted contributor candidate is immutable even when the intended target
base advances. Its existing reviews remain evidence about that contributor,
but never approve a candidate derived from a new target base. Do not amend,
rebase, manually resolve conflicts in, or reassign the accepted contributor
to make it current.

Begin every pre-execution reintegration response with the immutable contributor
work item and C, B, exact T, affected and dependency/contract paths, risk class,
selected mode, and the evidence that selected it. A `mechanical` or `semantic`
decision also records the separate integration Writer, planned I with C and T
as explicit dependencies, equivalence evidence and limits, complete applicable
verification and complete fresh review bound to I, and publication base
assertion T. A strict rebuild or `rework` decision instead records the bounded
successor run, its new Writer candidate, and verification and review bound to
that new candidate; it does not invent I or an integration Writer.

The run's reintegration policy decides the permitted response:

- `rebuild-required` is strict. Stop and create a new bounded run for a new
  Writer candidate even when a mechanical replay appears possible. A legacy
  record that omits the policy retains this default.
- `mechanical-only` permits a derived candidate only when the replay is
  conflict-free, uses no hand edits, and recorded evidence establishes content
  and contract equivalence. Otherwise stop under the recorded policy.
- `adaptive` is the recommended policy. It chooses `mechanical`, `semantic`,
  or `rework` using the decision order below.

Read a legacy `evidence-gated` value as an exact alias of `mechanical-only`.
Do not rewrite the legacy record or silently grant it adaptive semantic
integration. An explicit `rebuild-required` value remains strict.

For `adaptive`, first compare the accepted scope identity/content and any
source-task or source digest. Drift in any of them stops reintegration and
requires re-scoping plus a new bounded run. Delivery does not change Product
scope; only a separately accepted Product Partner handoff may do so. Otherwise:

1. Choose `mechanical` only for a conflict-free replay with no hand edits and
   recorded equivalence evidence. Path non-overlap and patch-id may support
   that evidence, but neither proves semantic safety by itself.
2. Choose `semantic` when dependency or contract paths changed, a conflict or
   manual adaptation exists, or mechanical equivalence is not established but
   an integration Writer can preserve the accepted behavior within the exact
   allowed paths and scope. The Writer adapts a derived working copy and
   produces I; it never amends, rebases, or rewrites C.
3. Choose `rework` only when evidence shows the accepted behavior cannot be
   integrated within those boundaries. Base drift or high risk alone never
   chooses rework.

The derived integration item has one explicitly assigned integration Writer.
It depends on the accepted contributor candidate C and exact target T, records
the chosen reintegration mode, and produces a distinct derived candidate I.
It never amends, rebases, reassigns, or replaces C. Before dispatch, record:

1. original base B, accepted contributor candidate C, and exact target T;
2. affected paths and dependency/contract paths;
3. risk class and reintegration mode;
4. equivalence evidence, including its limits;
5. the expected derived candidate I and verification bound to I's exact SHA;
   and
6. a publication base assertion that must still equal T immediately before
   publication.

High-risk work, including database schema or migration changes,
authentication or authorization, concurrency or consistency logic,
financial/ledger/payment behavior, shared runtime configuration, destructive
operations, and unknown dependencies, keeps its complete risk-relevant
verification and complete fresh independent review requirement. High risk
does not make accepted C disposable and does not require a from-zero rewrite
merely because T advanced.

The derived candidate I is a new final candidate. Verify I's exact identity and
obtain the run's full independent review requirement against I. The old
contributor reviews may be cited as provenance only; no old approval can be
copied, relabeled, or counted for I.

If the target advances from T to T2 before publication, I and its verification,
reviews, and publication assertion are stale. Preserve C, keep I as provenance,
create replacement derived candidate I2 on exact T2, record that I2 supersedes
I, and repeat reintegration, verification, and fresh review only for I2. The
current final integration is the accepted final item that no later accepted
final item supersedes. Do not send the original Writer back through the
accepted contributor item merely because the target advanced.

Immediately before publication, compare the current exact target with the
recorded publication base assertion. A mismatch fails closed: do not force,
overwrite, or publish. Return to reintegration against the new exact target.

Every pre-execution rebuild or rework decision must state both scope boundaries
explicitly: reuse the accepted Product scope without a new Product Partner
handoff, and allow only a separately accepted Product Partner handoff to
change it. Creating a successor run is a Delivery mechanic. It does not create
or replace a host Goal and does not accept, expand, or replace Product scope.

## Dispatch Boundary

Persist a research or work assignment before contacting its Researcher or
Writer. The assignment begins in `planned` state.

After the host call, record one outcome:

- `started`: exact handle and effective model configuration;
- `failed`: no worker owns the item; a new assignment may be made; or
- `unknown`: freeze that item until the outcome is reconciled.

Repeating the same acknowledgement is idempotent. A different handle for an
already started assignment is rejected.

## Model Selection

Choose one profile per research assignment, work assignment, or review:

1. explicit user configuration;
2. project or durable role default;
3. task complexity, risk, and failure evidence;
4. host adapter mapping.

Treat a user-pinned model or reasoning field as a hard constraint unless its
fallback is explicitly authorized. For adaptive fields, prefer the lowest-cost
supported configuration that meets the item’s ambiguity, risk, tool,
verification, context, and latency needs. If the chosen surface cannot apply
an override, inherit its default and record that the coordinator did not
choose the effective configuration.

Use `fast` only for bounded low-risk work with decisive deterministic checks.
Use `research` for bounded evidence gathering. Use `default` for normal
delivery. Use `deep` for architecture, difficult diagnosis, integration, or
high uncertainty. Use `review` for independent review and high-risk
completion judgment.

The core records requested profile/configuration and the effective
configuration returned by the host. Requested configuration is not evidence
that the host honored it.

## Handback and Review

Accept handback only when run, work item, assignment, Writer, and host handle
match durable state. Record an immutable candidate as `git:<full-oid>` or
`sha256:<64-hex-digest>` plus verification evidence. Reject branch names,
tags, shortened OIDs, paths, and other mutable aliases.

An explicit user or project review requirement takes precedence. Otherwise:

- use zero independent Reviewers only for small, reversible, single-session
  direct work with decisive deterministic verification;
- use one Reviewer for normal risk; and
- use two for security or privacy boundaries, database schema or data
  migration, public API or protocol, concurrency or consistency, financial
  behavior, destructive operations, shared runtime configuration, unknown
  dependencies, or multi-Writer integration.

Zero-review work must have none of the two-review conditions. Each Reviewer:

- is distinct from every Writer whose work contributes to the candidate;
- is read-only for the reviewed candidate;
- records requested/effective model configuration;
- returns `approved` or `changes-requested`; and
- names the exact candidate identity.

Several Reviewers may inspect the same candidate. Accept at most one record
per Reviewer for that candidate. A new candidate automatically makes all
decisions on the previous candidate stale.

A work item becomes accepted only when its current candidate has the required
number of independent approvals and no current `changes-requested` decision.
Accepted work and its review set are immutable in the minimal protocol. If an
accepted contributor must change, stop and create a new bounded run instead
of reusing an already reviewed integration candidate.

## Completion

Complete only when:

- every research record cited by work or completion is accepted;
- every required work item is accepted;
- no assignment is planned, started, unknown, or awaiting changes;
- one accepted integration item identifies the final candidate when the run
  used multiple Writer outputs;
- verification evidence is recorded for the final candidate;
- the final candidate satisfies the run's review requirement; and
- when reintegration was used, the current exact target equals the final
  candidate's publication base assertion; and
- when durable state is required, the supplied completion candidate exactly
  matches it.

Otherwise return the exact blocking work item or missing evidence as the next
action.

## Final Report

For successful work report only the result, key changes, verification, and
remaining risks by default. For unfinished work report the blocker, evidence,
and one next action. Include unchanged scope, personnel, model configuration,
host handles, internal state paths, research process, or empty fields only
when they affect the result, recovery or audit needs them, or the user asks.
Do not add boundary or next-action fields to a successful report unless the
user asks or they affect the result.

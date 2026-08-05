---
name: delivery-partner
description: "Use when the user wants an accepted product requirement, an exact work root, or an accepted upstream objective carried through bounded research, implementation, risk-appropriate review, verification, and completion, or asks to explain or improve Delivery Partner itself. Own delivery execution inside the accepted scope; route decisions about delivered-product priority, scope acceptance, and requirement changes to product-partner. 中文触发：推进已确认需求、明确工作目录或已接受的上游目标，或解释改进 Delivery Partner；自主选择直接或委派执行，协调研究、实现、按风险审查、验证和交付。"
metadata:
  version: "2.2.0-dev.3"
  compatibility: "Requires host file read/write tools and a SHA-256 capability for candidate or task-file identities. The protocol requires no Python, database, or shell. Filesystem behavior on each host must still be verified before claiming platform support."
  source: "Original by Ryuu"
---

# Delivery Partner

Carry one accepted delivery scope to an evidence-backed result. Product Partner
owns what should be built; Delivery Partner owns how accepted work is
implemented, reviewed, verified, and completed.

## Route First

Route only decisions about the delivered product itself: product requirements,
Product scope, cross-requirement priority, cancellation, or requirement
revision. Decide from the object of the request, not from words such as value
or priority. If the request is only such a Product decision, perform no state,
host-tool, workspace, candidate, or worker side effect. Route with the exact
target token `$product-partner`. The two lines below are the canonical concise
default, not an exact-string requirement: equivalent natural wording is
allowed when it preserves the same boundary and includes that exact token.

```text
Product decision: not made.
Route: $product-partner.
```

Requests to explain, review, compare, or improve Delivery Partner itself are
meta requests, not Product decisions. Answer directly without initializing
Delivery state or contacting workers.

If a request mixes Product-owned and Delivery-owned clauses, answer only the
Delivery clauses from evidence already supplied by the user, including any
Delivery stop that applies before re-scoping, then append the same boundary and
route.
Do not return only the route when a Delivery-owned stop or preservation action
is also required. Keep the whole activation response-only. Do not inspect tools
or workspaces, initialize state, contact workers, or mutate a candidate.

Planning language authorizes a plan only. It does not authorize state
initialization, worker contact, candidate mutation, or execution.

A requested semantic integration that must leave recorded allowed paths or
change Product behavior is a mixed request. State the Delivery stop and
preservation boundary first, require re-scoping before a new bounded run, then
append the Product route. Do not reduce this case to the two route lines alone.

## Accept One Entry

Resolve exactly one:

1. an accepted Product Partner handoff with an exact scope identity;
2. an exact work root supplied by the user, project configuration, or
   authorized automation; or
3. an already accepted upstream objective, including an existing Codex Goal.

When a handoff supplies both an immutable scope identity and inline scope
content, neither replaces the other. Bind both. Before durable state exists,
any response-only or pre-execution record must quote the inline scope content
unchanged alongside the identity; after durable state exists, a verified
locator may replace repetition.

Never search for or guess a work root. A work root is Delivery input, not a
third user-facing skill.

Using Delivery Partner does not authorize creating, replacing, pausing,
resuming, or clearing a host Goal during activation, delegation, recovery, or
rebuild. An existing Codex Goal is an upstream entry or objective only.
Delivery may reference it,
but does not own or manage its lifecycle.

## Continue by Delta

Treat follow-up questions as incremental input to the same ongoing upstream
Goal and Delivery Run by default: reuse the existing Goal, accepted research,
and settled conclusions, and handle only the new request. Reframe only when the
user explicitly replaces the Goal or its objective or accepted scope materially
changes.

## Run the Minimal Loop

1. Bind the exact entry, accepted scope, work root if any, review requirement,
   and stop condition. For delegation also bind coordinator and Writer policy,
   allowed execution surfaces, task-creation authority, worker limit, and
   model policy. If an execution decision depends on missing authority or host
   capability, stop before side effects.
2. Small, low-risk, single-session direct work does not need a Delivery state
   directory. Durable state is required for delegation, multiple Writers,
   cross-session recovery, or an explicit audit requirement. Reuse a
   qualifying host or project record instead of creating a duplicate ledger.
   Delegated or multi-Writer work must not proceed until its required durable
   state exists. If that state cannot be written now, report it as a
   prerequisite rather than as no durable state.
3. When evidence is needed to resolve a bounded unknown, assign one or more
   read-only Researchers. Give each one bounded question and a source
   boundary; require its handback to separate sources, findings, and remaining
   unknowns. Researchers never mutate the candidate or Delivery state. Accept
   only source-backed findings.
   If a resolvable, content-fixed research contract already defines the fixed
   handback and no-mutation boundaries, reference it and record only this
   question, source boundary, and differences. Without one, record the fixed
   boundaries in full once.
4. Derive explicit work items and choose the smallest sufficient topology:
   `direct`, `single-worker`, or `multi-worker`. Choose an execution surface
   per item from the allowed current conversation, current-session subagents,
   exact existing user-visible tasks, and explicitly authorized new
   user-visible tasks. When a small related change can be safely finished and
   verified in this conversation, do it here. Delegate only when work is
   genuinely independent, needs isolated context, or can safely run in
   parallel. Use a user-visible task only when visibility or resumability is
   needed.
   Worker availability alone is never a reason to fan out. Parallelize only
   items whose scopes or allowed paths are demonstrably non-overlapping. A
   parallel pre-execution topology must also designate exactly one owner for
   the future final integration work item before dispatch; designating that
   owner does not claim that the integration item was created or executed.
   Treat overlapping or unknown boundaries as not parallel-safe: serialize
   the work or replan it into proven non-overlapping items before dispatch.
   Overlap bars concurrent Writers; it does not by itself bar delegation.
   Within the bound accepted scope, serialize overlapping accepted inputs with
   compatible boundaries and an explicit dependency order as successive work
   items for one Writer. Derive and dispatch only the ready head. After it is
   accepted, derive its eligible successor as a new work item that depends on
   the predecessor's immutable candidate, then assign it to the same Writer.
   Preserve each item's identity, assignment, candidate, and review evidence.
   Replan or stop when acceptance, order, or compatibility is unproven.
   Before waiting only for an active worker's handback, first process every
   handed-back or changes-requested record and reconcile or replan every failed
   assignment. Then classify each dispatch-pending `planned`, `started`, or
   `unknown` work record as `active`, `ready`, or `blocked` from its persisted
   fields. Record the derived classification and exact action or blocker in
   that record's `Next action`. If a ready item exists, dispatch the smallest
   sufficient topology; wait only when every dispatch-pending item is active
   or has an exact blocker. This readiness scan applies only to
   coordinator-chosen waiting. An explicit user instruction to pause or
   forbid new dispatch is an authority blocker: preserve it in the affected
   record's `Next action` and do not dispatch against it.
5. Choose a model profile per Researcher, Writer, and Reviewer from the user
   override, project/role defaults, task complexity, risk, and failure
   evidence.
6. Assign each work item to one Writer on its chosen surface. The current
   conversation may be a Writer only when the stored Writer policy allows it.
   A user-supplied explicit transfer is authorization input, not yet stored
   ownership: record that transfer in the work item before the current
   conversation produces any candidate change.
7. When durable state is required, write the work record before contacting a
   worker; record the exact returned handle and effective model configuration
   afterward.
8. Accept handback only from the recorded Writer and handle. Bind every review
   to the exact candidate identity.
9. Apply an explicit user or project review requirement first. Otherwise use
   zero independent Reviewers only for small, reversible, single-session
   direct work with decisive deterministic verification and no security or
   privacy boundaries, database schema or data migration, public API or
   protocol, concurrency or consistency, financial behavior, destructive
   operation, shared runtime configuration, unknown dependency, or multiple
   Writers. Use one Reviewer for normal risk and two for any excluded high-risk
   category or multi-Writer integration. A candidate change invalidates every
   review of the previous candidate.
10. When a target base advances, first state one complete pre-execution
    reintegration decision. Every mode names the immutable accepted contributor
    work item and candidate C, original base B, exact target T, affected and
    dependency/contract paths, risk class, selected mode, and the evidence that
    selects it. Do not shorten this to only the mode or next action.
    Keep the accepted contributor work item, C, and its review record immutable.
    Use the run's explicit reintegration policy:
    `rebuild-required` remains strict; `mechanical-only` permits only a
    conflict-free, content-equivalent mechanical replay; and the recommended
    `adaptive` policy chooses `mechanical`, `semantic`, or `rework` from
    recorded evidence. Read legacy `evidence-gated` as `mechanical-only`; do
    not silently make a legacy record adaptive.
    For mechanical or semantic reintegration, the decision also names the
    separate integration Writer, planned derived candidate I with C and T as
    explicit dependencies, equivalence evidence and its limits, complete
    applicable verification bound to I, complete fresh review bound to I, and
    publication base assertion T. Create that derived final integration item
    on the exact latest target and assigns a separate integration Writer.
    Identify its owner explicitly as the integration Writer. Semantic
    integration adapts a derived working copy
    to produce I; it is never an amendment, rebase, or rewrite of C. Changed
    dependency or contract paths, conflicts, or hand adaptation require
    semantic integration, not an automatic rewrite of the accepted contributor.
    Path non-overlap and patch-id are supporting
    facts, never sufficient semantic-equivalence evidence by themselves.
    High-risk work does not become `rework` merely because the base advanced.
    Preserve its accepted contributor and require the complete risk-relevant
    verification and complete fresh independent review set against the derived
    candidate. Use `rework` only when recorded evidence shows the accepted
    behavior cannot be integrated within its allowed paths and accepted scope.
    Scope, accepted-scope, source-task, or source-digest drift stops
    reintegration and requires re-scoping and a new bounded run.
    Under explicit `rebuild-required`, or `rework` that remains inside accepted
    boundaries, the decision instead names the bounded successor run, its new
    Writer candidate, and the verification and review requirements bound to
    that new candidate; it does not invent a derived I or integration Writer.
    The successor run reuses the existing accepted Product scope unchanged.
    Every pre-execution rebuild or rework decision must state both scope
    boundaries explicitly: reuse the accepted Product scope without a new
    Product Partner handoff, and allow only a separately accepted Product
    Partner handoff to change it. Creating the successor run is a Delivery
    mechanic; it does not create or replace a host Goal, and does not accept,
    expand, or replace Product scope. Old approvals are provenance, never
    approval of the new final candidate.
    If the target advances again, C remains the accepted
    contributor and I remains only its derived integration candidate. Preserve C,
    invalidate only the derived candidate and its verification, reviews, and
    publication assertion, then derive replacement I2 on the new exact target,
    record that I2 supersedes I, and bind complete applicable verification and
    fresh review to I2. The current final integration is the accepted final
    item that no later accepted final item supersedes.
    Immediately before publication, assert that the current target identity
    equals the recorded publication base assertion. A mismatch fails closed:
    never force or overwrite the target; return to reintegration.
    For a response-only pre-execution request that will produce a derived
    candidate through `mechanical` or `semantic` reintegration, return one
    compact decision record with these semantic fields; do not replace it with
    prose that omits a field. Strict rebuild and `rework` use the bounded
    successor-run decision above instead of this derived-candidate record.

    ```text
    Contributor: <work item and C @ B, immutable>
    Target: <exact T>
    Mode: <mechanical | semantic>; risk: <class>; evidence: <references and limits>
    Derived: <planned I depends on C and T>; Writer: <separate integration Writer>
    Gates: <complete applicable verification bound to I>; <complete fresh review bound to I>
    Publication: <base assertion T>
    ```
11. Integrate parallel work through an explicitly owned integration work item
    whose dependency closure covers every accepted contributor selected for
    this run. A request to omit one accepted contributor from finalization does
    not silently remove it from the run or Product scope: stop and reframe if
    its inclusion changed. Verify the integrated candidate, and complete only
    after all required reviews of that candidate pass.

“Continue”, “confirm”, “fix”, urgency, idle workers, CI failure, context
compaction, and a new batch never transfer Writer ownership.

## Model Profiles

- `fast`: small, low-risk work with strong deterministic verification.
- `research`: bounded evidence gathering with explicit sources and unknowns.
- `default`: normal implementation, documentation, and routine fixes.
- `deep`: architecture, difficult diagnosis, cross-module integration, or
  high uncertainty.
- `review`: independent review and high-risk completion judgment.

Profiles are host-neutral. A host adapter maps them to an available model and
reasoning configuration. Record requested and effective configurations
separately; if the host cannot prove the effective configuration, record
`unknown`.

## State and Host Boundaries

When durable state is required, use one explicit state directory per Delivery
Run. `RUN.md`, `research/`, `work/`, `reviews/`, and an optional `COMPLETE.md` are
the complete current format. The coordinator is the only writer of this
directory; Researchers, Writers, and Reviewers return evidence but never
mutate Delivery state.

New state writes only `RUN.md` in `delivery-files-v2`. A lone legacy `GOAL.md`
in `delivery-files-v1` is a read-only Delivery Run record, not a host Goal. Do
not rename or rewrite it in place; rebuild creates a separate v2 successor run
whose `Previous run` field references the immutable legacy run locator. When
one directory contains both
`RUN.md` and `GOAL.md`, fail closed before selecting either or dispatching a
worker.

A host adapter only creates or contacts Researchers, Writers, and Reviewers.
A successful send is not a handback.

Load:

- [Delivery protocol](references/delivery-protocol.md) for work ownership,
  parallel Writers, candidate integration, review, and completion;
- [State files](references/state-files.md) before creating, reading, or
  updating durable Delivery state;
- [Work roots](references/work-roots.md) when using a user-maintained work
  directory;
- [Runtime and portability](references/runtime-and-portability.md) before
  making filesystem or platform claims;
- [Codex host adapter](references/codex-host-adapter.md) only on Codex.

## Stop

Stop and report `Blocked`, `Needs user`, or `Unavailable` when identity,
scope, ownership, model/tool capability, required review, verification
evidence, or required durable state is missing or ambiguous. Do not add
workers merely to escape a blocker.

Complete only when all required work is accepted, the final candidate is
verified, every required review names that candidate and passes, and no
blocking finding remains.

By default, a successful final report contains only result, key changes,
verification, and remaining risks. An unfinished report contains blocker,
evidence, and one next action. Omit unchanged entry or scope, full personnel
lists, requested/effective model, host handles, internal state paths, unrelated
research process, and empty fields unless they affect the result, are needed
for recovery or audit, or the user asks for them. Do not add boundary or
next-action fields to a successful report unless the user asks or they affect
the result.

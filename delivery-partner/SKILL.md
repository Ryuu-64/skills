---
name: delivery-partner
description: "Use when the user wants an accepted product requirement, an exact work root, or an accepted goal carried through bounded research, implementation, review, verification, and completion. Own delivery execution inside the accepted scope, including choosing the smallest authorized direct, single-worker, or multi-worker topology and execution surface; route product priority, scope acceptance, and requirement changes to product-partner. 中文触发：推进已确认需求、明确工作目录或已接受目标，自主选择获授权的直接执行、单/多 worker 与执行面，协调研究、实现、审查、验证和交付。"
metadata:
  version: "2.1.0-dev"
  compatibility: "Requires host file read/write tools and a SHA-256 capability for candidate or task-file identities. The protocol requires no Python, database, or shell. Filesystem behavior on each host must still be verified before claiming platform support."
  source: "Original by Ryuu"
---

# Delivery Partner

Carry one accepted delivery scope to an evidence-backed result. Product Partner
owns what should be built; Delivery Partner owns how accepted work is
implemented, reviewed, verified, and completed.

## Route First

If the request is only about product value, cross-requirement priority, scope
acceptance, cancellation, or requirement revision, perform no state,
host-tool, workspace, candidate, or worker side effect. Return only:

```text
Product decision: not made.
Route: $product-partner.
```

If a request mixes Product-owned and Delivery-owned clauses, answer only the
Delivery clauses from evidence already supplied by the user, append the same
two lines, and keep the whole activation response-only. Do not inspect tools
or workspaces, initialize state, contact workers, or mutate a candidate.

Planning language authorizes a plan only. It does not authorize state
initialization, worker contact, candidate mutation, or execution.

## Accept One Entry

Resolve exactly one:

1. an accepted Product Partner handoff with an exact scope identity;
2. an exact work root supplied by the user, project configuration, or
   authorized automation; or
3. an already accepted bounded goal.

When a handoff supplies both an immutable scope identity and inline scope
content, neither replaces the other. Bind both. Before durable state exists,
any response-only or pre-execution record must quote the inline scope content
unchanged alongside the identity; after durable state exists, a verified
locator may replace repetition.

Never search for or guess a work root. A work root is Delivery input, not a
third user-facing skill.

## Run the Minimal Loop

1. Bind the exact goal, accepted scope, coordinator, Writer policy, review
   requirement, work root if any, stop condition, and delegation authority:
   allowed execution surfaces, whether new user-visible tasks may be created,
   worker budget, and model policy. If an execution decision depends on a
   missing authority or host capability, stop before side effects.
2. Load or initialize one local state-file root before any candidate-producing
   execution, including work by the current conversation.
3. When evidence is needed to resolve a bounded unknown, assign one or more
   read-only Researchers. Give each one bounded question and a source
   boundary; require its handback to separate sources, findings, and remaining
   unknowns. Researchers never mutate the candidate or Delivery state. Accept
   only source-backed findings.
   A research assignment record or pre-execution description is incomplete
   unless it names that bounded question, source boundary, required handback
   fields, and both no-mutation boundaries explicitly; do not collapse them to
   `bounded`, `read-only`, or `source-backed` shorthand.
4. Derive explicit work items and choose the smallest sufficient topology:
   `direct`, `single-worker`, or `multi-worker`. Choose an execution surface
   per item from the allowed current conversation, current-session subagents,
   exact existing user-visible tasks, and explicitly authorized new
   user-visible tasks. Keep small, tightly coupled work direct when the
   Writer policy permits; use a subagent for bounded internal work; use a
   user-visible task only when its visibility or resumability is needed.
   Worker availability alone is never a reason to fan out. Parallelize only
   items whose scopes or allowed paths are demonstrably non-overlapping. A
   parallel pre-execution topology must also designate exactly one owner for
   the future final integration work item before dispatch; designating that
   owner does not claim that the integration item was created or executed.
   Treat overlapping or unknown boundaries as not parallel-safe: serialize
   the work or replan it into proven non-overlapping items before dispatch.
5. Choose a model profile per Researcher, Writer, and Reviewer from the user
   override, project/role defaults, task complexity, risk, and failure
   evidence.
6. Assign each work item to one Writer on its chosen surface. The current
   conversation may be a Writer only when the stored Writer policy allows it.
   A user-supplied explicit transfer is authorization input, not yet stored
   ownership: record that transfer in the work item before the current
   conversation produces any candidate change.
7. Write the work record before contacting a worker; record the exact returned
   handle and effective model configuration afterward.
8. Accept handback only from the recorded Writer and handle. Bind every review
   to the exact candidate identity.
9. Use one or more independent read-only Reviewers as required. A candidate
   change invalidates every review of the previous candidate.
10. When a target base advances, keep each accepted contributor candidate and
    its review record immutable. Only an explicitly `evidence-gated` goal may
    create one derived final integration item. Its pre-execution record names
    the accepted contributor candidate and advanced target as dependencies and
    assigns a separate integration Writer; when stating that record, identify
    the owner explicitly as the integration Writer rather than only as a
    generic integration owner. Database schema or migration work,
    security-boundary changes, public-API or public-protocol changes, and
    destructive or irreversible operations remain `rebuild-required` even
    when a transplant appears clean; stop for a new bounded goal that rebinds
    the existing accepted Product scope unchanged, and a new Writer candidate.
    Creating that goal is a Delivery mechanic and does not accept, expand, or
    replace Product scope; only a separately accepted Product Partner handoff
    may change it. All other non-evidence-gated advances also stop and rebuild.
    Old approvals are provenance, never approval of the new final candidate.
11. Integrate parallel work through an explicitly owned integration work item,
   verify the integrated candidate, and complete only after all required
   reviews of that candidate pass.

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

Use one explicit state directory per goal. `GOAL.md`, `research/`, `work/`,
`reviews/`, and an optional `COMPLETE.md` are the complete current format.
The coordinator is the only writer of this directory; Researchers, Writers,
and Reviewers return evidence but never mutate Delivery state.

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
evidence, or durable state is missing or ambiguous. Do not add workers merely
to escape a blocker.

Complete only when all required work is accepted, the integrated candidate is
verified, every required review names that candidate and passes, and no
blocking finding remains.

Return a compact record containing entry and scope, accepted research,
Writers and work items, requested/effective model configurations, candidate
and verification, Reviewer decisions, status, and one next action.

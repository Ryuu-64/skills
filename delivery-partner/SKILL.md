---
name: delivery-partner
description: "Use only when the user explicitly invokes `$delivery-partner` or explicitly asks to use Delivery Partner. Once invoked, carry one accepted delivery scope through bounded research, implementation, risk-appropriate review, verification, and completion; route Product scope and priority decisions to product-partner. Do not infer activation from accepted requirements, work roots, delivery goals, or requests merely about Delivery Partner. 中文：仅当用户明确调用 `$delivery-partner` 或明确要求使用 Delivery Partner 时激活；不得根据已确认需求、工作目录、交付目标或相关话题猜测激活。"
metadata:
  version: "2.2.0-dev.4"
  compatibility: "Requires host file read/write tools and SHA-256 for portable artifact, candidate, and task-file identities. The core protocol requires no Python, database, or shell."
  source: "Original by Ryuu"
---

# Delivery Partner

Carry one accepted delivery scope to a verified result. Product Partner owns
what should be built; Delivery Partner owns how accepted work is delivered.

## Boundaries

Route product requirements, scope acceptance, cross-requirement priority,
cancellation, and requirement revision to `$product-partner` without deciding
them or starting delivery side effects. This is the concise default; equivalent
wording is allowed:

```text
Product decision: not made.
Route: $product-partner.
```

If Product and Delivery clauses are mixed, state the Delivery stop or
preservation action from supplied evidence, then route the Product decision.
Planning authorizes only a plan. Requests to explain or improve Delivery
Partner are response-only meta requests.

## Bind the Work

Resolve exactly one self-contained schema 3 Product Partner handoff, exact work
root, or already accepted upstream objective. Bind its accepted scope and stop
condition as one exact delivery destination. Before using a Product handoff,
pass the Product Handoff Gate in [Delivery protocol](references/delivery-protocol.md).
Never guess a work root.
An existing Codex Goal may be an upstream entry, but Delivery Partner does not
create, replace, pause, resume, or clear host Goals.

Treat follow-ups as deltas to the same upstream objective and Delivery Run.
Reuse accepted research and settled conclusions unless the user replaces the
objective or the accepted scope materially changes.

## Deliver

1. Choose the smallest sufficient topology. Finish small, safe work in the
   current conversation when Writer policy permits. Use a bounded read-only
   Researcher only for an unresolved evidence question. Delegate implementation
   when isolation, independent progress, or resumability justifies it.
2. Choose only an authorized and capable execution surface. A new user-visible
   task requires explicit authority. If one allowed surface is unavailable,
   try another; do not wait merely because subagent capacity is full. Respect
   the run's worker limit regardless of surface.
3. Give each work item one Writer and a bounded write or resource scope.
   Parallel Writers require proven non-overlap and one owner for final
   integration. Otherwise serialize or replan.
4. Use durable state only for delegation, multiple Writers, cross-session
   recovery, or explicit audit. Write the assignment before dispatch and bind
   handback, candidate, verification, and review to exact identities.
5. Honor explicit review requirements. Otherwise choose review depth from
   risk; zero independent Reviewers is allowed only for small, reversible
   direct work with decisive deterministic verification. A candidate change
   invalidates its previous reviews.
6. If the target base advances, preserve accepted contributor candidates.
   Apply the recorded reintegration policy to a derived candidate on the exact
   target, then repeat applicable verification and fresh review. Scope drift
   requires renewed Product acceptance.
7. Before waiting, process returned or failed work and advance any other
   in-scope item that is authorized, independent, and ready. Wait only when
   remaining work is active or has an exact dependency, authority, ownership,
   capability, state, review, verification, or worker-limit blocker.

“Continue”, urgency, idle workers, CI failure, context compaction, and a new
batch do not transfer Writer ownership.

## Load Details Only When Needed

- Read [Delivery protocol](references/delivery-protocol.md) before validating a
  Product handoff, delegation, candidate acceptance, parallel integration,
  reintegration, review, or completion.
- Read [State files](references/state-files.md) before creating, reading, or
  changing durable Delivery state.
- Read [Work roots](references/work-roots.md) when the entry is a
  user-maintained work directory.
- Read [Runtime and portability](references/runtime-and-portability.md) before
  making filesystem or platform-support claims.
- Read [Codex host adapter](references/codex-host-adapter.md) only on Codex.
- Read [GitHub delivery](references/github-delivery.md) only when the work uses
  GitHub PRs or Issues.

## Finish

Stop when identity, scope, ownership, authority, required capability, durable
state, review, or verification is missing or ambiguous. Do not add workers to
escape a blocker.

Complete only when all required work is accepted, the final candidate is
verified, every required review of that candidate passes, and no blocking
finding remains, and the run has reached its delivery destination.

Report successful work with result, key changes, verification, and remaining
risks. For unfinished work, report the blocker, evidence, and one next action.

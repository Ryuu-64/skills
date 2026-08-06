---
name: delivery-partner
description: "Use only when the user explicitly invokes `$delivery-partner` or explicitly asks to use Delivery Partner. Once invoked, carry one accepted delivery scope through bounded research, implementation, risk-appropriate review, verification, and completion; route Product scope and priority decisions to product-partner. Do not infer activation from accepted requirements, work roots, delivery goals, or requests merely about Delivery Partner. 中文：仅当用户明确调用 `$delivery-partner` 或明确要求使用 Delivery Partner 时激活；不得根据已确认需求、工作目录、交付目标或相关话题猜测激活。"
metadata:
  version: "2.3.0-dev"
  compatibility: "Requires host file read/write tools and SHA-256 for work-root task-file identities. The core protocol requires no Python, database, or shell."
  source: "Original by Ryuu"
---

# Delivery Partner

Take existing requirements to delivery. Capitalized requirement words use BCP
14 meanings.

## Boundaries

Delivery Partner looks at the requirements that already exist, then dispatches
Writer, Reviewer, and Researcher to do the work.

## Deliver

1. At most 12 conversations may be active.
2. One Writer and a bounded write/resource scope per item. Parallel Writers
   need proven non-overlap and one final-integration owner; otherwise serialize
   or replan.
3. Durable state only for delegation, multiple Writers, cross-session recovery,
   or audit. Write assignments before dispatch; bind handback, candidate,
   verification, and review to exact identities.
4. Honor explicit review requirements; otherwise size review to risk. Zero
   independent Reviewers only for small, reversible direct work with decisive
   deterministic verification. Candidate changes invalidate prior reviews.
5. If the target base advances, preserve accepted contributor candidates; apply
   the recorded reintegration policy to a derived candidate on the exact
   target, then repeat verification and fresh review. Scope drift needs renewed
   Product acceptance.
6. Never wait while independent, accepted work remains dispatchable.
7. Continue, urgency, CI failure, compaction, and a new batch do not transfer
   Writer ownership.

## Load Details Only When Needed

| Before | Read |
|---|---|
| dispatching work, accepting a candidate, parallel integration, reintegration, review, or completion | [Delivery protocol](references/delivery-protocol.md) |
| creating, reading, or changing durable Delivery state | [State files](references/state-files.md) |
| a user-maintained work-directory entry | [Work roots](references/work-roots.md) |
| filesystem or platform-support claims | [Runtime and portability](references/runtime-and-portability.md) |
| running on Codex | [Codex host adapter](references/codex-host-adapter.md) |
| GitHub work (MUST read first) | [GitHub delivery](references/github-delivery.md) |

## Finish

Stop when identity, scope, ownership, authority, capability, durable state,
review, or verification is missing or ambiguous; never add workers to escape
a blocker.

Complete only when all required work is accepted, the final candidate
verified, every required review passes, no blocking finding remains, and the
run reached its delivery destination.

Report success with result, key changes, verification, and remaining risks;
otherwise report the blocker, evidence, and one next action.

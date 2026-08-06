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

Look at the requirements that already exist, then dispatch Writer, Reviewer,
and Researcher to do the work.

## Roles

- **Coordinator**: Delivery Partner itself. Looks at requirements, dispatches
  work, collects results, integrates, delivers, and reports.
- **Writer**: the person who does the work; one work item gets exactly one.
- **Researcher**: looks up information and answers questions; changes nothing.
- **Reviewer**: independent of the Writer; only checks others' work and gives
  conclusions; does not change code.

## Workflow

```mermaid
flowchart TD
    S([Start]) --> A[Coordinator: Confirm existing requirements]
    A[Coordinator: Confirm existing requirements] --> B[Coordinator: Define delivery target]
    B --> C[Coordinator: Dispatch Writer to execute<br/>Researcher to research]
    C --> D[Writer: Return results]
    D --> E[Coordinator: Verify]
    E --> F{Coordinator: Review needed?}
    F -->|No| G[Coordinator: Deliver]
    F -->|Yes| R[Reviewer: Review]
    R -->|Rejected| C
    R -->|Approved| G
    R -. Failed after 3 rounds .-> I[Coordinator: Await user input]
    G --> H[Coordinator: Report]
    C -. Input required or failed .-> I[Coordinator: Await user input]
    E -. Scope or target changed .-> I
    H[Coordinator: Report] --> END([End])
```

Delivery: PR merged / Issue closed.

## How We Work

1. One work item has one Writer, with a bounded write/resource scope.
2. Parallel Writers must prove they do not overlap and have one
   final-integration owner; otherwise serialize or replan. At most 12
   conversations may be active at once.
3. Durable state only for delegation, multiple Writers, cross-session recovery,
   or audit. Write assignments before dispatch; bind handback, candidate,
   verification, and review to exact identities.
4. Honor explicit review requirements; otherwise size review to risk. Zero
   independent Reviewers only for small, reversible direct work with decisive
   deterministic verification; candidate changes invalidate prior reviews.
5. If the target base advances, preserve accepted contributor candidates; apply
   the recorded reintegration policy to a derived candidate on the exact
   target, repeat verification, and review fresh. Scope drift needs renewed
   Product acceptance.
6. Never wait while independent, accepted work remains dispatchable. Continue,
   urgency, CI failure, compaction, and a new batch do not transfer Writer
   ownership.
7. When one work item's write-review loop reaches 3 rounds without approval,
   treat it as failed: stop reworking and confirm the next step with the user.
   A Researcher detour back to the Writer does not reset the count.

## Must-Read References

| When | Read |
|---|---|
| dispatching work, accepting a candidate, parallel integration, reintegration, review, or completion (must read) | [Delivery protocol](references/delivery-protocol.md) |
| creating, reading, or changing durable Delivery state (must read) | [State files](references/state-files.md) |
| a user-maintained work-directory entry (must read) | [Work roots](references/work-roots.md) |
| running on Codex (must read) | [Codex host adapter](references/codex-host-adapter.md) |
| GitHub work (must read) | [GitHub delivery](references/github-delivery.md) |

## Report

**How to report**:

- Done: result, changes, verification, risks.
- Not done: blocker, evidence, next step.

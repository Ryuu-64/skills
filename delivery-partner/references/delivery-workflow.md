# Delivery Workflow

Delivery is complete only when the accepted delivery target and every
applicable gate are satisfied.

## Workflow

```mermaid
flowchart TD
    S([Start]) --> A[Coordinator: Confirm existing requirements]
    A --> B[Coordinator: Define delivery target]
    B --> C[Coordinator: Dispatch Implementer to execute<br/>Researcher to research]
    C --> D[Implementer: Return results]
    D --> E[Coordinator: Verify]
    E --> F{Coordinator: Review needed?}
    F -->|No| G[Coordinator: Deliver]
    F -->|Yes| R[Reviewer: Review]
    R -->|Rejected| C
    R -->|Approved| G
    R -. Failed after 3 rounds .-> I[Coordinator: Await user input]
    G --> H[Coordinator: Report]
    C -. Input required or failed .-> I
    E -. Scope or target changed .-> I
    H --> END([End])
```

## Roles

- **Coordinator**: Delivery Partner itself; defines the delivery target, assigns
  work, tracks returned results, and decides whether a candidate can proceed.
- **Implementer**: makes one bounded change; each implementation task has one
  Implementer.
- **Researcher**: answers one specific question with sources and unresolved
  questions; changes nothing.
- **Reviewer**: does not implement; performs a read-only review of one named
  candidate and reports conclusions.

## Report

- Done: result, changes, verification, risks.
- Not done: blocker, evidence, next step.

## Tasks and Assignment

Delivery starts with a requirement already in scope, such as a specification,
tracked work item, or user request. When the accepted target requires an
external publication or integration state, local verification alone does not
complete delivery; apply the relevant platform reference.

Any task dispatched by Delivery Partner MUST be explicitly accepted for delivery,
have no unresolved dependency, and not overlap an active implementation task.

Each implementation task may change only a clearly defined set of files and
resources. Before assigning a task, record the exact agent or task ID. Record
its result as `returned`, `failed`, or `unknown`. While a task's result is
`unknown`, it MUST remain assigned to its current assignee. Accept results only
from the recorded agent or task.

Run implementation tasks in parallel only when their scopes are ready,
independent, and non-overlapping; otherwise run them in sequence or replan.
Delivery Partner MUST limit active Delivery conversations to 12 or fewer. After
parallel tasks return, assign one
integration task to combine every approved modification into one integrated work
product. Do not modify the approved contributor changes.

Before waiting, process returned or failed tasks and continue other authorized,
independent, ready tasks. Wait only for active tasks or a specific blocking
issue. Continuing delivery, urgency, CI failure, compaction, or a new batch
does not reassign implementation responsibility.

## Change Review and Completion

Every proposed change needs objective evidence from verification. Follow
explicit review requirements first; otherwise use existing project review and
verification requirements (PR review, CODEOWNERS, required checks, and protected
branches), then choose the review count by risk:

- zero reviews only for small, reversible direct work with
  deterministic verification;
- one for normal risk; two for high-risk boundaries or multi-Implementer
  integration.

A review applies only to one identified proposed change. If the change changes,
rerun its verification and required reviews. If implementation and review repeat
three times without approval, stop reworking and confirm the next step with the
user.

Mark delivery complete only when all required tasks are accepted, any required
changes have been integrated, verification and required reviews pass, and no
assigned task or unresolved blocking issue remains.

## Base Branch Updates

When the base branch has new commits, update the change branch with the latest
base branch by merging or rebasing it, and resolve conflicts. Rerun verification
and required reviews. Immediately before merging, confirm that the base branch
has not changed again. Do not force-push or overwrite the base branch.

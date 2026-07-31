# Review Gates

Read this reference when modeling work, accepting a candidate, recovering
state, or deciding whether another reviewer worker is justified.

## Responsibility Split

Coordinator validation is unconditional. The coordinator owns assignment and
handback identity, scope and claim compliance, artifact resolution,
deterministic evidence, dependency and budget state, combined validation, and
global completion.

Qualitative review is conditional. It evaluates semantics, design judgment,
risk, omissions, and fitness that deterministic checks do not close. Reviewer
role is not reviewer worker: first decide what review is required, then choose
the cheapest authorized execution surface that supplies the required
independence.

A writer must self-check its own candidate and return reproducible evidence,
but self-checking never satisfies an explicitly independent review gate.

## Select the Gate

For each candidate-bearing work item, record one policy:

- `not-required`: deterministic and coordinator validation are sufficient.
- `coordinator`: qualitative review is required, but author separation is
  sufficient.
- `independent`: a reviewer other than the candidate author is required, with
  the declared independence level.
- `adaptive`: the coordinator selects one of the above from the completion
  contract, consequence, uncertainty, and available evidence.

Use `not-required` only when qualitative judgment cannot materially change
acceptance. Prefer `coordinator` for bounded, reversible, mechanically
specified work when the current coordinator did not modify the candidate and
fresh context, distinct identity, persistent reviewer history, named
expertise, and human approval are not required.

Require `independent` review when any hard condition applies:

- the user, completion contract, policy, or adjacent workflow explicitly
  requires an independent, fresh-context, distinct-task, named, or human
  reviewer;
- the current coordinator made substantive changes to the candidate;
- security, authorization, privacy, destructive data behavior, production
  safety, public compatibility, or another high-consequence semantic boundary
  remains uncertain after deterministic checks;
- the required expertise or adversarial lens is absent from the current
  coordinator context;
- the value of context isolation or independent perspective justifies its
  packaging, execution, review, and fan-in cost.

Risk labels alone are signals, not proof. Record the concrete unresolved
semantic question and why deterministic evidence does or does not close it.
Do not spawn a reviewer merely because capacity is available.

## Choose the Review Surface

Apply the declared independence level:

- `author-separated`: the current coordinator may review if it did not modify
  the candidate.
- `fresh-context`: use a new ephemeral worker or another surface that
  does not inherit the writer's working context.
- `distinct-task`: resolve an exact existing durable worker session, or create one
  only when creation was explicitly authorized.
- `named-owner`: use the named reviewer or report **Needs user** if that person
  or identity is unavailable.

The current coordinator cannot satisfy `fresh-context`, `distinct-task`, or
`named-owner` independence. If every sufficient surface is forbidden,
unavailable, or outside budget, report **Blocked**, **Needs user**, or
**Unavailable** instead of weakening the gate or self-approving.

Review is a dependent, read-only work item. Dispatch it only after the writer
returns a validated immutable candidate identity. Count its worker, model,
context, latency, and fan-in cost in the same capacity decision as every other
work item; it is not free background parallelism.

When the entire requested workflow is exactly one existing sole writer and one
existing read-only reviewer with iterative fix/review rounds, use the selected
host adapter's fixed-pair review loop when available. That adapter owns its
round transport. Delivery owns only the review-gate decision, surface
selection, capacity, integration, and global completion around that subflow.

## Candidate-Bound Decision

A reviewer assignment must name the immutable candidate as its `input_version`,
declare a read-only claim, and request:

```text
reviewed_candidate_identity
decision: approved | rejected | blocked
evidence and stable findings
scope deviations, blockers, and unknowns
```

Accept a review handback only when its assignment identity is valid, its
reviewed candidate exactly matches the current candidate, its evidence is
resolvable, and it made no write or mutable-resource change. A new commit,
digest, generated artifact, or otherwise changed candidate invalidates the
decision and returns the review gate to `pending`.

Reviewer approval satisfies only that candidate's qualitative gate. The
coordinator must still validate deterministic evidence, reconcile findings,
confirm every required work item, and decide global completion.

# Codex Host Adapter

Load this reference only when Delivery runs on Codex.

The Delivery core is authoritative for Delivery Run, assignment, candidate,
review, and completion state. Codex task or subagent tools provide transport
only.

## Continuous Delivery Goal

On explicit Delivery Partner activation, call `get_goal` before Delivery
execution. Reuse an active continuous Delivery Goal. If none exists, call
`create_goal` with an objective to continuously coordinate accepted delivery
work through implementation, testing, review, and delivery, advancing multiple
items concurrently when their conditions permit.

The continuous Goal is not bound to an item, Issue, PR, Delivery Run, or
delivery destination. Each accepted item keeps its own Delivery Run when state
is required. Rebuild creates a successor Run under the same Goal. Completing a
Run does not complete the Goal; complete the Goal only when the user explicitly
ends continuous Delivery work and no required work remains, using
`update_goal(status=complete)`. If a different unfinished Goal is active, do
not overwrite or silently reuse it.

Do not create or update a Codex Plan for Delivery work. Keep changing work
state in the relevant Delivery Runs.

- The current conversation may be the coordinator and, when Writer policy
  permits, one Writer. It may also perform bounded read-only research.
- When a small related change can be safely finished and verified in the
  current conversation, do it there. Delegate only when work is genuinely
  independent, needs isolated context, or can safely run in parallel; idle
  capacity alone does not justify fan-out. Use an existing user-visible task
  only when the user supplied or authorized its exact handle, and create a new
  one only with explicit user authority.
- Small, low-risk, single-session direct work needs no Delivery state
  directory. Before any delegation, multi-Writer work, cross-session recovery,
  or explicit audit, reuse qualifying durable host/project state or create the
  minimal Delivery state required by the core protocol.
- Confirm before each dispatch that the chosen surface can access every needed
  tool and accepts any requested model/reasoning override. A visible schema or
  successful coordinator call does not prove a subagent can use that tool.
  Prefetch coordinator-readable inputs for a worker when it needs only the
  returned data; stop when it needs unavailable live authority.
- If one allowed execution surface is unavailable, use another allowed and
  capable surface. Lack of subagent capacity alone does not justify waiting.
- Record the exact task or agent handle returned by the host in its research
  or work record.
- A send or task status is not a handback.
- A Researcher returns source-backed findings and does not mutate the
  candidate or Delivery state.
- A Reviewer remains read-only and reports against one exact candidate.
- When the user requests a fixed Writer/Reviewer loop between exact existing
  Codex tasks, use `codex-task-write-review-loop`; that pair protocol is not
  reimplemented here.

## User-Facing Task Links

Whenever content in an exact Codex user-visible task requires user action,
include a clickable Markdown deep link next to the task identity. Construct the
destination only as `codex://threads/<exact-thread-id>`. Use a role-specific
label when known, for example `[Open Writer task]`, `[Open Reviewer task]`, or
`[Open Research task]`.
The link supplements the exact task handle; it does not replace identity
resolution or prove task state. Providing the link does not navigate the app
or imply that the task opened.

Only an exact thread ID returned or resolved through native Codex task tools is
link authority. A link must not be constructed from a title, issue number,
Goal locator, or client thread ID. A current-session subagent handle, work-item
ID, or guessed recent task is not link authority either. If the exact thread ID
is unavailable, keep the task identity unresolved and do not invent a link.
Never use `codex://thread/`.

Model profiles map through the host's current model catalog and the user's
project or memories defaults. Preserve user-pinned fields unless an authorized
fallback applies; choose a supported adaptive override only after inspecting
the chosen surface. Record the requested model/reasoning setting and the
effective value returned by the host. If Codex exposes no effective value,
record `unknown`.

## Reintegration Evidence

The Delivery core does not assume Codex has a shell, Git, or any particular
merge command. For reintegration in a Git work root, the adapter may collect
host-specific evidence without mutating the accepted contributor candidate:

- original base B, accepted contributor candidate C, and exact target T;
- affected paths plus dependency/contract paths;
- risk class and the proposed `mechanical`, `semantic`, or `rework` mode;
- conflict, hand-edit, content-equivalence, dependency, and contract evidence;
- verification bound to derived candidate I's exact SHA; and
- a publication base assertion that must still equal T before publication.

Under `mechanical-only`, require a conflict-free replay with no hand edits and
content/contract-equivalence evidence; legacy `evidence-gated` means exactly
this. Path non-overlap and patch-id are never sufficient by themselves. Under
`adaptive`, changed dependencies or contracts, conflicts, hand adaptation, or
missing mechanical proof route to a separate semantic integration Writer when
the accepted behavior can still be preserved within allowed paths and scope.
Only evidence that those boundaries cannot preserve accepted behavior routes
to `rework`; base drift or high risk alone does not.

Record the exact evidence references before dispatch. Scope, accepted-scope,
source-task, or source-digest drift stops reintegration and requires re-scoping
plus a new bounded run. High-risk work keeps complete risk-relevant verification
and complete fresh review against I; it does not rewrite C merely because T
advanced. Reviews of the accepted contributor remain provenance only.

If T advances after I was verified, preserve C and derive I2 on the new exact
target; I's verification and review are stale. At publication, an exact target
mismatch fails closed. Do not force or overwrite another contributor's work;
return to reintegration. Keep successor runs and derived candidates under the
same continuous Delivery Goal.

# Codex Host Adapter

Load this reference only when Delivery runs on Codex.

The Delivery core has final say over Delivery Run, assignment, candidate,
review, and completion state. Codex task or subagent tools provide transport
only.

## Continuous Delivery Goal

After explicit Delivery Partner activation, call `get_goal` before starting
Delivery. Reuse an active continuous Delivery Goal. If none exists, call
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

Delivery Partner MUST NOT create or update a Codex Plan for Delivery work.
Delivery tasks are live and do not necessarily proceed according to a plan.
Keep changing work state in the relevant Delivery Runs.

- The current conversation can be the coordinator and, when Writer policy
  permits, also one Writer; it can also do bounded read-only research.
- Delegate only when work is genuinely independent, needs isolated context, or
  can safely run in parallel. Use an existing user-visible task only when the
  user supplied or authorized its exact handle; create a new one only with
  explicit user authority.
- Small, low-risk, single-session direct work needs no Delivery state
  directory. Before any delegation, multi-Writer work, cross-session recovery,
  or explicit audit, reuse qualifying durable host/project state or create the
  minimal Delivery state the core protocol requires.
- Confirm before each dispatch that the chosen surface can access every needed
  tool and accepts any requested model/reasoning override. A visible schema or
  successful coordinator call does not prove a subagent can use that tool.
- Record the exact task or agent handle the host returns in its research or
  work record.
- A send or task status is not a handback.
- A Researcher returns source-backed findings.
- A Reviewer reports against exactly one candidate.
- When the user requests a fixed Writer/Reviewer loop between exact existing
  Codex tasks, use `codex-task-write-review-loop`; that pair protocol is not
  reimplemented here.

Model profiles map through the host's current model catalog and the user's
project or memories defaults. Record the requested model/reasoning setting and
the effective value the host returns. If Codex exposes no effective value,
record `unknown`.

## User-Facing Task Links

Whenever content in an exact Codex user-visible task requires user action, put
a clickable Markdown deep link next to the task identity. Build the destination
only as `codex://threads/<exact-thread-id>`. Use a role-specific label when
known, for example `[Open Writer task]`, `[Open Reviewer task]`, or
`[Open Research task]`.
The link supplements the exact task handle; it does not replace identity
resolution or prove task state. Providing the link does not navigate the app
or imply that the task opened.

Only an exact thread ID returned or resolved through native Codex task tools
qualifies as a link. A link must not be built from a title, issue number, Goal
locator, or client thread ID. A current-session subagent handle, work-item ID,
or guessed recent task is not a valid link either. If the exact thread ID is
unavailable, keep the task identity unresolved and do not invent a link. Never
use `codex://thread/`.

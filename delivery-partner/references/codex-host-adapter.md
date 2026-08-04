# Codex Host Adapter

Load this reference only when Delivery runs on Codex.

The Delivery core is authoritative for Delivery Run, assignment, candidate,
review, and completion state. Codex task or subagent tools provide transport
only.

Using Delivery Partner does not authorize creating, replacing, pausing,
resuming, or clearing a host Goal. An existing Codex Goal is an upstream entry
or objective only; record its stable locator when available, but do not copy,
replace, or manage its lifecycle. If the user explicitly requests a Codex Goal
lifecycle action, leave the Delivery core for the host's Goal lifecycle
workflow. Delivery may resume after that upstream action is complete.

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
- Record the exact task or agent handle returned by the host in its research
  or work record.
- A send or task status is not a handback.
- A Researcher returns source-backed findings and does not mutate the
  candidate or Delivery state.
- A Reviewer remains read-only and reports against one exact candidate.
- When the user requests a fixed Writer/Reviewer loop between exact existing
  Codex tasks, use `codex-task-write-review-loop`; that pair protocol is not
  reimplemented here.

Model profiles map through the host's current model catalog and the user's
project or memories defaults. Preserve user-pinned fields unless an authorized
fallback applies; choose a supported adaptive override only after inspecting
the chosen surface. Record the requested model/reasoning setting and the
effective value returned by the host. If Codex exposes no effective value,
record `unknown`.

## Reintegration Evidence

The Delivery core does not assume Codex has a shell, Git, or any particular
merge command. For an `evidence-gated` reintegration in a Git work root, the
adapter may collect host-specific evidence only if it can prove all of the
following without mutating the accepted contributor candidate:

- its immutable candidate identity and original base;
- the immutable new target base;
- a conflict-free mechanical transplant with no hand edit or conflict
  resolution;
- preserved contributor content, allowed-path boundaries, and an eligible
  low-risk category; and
- the verification needed for the resulting final candidate.

Record the exact evidence references in the derived integration work record
before dispatch. If Codex cannot produce this proof, if the category is
high-risk, or if the accepted scope/task digest changed, use
`rebuild-required` and stop for a new bounded run. The successor reuses the
accepted entry and creates a new Writer candidate; it does not create or
replace a host Goal. A review of the derived
candidate is new and independent; reviews of the accepted contributor remain
provenance only.

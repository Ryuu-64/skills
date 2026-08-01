# Codex Host Adapter

Load this reference only when Delivery runs on Codex.

The Delivery core is authoritative for goal, assignment, candidate, review,
and completion state. Codex task or subagent tools provide transport only.

- The current conversation may be the coordinator and, when Writer policy
  permits, one Writer. It may also perform bounded read-only research.
- Use existing user-visible tasks only when the user supplied or authorized
  those exact tasks.
- Use subagents for bounded internal work when the host and user authority
  permit it.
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
project or memories defaults. Record the requested model/reasoning setting and
the effective value returned by the host. If Codex exposes no effective value,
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
`rebuild-required` and stop for a new bounded goal. A review of the derived
candidate is new and independent; reviews of the accepted contributor remain
provenance only.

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

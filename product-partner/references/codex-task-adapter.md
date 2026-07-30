# Codex Task Adapter

Load this reference only when the active host is Codex and the user explicitly
requests delivery through a formal Codex task. This is a transport adapter, not
a second product or delivery owner.

## Capability Mapping

- Resolve an existing exact receiving task with `codex-task-manage`.
- Create a new user-visible receiving task with `codex-task-create` only when
  the user explicitly authorizes creation.
- Send the immutable `accepted_requirement_handoff` without rewriting it.
- Record message delivery as **sent**, not **acknowledged**.
- Accept acknowledgement only when the exact receiving task returns a
  `handoff_receipt` bound to requirement ID, revision, payload digest, and
  receiver identity.

## Authorization and Failure

- An accepted requirement does not authorize task creation or messaging.
- Never infer authorization from a task title, current conversation, shared
  file, implementation activity, or the user's silence.
- Do not create subagents, coding workers, review workers, or execution tasks
  from Product authority.
- If Codex task capabilities are unavailable or the destination is ambiguous,
  return the host-neutral package and report `Delivery handoff: pending`.
- If the user authorized delivery but not creation, stop when no exact
  receiving task can be resolved.

## Evidence Boundary

Codex adapter evidence proves only the tested Codex transport behavior. It does
not prove portability to another host. Keep each other host adapter
`unknown` until that adapter has its own behavior evidence.

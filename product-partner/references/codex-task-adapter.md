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
  `handoff_receipt` bound to requirement ID, revision, payload digest, scope
  identity and contract digest, and receiver identity.
- For Delivery-to-Product impact, preserve the immutable
  `execution_impact_feedback` payload exactly. Accept transport acknowledgement
  only when an `execution_impact_receipt` binds the same feedback ID,
  feedback revision, payload digest, and exact Product receiver.
- A transport receipt proves delivery only. It does not accept an option,
  create a Product revision, or authorize Delivery to resume affected work.

## Authorization and Failure

- An accepted requirement does not authorize task creation or messaging.
- Never infer authorization from a task title, current conversation, shared
  file, implementation activity, or the user's silence.
- Do not create subagents, coding workers, review workers, or execution tasks
  from Product authority.
- If Codex task capabilities are unavailable or the destination is ambiguous,
  return the host-neutral package and report the corresponding handoff or
  execution impact as `pending`.
- If the user authorized delivery but not creation, stop when no exact
  receiving task can be resolved.
- Do not create a new user-visible task merely to deliver execution impact.
  When no exact authorized Product receiver exists, return the immutable packet
  with the exact `$product-partner` route and no fabricated receipt.

## Evidence Boundary

Codex adapter evidence proves only the tested Codex transport behavior. It does
not prove portability to another host. Keep each other host adapter
`unknown` until that adapter has its own behavior evidence.

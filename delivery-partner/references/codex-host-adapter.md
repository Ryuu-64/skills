# Codex Host Adapter

Load this reference only when the active host is Codex and Delivery needs a
concrete worker/session, task lifecycle action, App-hosted tool, or Codex
state-root fallback. This adapter maps the host-neutral Delivery contract to
Codex; it does not own product truth or Delivery state transitions.

## Surface Mapping

| Core surface | Codex mapping |
| --- | --- |
| `current` | invoking Codex task |
| `subagent` | current-session subagent |
| `existing-task` | exact existing user-visible Codex task |
| `new-user-visible-task` | newly created user-visible Codex task |

The core surface value is the durable identity. A Codex tool name is adapter
mechanics, not a core effect class.

## Task and Review Routing

- Use `codex-task-create` only for a creation-only request or when Delivery has
  explicit authority to create a new user-visible task.
- Use `codex-task-manage` for one-off lookup, status, wait, message, resume, or
  lifecycle actions over exact existing tasks.
- Use `codex-task-write-review-loop` when the complete requested topology is
  one fixed Writer/Reviewer pair.
- Resolve exact task IDs through native task capabilities. Do not infer them
  from a checkout, title, screenshot, transcript, or memory.
- A successful send is a transport event, not a handoff, handback, review, or
  Product acceptance.

## Runtime Mapping

- The host-neutral path supplies an explicit `--state-root`.
- On Codex only, use `scripts/adapters/codex/delivery_state.py`. It injects
  `${CODEX_HOME}/orchestrator/` as the adapter default when `CODEX_HOME` is
  present and writable, then delegates to the same core CLI. The core
  `scripts/delivery_state.py` never reads `CODEX_HOME`.
- `codex_app.*` tools are host-only capabilities. Schema visibility in an
  ephemeral worker does not prove that the tool is topology-safe there.
- When an ephemeral worker needs only ordinary data, the invoking Codex task
  may fetch the minimum safe result and pass it through
  `BEGIN_COORDINATOR_INPUTS_JSON`; this does not transfer tool authority.

## Effect Mapping

Before a host call, the adapter maps the intended operation to a core
`effect_class`, such as `dispatch`, `resume`, `candidate-mutation`, or a
read-only observation. The core lease and permit gate decides whether that
class is authorized. Core code must not special-case `codex_app`, task API
names, or UI navigation.

Record started, failed, unknown, and completed side-effect attempts. A failed
or timed-out Codex call is not equivalent to no attempt; reconcile its exact
effect identity before retry.

## Evidence Boundary

Codex adapter tests prove only the tested Codex mapping. They do not prove the
host-neutral core on another platform or another host adapter. Keep each
untested adapter `unknown`.

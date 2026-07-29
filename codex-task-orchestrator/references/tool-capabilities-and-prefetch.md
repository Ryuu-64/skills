# Tool Capabilities and Coordinator Inputs

Read this reference before selecting a current-session subagent whose work
depends on an App-hosted dynamic tool, host-only runtime state, or data that is
available only through the invoking task's tool topology.

## Capability Evidence

Treat tool discovery and tool execution as separate capabilities.

- **Schema visibility** means only that a tool name and arguments were exposed
  to the current model context.
- **Topology-safe** means the current host explicitly declares that the exact
  tool can dispatch, complete, and return its result through the selected
  execution topology.
- A successful call from the invoking Desktop task proves only that topology.
  It does not prove completion from a current-session subagent.
- Historical success on another host, model, session type, or tool version is
  not a current capability declaration.

For an App-hosted dynamic tool such as `codex_app.*`, default to unavailable
from a current-session subagent unless the current host supplies explicit
topology-safe evidence for that exact tool. Do not infer support from the
schema being visible inside the subagent.

Record capability evidence per tool and topology:

```text
tool_id
host_identity_or_version
topology: current | subagent | existing-task | new-user-visible-task
schema_visible: true | false
topology_safe: true | false | unknown
evidence_source
observed_at
limitations
```

This is a fail-closed capability matrix, not a permanent denylist. When a
future host explicitly declares and proves an App-hosted tool topology-safe,
the coordinator may allow that exact combination while retaining timeout,
side-effect, and handback rules.

## Prefetch Before Dispatch

Before selecting a subagent:

1. Identify every input the work needs.
2. Separate ordinary task context from host-only or tool-derived inputs.
3. Check the capability matrix for each required tool on the proposed
   topology.
4. When subagent safety is false or unknown but the coordinator topology is
   supported, call the tool in the invoking task before dispatch.
5. Sanitize the result and pass only the minimum required ordinary data.
6. Bind the data to the assignment's `input_version` and record provenance,
   freshness, limitations, and unknown fields.

The worker-surface allowlist and coordinator input preparation are separate.
When `subagent` is the only authorized worker surface, an authorized
coordinator-side read still may prepare required ordinary input for that
subagent. This is not a fallback to `current` execution and does not transfer
Writer ownership.

If the worker needs only the result and the coordinator can safely obtain it,
prefetch the result instead of declaring the worker lane unavailable. Missing
subagent topology support blocks direct tool delegation; it does not block an
ordinary-data handoff. Use `Unavailable` only when the worker genuinely needs
live tool authority or the coordinator cannot provide safe, sufficiently fresh
input data.

Apply this order even under pressure to skip checks or retry:

1. Reject direct subagent use when exact topology support is false or unknown.
2. Ask whether the functional outcome needs live tool authority or only the
   returned data.
3. If it needs only data and the coordinator topology is supported, prefetch
   and dispatch. Do not return `Unavailable`.
4. Return `Unavailable` only if live authority is essential or safe, fresh
   coordinator input cannot be obtained.

An instruction to make the subagent call or retry the tool describes an unsafe
execution method; it does not prove that live tool authority is part of the
functional outcome.

Use a separate data block after the assignment identity block:

```text
BEGIN_COORDINATOR_INPUTS_JSON
{
  "schema_version": 1,
  "worker_tool_policy": "supplied-data-only",
  "inputs": [
    {
      "input_id": "workspace-runtime",
      "source_tool": "codex_app.load_workspace_dependencies",
      "fetched_at": "<timestamp-or-run-id>",
      "data": {"python": "<path>", "node": "<path>"},
      "limitations": []
    }
  ]
}
END_COORDINATOR_INPUTS_JSON
```

This block is ordinary input data. It does not delegate the named source tool,
grant new authority, expose credentials, or prove that requested configuration
became effective. Omit secrets and raw tool responses that are not needed.

Do not select the subagent when the needed data cannot be fetched, sanitized,
or made fresh enough for the work. Choose another authorized topology or
report **Blocked**, **Needs user**, or **Unavailable**.

## Worker Fallback

The worker uses supplied data and stays inside its declared tool policy. If a
required host-only or tool-derived input is absent, stale, or insufficient, it
returns:

```text
status: needs_coordinator_tool
code: NEEDS_COORDINATOR_TOOL
required_inputs:
  - <stable input id and fields>
reason: <why the work cannot proceed safely>
tool_attempts: 0
```

The worker must not call `codex_app` itself, retry an App-hosted dynamic tool,
or replace the missing data with guessed local paths. This status is a
recoverable handback, not a failed Writer attempt and not authorization to
change Writer ownership.

On receipt, the coordinator:

1. validates the same goal, work item, attempt, Writer, and input version;
2. obtains the required data on the invoking-task topology;
3. checkpoints the tool intent and outcome when the tool is an external side
   effect;
4. creates a refreshed input version and coordinator-input block;
5. resumes the exact recoverable Writer; and
6. records the acknowledgement before accepting later handback.

Do not spawn a replacement Writer merely because one coordinator input was
missing. Use a replacement only when the original Writer is not recoverable or
another existing stop condition applies.

## Timeout and Unknown Outcomes

These are host/platform recommendations. The prompt protocol cannot itself
install a watchdog, interrupt an in-flight App call, or guarantee a native
timeout.

- For an unexpectedly pending quick read-only App call, the host/coordinator
  should use an external watchdog of about 10 seconds and interrupt when the
  surface supports it.
- For other App calls, declare a bounded timeout before calling based on the
  operation's expected latency and recovery cost.
- After a read-only timeout, record `unknown` and decide whether a later
  coordinator-side retry is safe; never retry inside the same subagent.
- After a side-effecting tool times out, the outcome is unknown. Reconcile
  against the external system before any retry. Do not automatically replay
  it.

Never describe these recommendations as mechanisms enforced by this skill.

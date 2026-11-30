---
name: shared-agent-runtimes
description: "Find, verify, or reuse a compatible runtime in shared storage. Check the shared runtimes before downloading or installing a runtime."
metadata:
  version: "2.0.0"
  source: "Original"
---

# Shared Agent Runtimes

Use `~/.agents/runtimes/` as the shared location for reusable local runtimes.

## Find and Reuse a Runtime

1. Identify the runtime, version constraints, operating system, and architecture required by the task.
2. Inspect `~/.agents/runtimes/` for a compatible installation. Verify the executable and its version before use.
3. Use the verified executable by its full path. If a compatible installation is missing and installation is authorized, install into a new versioned directory under the shared root and verify the executable there.

## Configure the Shared Location

When the user requests shared runtime setup, configure the directory and record the default for future tasks.

1. Use `~/.agents/AGENTS.md` and create it if it is missing.
2. Create `~/.agents/runtimes/` if it is missing.
3. Add this disclosure to `~/.agents/AGENTS.md` if an equivalent instruction is absent:

   > `~/.agents/runtimes/` is the shared location for reusable local runtimes. When a runtime is needed, reuse a compatible runtime there or install a new versioned runtime there.

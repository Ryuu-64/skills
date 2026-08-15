---
name: agent-runtimes
description: "Use when a task needs a language runtime or reusable development tool. Use compatible runtimes from ~/.agents/runtimes/ and install missing runtimes there in new versioned directories."
metadata:
  version: "1.0.0"
  source: "Original"
---

# Agent Runtimes

Use `~/.agents/runtimes/` as the shared location for agent runtimes.

1. Resolve `~/.agents/runtimes/` to an absolute path and ensure the directory exists.
2. Use a compatible runtime already present there and invoke it by its absolute executable path.
3. If no compatible runtime exists, install it in a new versioned directory under `~/.agents/runtimes/` without overwriting an existing runtime.

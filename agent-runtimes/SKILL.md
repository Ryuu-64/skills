---
name: agent-runtimes
description: "Use when initializing shared agent runtime storage or when a task needs a language runtime or reusable development tool. Ensure ~/.agents/runtimes/ exists and is disclosed in ~/.codex/AGENTS.md, then reuse compatible runtimes there or install missing runtimes in new versioned directories."
metadata:
  version: "1.1.0"
  source: "Original"
---

# Agent Runtimes

Use `~/.agents/runtimes/` as the shared location for agent runtimes.

## Initialize

Before resolving a runtime:

1. Resolve `~/.agents/runtimes/` and `~/.codex/AGENTS.md` against the current user's home directory.
2. Create the runtime directory and the global Agent instructions file when either is missing. Do not ask the user merely because they are absent.
3. Ensure the global `AGENTS.md` discloses this rule:

   > `~/.agents/runtimes/` is the shared repository for reusable local runtimes. When a runtime is needed, first look for and reuse a compatible runtime there; if none exists, install it there.

   Add the rule only when an equivalent instruction is absent. If an existing instruction names a different shared runtime location, replace only that instruction. Preserve every unrelated instruction.

## Resolve a runtime

1. Use a compatible runtime already present under `~/.agents/runtimes/` and invoke it by its absolute executable path.
2. If no compatible runtime exists, install it in a new versioned directory there without overwriting an existing runtime.

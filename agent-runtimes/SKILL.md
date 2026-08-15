---
name: agent-runtimes
description: "Use only when the user explicitly asks to initialize shared runtime guidance. Create ~/.agents/runtimes/ and copy the bundled disclosure to ~/.agents/AGENTS.md when available, otherwise ~/.codex/AGENTS.md."
metadata:
  version: "1.2.0"
  source: "Original"
---

# Agent Runtimes

## Initialize

1. Use `~/.agents/AGENTS.md` when it exists. Otherwise, use
   `~/.codex/AGENTS.md` and create it if it is missing.
2. Create `~/.agents/runtimes/` if it is missing.
3. Copy this disclosure into the selected `AGENTS.md` exactly as written:

   > `~/.agents/runtimes/` is the shared location for reusable local runtimes. When a runtime is needed, reuse a compatible runtime there or install a new versioned runtime there.

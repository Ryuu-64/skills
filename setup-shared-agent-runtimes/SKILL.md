---
name: setup-shared-agent-runtimes
description: "Use only when the user explicitly asks to initialize the shared agent runtime directory and reuse guidance. Ensure ~/.agents/runtimes/ and ~/.agents/AGENTS.md exist, then add the bundled disclosure. Do not use for ordinary runtime installation or execution."
metadata:
  version: "2.0.0"
  source: "Original"
---

# Set Up Shared Agent Runtimes

## Initialize

1. Use `~/.agents/AGENTS.md` and create it if it is missing.
2. Create `~/.agents/runtimes/` if it is missing.
3. Copy this disclosure into the selected `AGENTS.md` exactly as written:

   > `~/.agents/runtimes/` is the shared location for reusable local runtimes. When a runtime is needed, reuse a compatible runtime there or install a new versioned runtime there.

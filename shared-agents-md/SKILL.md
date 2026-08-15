---
name: shared-agents-md
description: "Use only when explicitly invoked. Move the current agent's user-level AGENTS.md into a shared AGENTS.md and make the current agent read it."
---

# Shared AGENTS.md

The current agent MUST read the shared `AGENTS.md` through its own `AGENTS.md`.

## Setup

1. Resolve the current user's home directory. Use `.agents/AGENTS.md` inside it as the shared file.
2. Find the current agent's user-level `AGENTS.md`.
3. Move its content into the shared file while keeping the content already there.
4. Replace the current agent's user-level `AGENTS.md` with this text:

   ```md
   You MUST read and follow `.agents/AGENTS.md` in the current user's home directory.
   ```

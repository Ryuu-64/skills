---
name: shared-agents-md
description: "Use only when explicitly invoked. Set up a shared AGENTS.md for the current agent."
---

# Shared AGENTS.md

The current agent's user-level `AGENTS.md` MUST tell it to read the shared `AGENTS.md`.

## Setup

1. Resolve the current user's home directory. Use `.agents/AGENTS.md` inside it as the shared file.
2. Find the current agent's user-level `AGENTS.md`.
3. Move its content into the shared file while keeping the content already there. The shared file MUST NOT contain text that tells the agent to read an `AGENTS.md`.
4. Replace the current agent's user-level `AGENTS.md` with this text:

   ```md
   You MUST read and follow `.agents/AGENTS.md` in the current user's home directory.
   ```

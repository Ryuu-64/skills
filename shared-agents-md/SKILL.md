---
name: shared-agents-md
description: "Find, inspect, or update shared user-level AGENTS.md instructions, and connect an agent to the shared file when requested."
---

# Shared AGENTS.md

Use `~/.agents/AGENTS.md` as the source of shared user-level instructions. The current agent's user-level `AGENTS.md` can point to that file. Project-level instructions stay with their projects.

## Read and Maintain

- Read `~/.agents/AGENTS.md` to inspect shared rules. To check whether the current agent uses them, find its user-level `AGENTS.md` and verify that it points to the shared file.
- Apply requested shared rule edits in `~/.agents/AGENTS.md` and preserve unrelated instructions. If the shared file is missing during a read or check, report the missing path.

## Connect an Agent

1. Resolve the current user's home directory and locate the current agent's user-level `AGENTS.md`.
2. Create `~/.agents/AGENTS.md` if needed. Merge any user instructions from the agent's file, preserving existing rules and avoiding duplicates and references back to either file. Resolve conflicting instructions with the user before replacing their existing file.
3. Use the following text as the agent's user-level `AGENTS.md`:

   ```md
   You MUST read and follow `.agents/AGENTS.md` in the current user's home directory.
   ```

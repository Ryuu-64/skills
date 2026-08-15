---
name: shared-agents-md
description: "Use only when explicitly invoked to load shared user-level instructions from ~/.agents/AGENTS.md and apply them below any applicable native AGENTS.md instructions."
---

# Shared AGENTS.md

1. Resolve `~` to the current user's home directory with the current platform's native path handling. The shared instruction file is `.agents/AGENTS.md` under that home directory.
2. Read the entire shared instruction file before continuing the user's request.
3. If the file is missing or unreadable, stop and report the resolved path and error.
4. Apply the shared file as user-level guidance for the current request.
5. When instructions conflict, use this order:
   1. system, developer, and direct user instructions;
   2. any applicable `AGENTS.md` instructions loaded natively by the current environment;
   3. the shared user-level file.
6. Continue the user's original request under the resulting instructions.

“Native `AGENTS.md`” means instructions the current environment loads automatically from its standard locations or project hierarchy. Do not create host-specific links or configuration as part of this skill.

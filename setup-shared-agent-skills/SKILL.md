---
name: setup-shared-agent-skills
description: "Use only when the user explicitly asks to initialize shared Agent Skill storage. Consolidate user-managed Skill installations into the shared directory and record it as the default location."
---

# Set Up Shared Agent Skills

Use `~/.agents/skills/` as the shared location for user-managed Agent Skills.

## Setup

1. Resolve the current user's home directory and the current agent's native user-level skills directory.
2. Create `~/.agents/skills/` and `~/.agents/AGENTS.md` when missing.
3. Consider only user-managed skill directories directly inside the native skills directory. Do not move project skills, system or bundled skills, plugin-managed skills, caches, or hidden product directories.
4. For each user-managed skill outside `~/.agents/skills/`:
   - If the same skill name is absent from `~/.agents/skills/`, move the complete skill directory there.
   - If the same skill name already exists there, compare the two directories by relative paths and file contents. If they match, report that the skill is already shared. If they differ, report both paths and leave both directories unchanged.
5. Add this disclosure to `~/.agents/AGENTS.md` when an equivalent instruction is absent, preserving unrelated content:

   > `~/.agents/skills/` is the default installation location for user-managed Agent Skills. Install all new user-managed skills there.

6. Report which skills were moved, already matched, differed, or were excluded as product-managed.

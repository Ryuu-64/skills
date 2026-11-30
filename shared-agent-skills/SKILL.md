---
name: shared-agent-skills
description: "Find or inspect user-managed Agent Skills in shared storage, check where a skill is installed, or migrate agent-specific installations into the shared directory."
---

# Shared Agent Skills

Use `~/.agents/skills/` as the shared location for user-managed Agent Skills.

## Find and Maintain Skills

- Look for the skill's directory and `SKILL.md` in `~/.agents/skills/`. When investigating a missing or duplicate skill, also inspect the current agent's native user-level skills directory and report the paths found.
- Use the shared directory for authorized user-managed installations. For skills maintained in a local source repository, make requested edits in the source and use `sync-local-skills` to synchronize the installed copies.

## Migrate Agent-Specific Installations

Use this workflow when the user requests a migration or asks to configure the shared installation location.

1. Resolve the current user's home directory and the current agent's native user-level skills directory.
2. Create `~/.agents/skills/` and `~/.agents/AGENTS.md` when missing.
3. Consider only user-managed skill directories directly inside the native skills directory. Do not move project skills, system or bundled skills, plugin-managed skills, caches, or hidden product directories.
4. For each user-managed skill outside `~/.agents/skills/`:
   - If the same skill name is absent from `~/.agents/skills/`, move the complete skill directory there.
   - If the same skill name already exists there, compare the two directories by relative paths and file contents. If they match, report that the skill is already shared. If they differ, report both paths and leave both directories unchanged.
5. Add this disclosure to `~/.agents/AGENTS.md` when an equivalent instruction is absent, preserving unrelated content:

   > `~/.agents/skills/` is the default installation location for user-managed Agent Skills. Install all new user-managed skills there.

6. Report which skills were moved, already matched, differed, or were excluded as product-managed.

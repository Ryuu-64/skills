---
name: shared-agents-md
description: "Use only when explicitly invoked. Consolidate this machine's existing user-level AGENTS.md files into ~/.agents/AGENTS.md, then replace each native file with a one-line requirement to read the shared file. Leave project-level AGENTS.md files in place."
---

# Shared AGENTS.md

Consolidate machine-level agent instructions into one shared file while retaining each installed environment's native instruction entry point.

## Migration

1. Resolve the current user's home directory with the platform's native path handling. Use `.agents/AGENTS.md` under that directory as the shared target.
2. Inventory the effective user-level `AGENTS.md`-compatible file loaded by each installed agent environment. Include an effective override filename when the environment prefers it. Exclude:
   - the shared target itself;
   - project, repository, workspace, and subtree instruction files;
   - files that are not loaded as user-level instructions by an installed environment.
3. Read the shared target when it already exists and every discovered native file. Treat a native file containing only the entry line below as already migrated.
4. Build one consolidated draft:
   - retain the existing shared content first;
   - add every unique instruction from the native files;
   - omit the entry line itself and collapse exact duplicates;
   - stop and ask the user before resolving instructions that conflict semantically.
5. Show the shared target, discovered native files, ignored project files, conflicts, and proposed consolidated draft before writing. An explicit migration request authorizes the listed in-scope writes; an audit-only request does not.
6. Write the consolidated shared file before changing any native file. Preserve recoverable backups of native files whose instruction content will be replaced.
7. Replace each effective native user-level file with exactly this line, substituting the resolved shared path:

   ```markdown
   If this `AGENTS.md` applies, you must also read and follow `<shared-path>`; this file takes precedence if they conflict.
   ```

8. Verify that the shared file contains the retained unique instructions, every migrated native file contains only the entry line, backups are readable, and project-level instruction files are unchanged.

## Report

Report the shared target, migrated native files, backup paths, ignored project files, deduplicated content, unresolved conflicts, and verification result. Do not claim migration for an environment whose effective user-level instruction entry was not discovered or verified.

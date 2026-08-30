---
name: sync-local-skills
description: "Use when auditing or synchronizing all or explicitly named skills from a confirmed local source root to one or more local Agent/Codex skill installation roots. Defaults to the whole source. Use skill-installer for remote or curated installation."
metadata:
  version: "0.3.0"
  source: "Original by Ryuu"
---

# Sync Local Skills

Synchronize local skills from one confirmed source repository. If the user does not name skills, process the whole source. If the user names one or more skills, process only those skills and leave every other target entry alone.

## Boundary First

Use this skill only when the source and targets are local directories and the source has already been chosen.

Do not use it for adjacent work:

- Remote or curated installation belongs to `skill-installer`.
- Creating or redesigning skills belongs to `skill-creator` or `skill-writing`.
- Git, plugins, packages, and system dependencies are out of scope.

If the source root or target root is unclear, stop and ask for the missing path. Do not infer target directories from platform defaults when the operation could move, overwrite, or archive files.

## Required Order

1. Confirm the source root and every target root. A skill root contains direct child directories with `SKILL.md`.
2. Read [configuration](references/configuration.md).
3. Use the default `--all` scope. Add repeated `--skill NAME` arguments only when the user explicitly names skills.
4. Run [sync_skills.py](scripts/sync_skills.py) without `--apply` and review the plan.
5. Apply only after authorization by rerunning the same command with `--apply`.
6. Remove `--apply` and rerun the same scope for final verification. Use [validation](references/validation.md) when reporting completion.

## Script

Requires Python 3.9 or newer.

```bash
python sync-local-skills/scripts/sync_skills.py \
  --source-root "/path/to/authoritative/skills" \
  --target-root "/path/to/installed/skills" \
  --all \
  --json
```

`--all` is the default. Repeat `--target-root` for multiple targets, or replace `--all` with repeated `--skill` arguments for explicitly named skills.

After reviewing the exact dry-run actions, add `--apply`; then remove `--apply` and rerun the identical command for final verification.

## Completion Gate

Report:

- source root and target roots;
- platform, Python version, and exact command;
- selected skills, preserved skills, and archive root when applicable;
- dry-run actions before apply;
- apply result, if any;
- final dry-run verification;
- any skipped or failed operation.

Do not say installs are synchronized if final verification still reports unexpected `missing`, `mismatch`, or unpreserved `extra` entries. Do not claim Windows and macOS validation from evidence collected on only one operating system.

## Related

- [configuration](references/configuration.md)
- [validation](references/validation.md)

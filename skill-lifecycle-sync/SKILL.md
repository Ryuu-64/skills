---
name: skill-lifecycle-sync
description: "Use when syncing or auditing local Agent/Codex skill installation directories against an authoritative skill repository, including dry-run diffs, preserving explicit local exceptions, archiving retired active skills, detecting content drift, or applying a verified local sync. Prefer skill-installer for installing skills from a remote or curated source, skill-creator for creating skill contents, and skill-writing for judging skill responsibility, routing, or validation quality."
metadata:
  version: "0.1.0"
  source: "Original by Ryuu"
---

# Skill Lifecycle Sync

Synchronize local skill installation surfaces from one confirmed authoritative skill repository. This skill governs local lifecycle operations only: inventory, dry-run, mirror, archive, exception preservation, drift detection, and verification reporting.

## Boundary First

Use this skill only when the user wants to align one or more local skill directories with an already selected source root.

Do not use it for adjacent work:

- Remote or curated installation belongs to `skill-installer`.
- Creating, scaffolding, or editing skill content belongs to `skill-creator`.
- Judging whether a skill should exist, how it should route, or whether it is validated belongs to `skill-writing`.
- Committing, pushing, or release cleanup belongs to the repository Git workflow.
- Plugin, MCP server, package manager, or system dependency lifecycle is out of scope.

If the source root or target root is unclear, stop and ask for the missing path. Do not infer target directories from platform defaults when the operation could move, overwrite, or archive files.

## Required Order

1. Confirm the authoritative source root and every target install root. A skill root contains direct child directories with `SKILL.md`.
2. Read [configuration](references/configuration.md) before deciding preservation, archive, and apply behavior.
3. Run `scripts/sync_skills.ps1` without `-Apply` first. Treat dry-run output as the operation plan.
4. Review `missing`, `mismatch`, `extra`, `archived`, and `preserved` actions with the user unless the user already authorized applying the exact class of changes.
5. Apply only with explicit authorization by rerunning the same command with `-Apply`.
6. After apply, rerun dry-run. Completion requires no unexpected `missing`, `mismatch`, or unpreserved `extra` entries.
7. Before claiming completion, use [validation](references/validation.md) to report evidence and gaps.

## Script

Use PowerShell for Windows skill roots:

```powershell
.\skill-lifecycle-sync\scripts\sync_skills.ps1 `
  -SourceRoot "C:\path\to\authoritative\skills" `
  -TargetRoot "C:\path\to\installed\skills" `
  -PreserveSkill "llm-wiki" `
  -AsJson
```

Apply only after reviewing the dry-run:

```powershell
.\skill-lifecycle-sync\scripts\sync_skills.ps1 `
  -SourceRoot "C:\path\to\authoritative\skills" `
  -TargetRoot "C:\path\to\installed\skills" `
  -PreserveSkill "llm-wiki" `
  -Apply `
  -AsJson
```

For multiple target roots, repeat `-TargetRoot` values in one command.

## Completion Gate

Report:

- source root and target roots;
- preserved skills and archive root;
- dry-run actions before apply;
- apply result, if any;
- final dry-run verification;
- any skipped or failed operation.

Do not say installs are synchronized if final verification still reports unexpected `missing`, `mismatch`, or unpreserved `extra` entries.

## Related

- [configuration](references/configuration.md)
- [validation](references/validation.md)

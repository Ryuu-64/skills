---
name: skill-lifecycle-sync
description: "Use when auditing or synchronizing local Agent/Codex skill installation directories against an already selected authoritative local source. Produces dry-run diffs, preserves explicit exceptions, detects drift, archives retired skills, applies authorized changes, and verifies the resulting state. Prefer skill-installer when the source still needs remote or curated installation, skill-creator for scaffolding or implementing an approved skill specification, and skill-writing for responsibility, routing, protocol, or validation judgments."
compatibility: "Requires Python 3.9 or newer; supports Windows and macOS. PowerShell is an optional Windows launcher, not the synchronization core."
metadata:
  version: "0.2.0"
  source: "Original by Ryuu"
---

# Skill Lifecycle Sync

Synchronize local skill installation surfaces from one confirmed authoritative skill repository. This skill governs local lifecycle operations only: inventory, dry-run, mirror, archive, exception preservation, drift detection, and verification reporting.

## Boundary First

Use this skill only when the user wants to align one or more local skill directories with an already selected source root.

Do not use it for adjacent work:

- Remote or curated installation belongs to `skill-installer`.
- Creating or scaffolding skill files, and implementing an already approved skill specification, belongs to `skill-creator`.
- Judging whether a skill should exist, how it should route, or whether it is validated belongs to `skill-writing`.
- Committing, pushing, or release cleanup belongs to the repository Git workflow.
- Plugin, MCP server, package manager, or system dependency lifecycle is out of scope.

If the source root or target root is unclear, stop and ask for the missing path. Do not infer target directories from platform defaults when the operation could move, overwrite, or archive files.

## Required Order

1. Confirm the authoritative source root and every target install root. A skill root contains direct child directories with `SKILL.md`.
2. Read [configuration](references/configuration.md) before deciding preservation, archive, and apply behavior.
3. Run [sync_skills.py](scripts/sync_skills.py) without `--apply` first. Treat dry-run output as the operation plan.
4. Review `missing`, `mismatch`, `extra`, `archived`, and `preserved` actions with the user unless the user already authorized applying the exact class of changes.
5. Apply only with explicit authorization by rerunning the same command with `--apply`.
6. After apply, rerun dry-run. Completion requires no unexpected `missing`, `mismatch`, or unpreserved `extra` entries.
7. Before claiming completion, use [validation](references/validation.md) to report evidence and gaps.

## Script

macOS:

```bash
python3 skill-lifecycle-sync/scripts/sync_skills.py \
  --source-root "/path/to/authoritative/skills" \
  --target-root "$HOME/.codex/skills" \
  --preserve-skill "llm-wiki" \
  --json
```

Windows:

```powershell
py -3 skill-lifecycle-sync\scripts\sync_skills.py `
  --source-root "C:\path\to\authoritative\skills" `
  --target-root "$HOME\.codex\skills" `
  --preserve-skill "llm-wiki" `
  --json
```

The optional [PowerShell launcher](scripts/sync_skills.ps1) translates the legacy parameter names to the same Python core. For multiple target roots, repeat `--target-root`.

After reviewing the exact dry-run actions, add `--apply`; then remove `--apply` and rerun the identical command for final verification.

## Completion Gate

Report:

- source root and target roots;
- platform, Python version, and exact command;
- preserved skills and archive root;
- dry-run actions before apply;
- apply result, if any;
- final dry-run verification;
- any skipped or failed operation.

Do not say installs are synchronized if final verification still reports unexpected `missing`, `mismatch`, or unpreserved `extra` entries. Do not claim Windows and macOS validation from evidence collected on only one operating system.

## Related

- [configuration](references/configuration.md)
- [validation](references/validation.md)

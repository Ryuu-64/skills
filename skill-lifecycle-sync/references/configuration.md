# Configuration

`skill-lifecycle-sync` requires explicit local paths because it may move or overwrite files when `-Apply` is used.

## Inputs

- `SourceRoot`: authoritative skill repository root. Its direct child directories containing `SKILL.md` are mirrored.
- `TargetRoot`: one or more active skill installation roots to audit or synchronize.
- `PreserveSkill`: local exceptions that must remain active even when absent from the source root.
- `ArchiveRoot`: optional archive base. If omitted, each target uses `.archived-source-skills/<timestamp>` under that target.
- `Apply`: changes filesystem state. Without it, the script only reports a plan.

## Classification

The script classifies target state as:

- `synced`: source and target skill fingerprints match.
- `missing`: source skill is absent from target.
- `mismatch`: source and target have the same skill name but different file fingerprints.
- `extra`: target active skill is not in source and not preserved.
- `preserved`: target active skill is not in source but was explicitly preserved.
- `archived`: extra active skill was moved to archive during apply.

Directories whose names start with `.` are ignored as active skills. This keeps local archive folders out of the active surface.

## Safety Rules

- Always dry-run before apply.
- Never delete extras directly; archive them.
- Never modify source root.
- Never archive a skill listed in `PreserveSkill`.
- Never claim synchronization from apply output alone; rerun dry-run after apply.
- Treat symlinked skill directories as active target entries. Applying a mirror may replace a target symlink with a copied directory.

## Recommended Defaults

Use a single authoritative source root and keep installed surfaces as generated outputs. If a skill is intentionally maintained outside the source root, add it to `PreserveSkill` and explain why in the final report.

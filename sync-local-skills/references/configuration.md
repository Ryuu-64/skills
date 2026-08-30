# Configuration

`sync-local-skills` requires explicit local paths because `--apply` moves active directories and promotes verified replacements.

## Inputs

- `--source-root`: authoritative skill repository root. Its direct child directories containing `SKILL.md` are mirrored.
- `--target-root`: repeat for one or more active skill installation roots.
- `--all`: process the whole source. This is the default when no scope argument is given.
- `--skill`: repeat only for skills explicitly named by the user. It cannot be combined with `--all`.
- `--preserve-skill`: repeat for local exceptions that must remain active even when absent from the source root.
- `--archive-root`: optional shared archive base. Each target receives a distinct hashed subdirectory. If omitted, each target uses `.archived-source-skills/<run-id>` under that target.
- `--apply`: changes filesystem state. Without it, the script only reports a plan.
- `--json`: emits the versioned JSON report.

## Classification

The script classifies target state as:

- `synced`: source and target skill fingerprints match.
- `missing`: source skill is absent from target.
- `mismatch`: source and target have the same skill name but different file fingerprints.
- `extra`: target active skill is not in source and not preserved.
- `preserved`: target active skill is not in source but was explicitly preserved.
- `archived`: extra active skill was moved to archive during apply.

When `--skill` is present, only those source skills are classified. Other target entries are not classified as `extra` or `preserved` and are never archived.

Directories whose names start with `.` are ignored as active skills. This keeps local archive folders out of the active surface.

Fingerprints use POSIX-normalized relative paths and file bytes, ignore `.git`, and record symlink targets without following them. Permission bits are not part of the cross-platform content fingerprint.

## Safety Rules

- Always dry-run before apply.
- Never delete an active skill directly; archive mismatch and extra states.
- Never modify source root.
- Never archive a skill listed in `PreserveSkill`.
- Never infer a selective scope. Use `--skill` only for names the user supplied.
- Reject a selected name that is absent from the source root.
- Never claim synchronization from apply output alone; rerun dry-run after apply.
- Reject source/target equality or nesting, nested target roots, archive roots inside source, cross-filesystem archives, and skill names that collide by case.
- Reject a symlinked authoritative source skill. Treat a target symlink as an active entry, fingerprint the link itself, and archive the link without following it.
- For missing/mismatch, copy to a hidden sibling stage and verify its fingerprint before changing the active path.
- For mismatch, atomically move the old target to archive, promote the verified stage, and restore the old target if promotion fails.

## Recommended Defaults

Default to the whole source. Use selective scope only when the user names one or more skills. In whole-source mode, add intentional target-only exceptions to `PreserveSkill`.

# Validation

Validation evidence is layered.

## Before Apply

The dry-run must show:

- every source skill as `synced`, `missing`, or `mismatch`;
- every target-only active skill as `extra` or `preserved`;
- no archive or copy operation has run.

If the dry-run includes unexpected entries, stop and ask whether to preserve, archive, or fix the source before applying.

## After Apply

Rerun dry-run with the same `SourceRoot`, `TargetRoot`, and `PreserveSkill`.

Completion requires:

- no unexpected `missing`;
- no unexpected `mismatch`;
- no unexpected `extra`;
- preserved skills are still active;
- archived skills are no longer active in the target root;
- source root fingerprint is unchanged if it was checked before apply.

## Skill Validation Cases

Minimum cases for future behavior validation:

- routes for syncing a local skill repo to an install root;
- routes for auditing stale or drifted active skills;
- rejects remote GitHub skill install requests in favor of `skill-installer`;
- rejects creating a new skill in favor of `skill-creator`;
- rejects responsibility/routing review in favor of `skill-writing`;
- dry-run reports missing, mismatch, extra, preserved;
- apply archives extra skills rather than deleting them;
- final verification blocks completion if mismatch remains.

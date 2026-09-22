# Validation

Validation evidence is layered.

## Before Apply

With `--all` (the default), the dry-run must show:

- every source skill as `synced`, `missing`, or `mismatch`;
- every target-only active skill as `extra` or `preserved`;
- no archive or copy operation has run.

With `--skill`, it must show only the named source skills. Unselected target entries must not appear as `extra` or `preserved`.

If the dry-run includes unexpected entries, stop and ask whether to preserve, archive, or fix the source before applying.

## After Apply

Rerun dry-run with the same source, targets, selected skills, and preserve list.

Completion requires:

- no unexpected `missing`;
- no unexpected `mismatch`;
- no unexpected `extra`;
- preserved skills are still active;
- archived skills are no longer active in the target root;
- source root fingerprint is unchanged if it was checked before apply.

## Platform Matrix

For Windows and macOS, retain evidence for:

- dry-run zero writes with spaces and Unicode paths;
- missing/mismatch/extra/preserved classification;
- verified staging, archive, promote, and rollback;
- case-only name conflicts;
- source and target symlink policy;
- nested and cross-filesystem path rejection;
- multiple targets and archive collision avoidance.
- default whole-source scope and repeated `--skill` selection.

If one platform has not executed the checks, mark that platform `unknown` and block the corresponding compatibility claim.

# Validation

Validation evidence is layered.

## Script Tests

Run the same public CLI test suite on every declared platform:

```bash
python3 -m unittest discover -s sync-local-skills/tests -v
```

A macOS pass proves only macOS; a Windows pass proves only Windows. Record OS, Python version, command, exit code, and skipped tests.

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

If one platform has not executed the suite, mark that platform `unknown` and block the corresponding compatibility claim.

## Skill Behavior Cases

The isolated behavior suite must prove:

- routes for syncing a local skill repo to an install root;
- routes for auditing stale or drifted active skills;
- rejects remote GitHub skill install requests in favor of `skill-installer`;
- rejects creating a new skill in favor of `skill-creator`;
- rejects responsibility/routing review in favor of `skill-writing`;
- dry-run reports missing, mismatch, extra, preserved;
- explicit skill selection does not classify or archive unselected target entries;
- apply stages and verifies mismatch replacements, archives old/extra skills, and restores the old target on promotion failure;
- refuses to infer Windows support from macOS-only evidence or the reverse;
- final verification blocks completion if mismatch remains.

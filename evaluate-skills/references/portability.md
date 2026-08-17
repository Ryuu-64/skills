# Portability

Load this reference when paths or platform claims matter.

## Inputs

- Accept a repository Skill, installed Skill, or standalone directory.
- Do not require Git metadata.
- Resolve target, evals, comparison, and artifact paths before execution.
- Require artifacts outside every evaluation input and reject containment in
  either direction.
- Refuse to overwrite an existing generated dataset or `benchmark.json`.
- Reject symlinks in hashed evaluation inputs rather than silently following
  files outside the declared snapshot.

## Read-only guarantee

Hash target, evals, and comparison inputs before and after behavior execution.
The evaluator writes only to the caller-selected artifact directory. Harbor
copies the Skill into its sandbox through `--skill`; the evaluator does not
install or modify it.

Judge credentials stay in the caller's environment. Reports contain only the
requested variable names and whether each was present, never their values.

## Canonical hashing

Hash every regular file as a sorted POSIX relative path and raw file bytes. Do
not include an absolute root, temporary path, host separator, or directory
enumeration order in a tree digest.

## Platform claims

Python 3.11+ is the portable deterministic runtime. Harbor behavior requires a
supported Harbor installation and environment provider. Passing on one host
proves that host only; report untested operating systems as `unknown`.

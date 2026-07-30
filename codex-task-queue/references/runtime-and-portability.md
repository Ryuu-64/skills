# Runtime and Portability

Read this reference before running the selector or making a platform-support
claim.

## Supported Contract

- runtime: Python 3.9 or newer, standard library only;
- validated platform: macOS;
- validated filesystem: local temporary filesystem with spaces and Unicode;
- operation: read-only queue identity, validation, and selection.

Linux, Windows, network shares, case-insensitive collision behavior across
platforms, and shared multi-host queue coordination are `unknown`. The Python
implementation may be portable, but that inference is not execution evidence.

## Filesystem Safety

The selector:

- requires one exact existing directory;
- rejects a symlink queue root and symlink item/control files;
- reads only top-level `*.task.md` and optional `pinned-next.json`;
- does not recurse, write, rename, archive, lock, or change permissions;
- limits a queue to 256 item files;
- limits each item to 256 KiB and the pinned file to 64 KiB;
- reads UTF-8 and emits JSON;
- treats malformed pinned metadata as a command failure;
- reports malformed items as nondispatchable without editing them.

The selector returns absolute local paths for immediate orchestration. Do not
publish or copy those paths into public documentation. Persist only the
minimum local source reference needed for the orchestrator checkpoint.

## State Boundary

The queue directory is desired-work input, not the live runtime database.
Never add worker handles, claims, leases, retry counters, or external
side-effect acknowledgements to queue item frontmatter.

Use the orchestrator checkpoint for:

- goal status;
- active and completed exact item versions;
- attempts, claims, handles, and leases;
- budgets, reviews, evidence, and reconciliation;
- external-effect intent and acknowledgement.

The selector does not lock the queue. If an item changes between selection and
dispatch, its input digest no longer matches and execution must stop or
supersede the old goal through explicit reconciliation.

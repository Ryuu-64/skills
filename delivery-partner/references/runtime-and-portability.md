# Runtime and Portability

Load this reference before creating state files or making a platform-support
claim.

## Host-Neutral Contract

Delivery Partner requires only host file operations that can:

- read an exact file;
- create an exact directory;
- write or replace one exact file atomically; and
- compute SHA-256 for a task file or non-Git candidate.

It does not require Python, SQLite, a shell, pipelines, executable wrappers,
or platform-specific command syntax. The state protocol uses logical
filenames and Markdown content; the host resolves native path separators.

If the host cannot prove atomic single-file replacement, keep the activation
planning-only or stop before delegated effects.

## Filesystem Boundaries

- Use exact roots supplied by the user, project configuration, or authorized
  automation.
- Keep desired-work input and Delivery state in separate directories.
- Do not use a shared network directory or several coordinators for one goal.
- Reject symlink, junction, alias, or case-collision uncertainty instead of
  assuming two paths are independent.
- Compare repository-relative allowed paths case-insensitively.
- Never encode host task IDs, user names, absolute paths, or candidate strings
  directly as filenames; use local `RES-NNN`/`W-NNN`/`R-NNN` IDs and the safe
  candidate mapping defined in [State files](state-files.md).

## Platform Evidence

The format is designed to be host-neutral, but design is not execution
evidence. Record filesystem behavior separately for macOS and Windows,
including paths with spaces and Unicode, case collisions, symlinks/junctions,
atomic replacement, and failure without partial records.

Until those checks run on the exact platform, report its behavior as
`unknown`.

# Runtime and Cross-Platform Portability

When a skill directly runs or distributes scripts or system commands, or modifies the filesystem, cross-platform portability is a design input rather than a note added after implementation. An explicit commitment to Windows, macOS, and Linux is cross-platform support. Do not call an entire skill "platform-independent." Use host-platform-independent or platform-independent only for a local mechanism that must not vary with the host OS, `Path` flavor, or path representation.

## Freeze the support contract first

Every Python script distributed by skill-writing is pinned to **Python 3.14.6**.
This is neither a minimum version nor a compatibility range: 3.14.6 is the only supported version. Every public entry point must check the complete major/minor/patch version before validation, model calls, or filesystem operations. On mismatch, stop immediately and report both the required and observed versions. Resolution of `python3` or `python3.14` by the shell does not replace this check. PyYAML must be installed into the same Python 3.14.6 environment.

Before implementation, state:

- the supported operating systems and minimum versions; list Windows, macOS, and Linux separately, mark an unevidenced platform `unknown`, and do not include it by default;
- the required runtime, shell, system commands, and installation prerequisites on each platform;
- the public behavior shared across platforms and the platform differences that genuinely require an adapter;
- which path, case, Unicode, whitespace, newline, permission, symlink/junction, atomic-replacement, and rollback semantics affect the skill.

A generic description does not automatically promise cross-platform support, but it also cannot rest on an undisclosed single-platform implementation. Only two paths are valid:

1. Narrow `description` or `compatibility` to platforms that are implemented and verified.
2. Preserve the multi-platform scope, provide a portable core or explicit adapters, and verify each platform.

If a bundled script is merely an optional helper, state the public path that works without it. Otherwise the script remains a runtime dependency.

## Implementation choices

Prefer a runtime available on every target platform and one public interface. Keep platform wrappers thin: they should only launch the common core and must not duplicate business rules.

For filesystem changes, default to:

1. produce a deterministic plan in dry-run mode;
2. write to a temporary sibling;
3. validate the temporary artifact;
4. move the old target into a recoverable archive;
5. promote the temporary artifact;
6. on failure, restore the old target and report incomplete status.

Do not implement updates by deleting the target first and then copying the source. After resolving paths, reject dangerous topologies in which source and target are identical, one contains the other, or the archive falls inside the source.

## Host-platform-independent canonical hashing

Whenever a directory, package, or snapshot hash is persisted, compared across runs, or recorded in a baseline, use canonical POSIX relative-path serialization and sorting under one byte-level contract:

1. Enumerate files from the declared logical root and apply explicit, stable include/exclude rules. The hash payload must not contain drive letters, absolute roots, or host temporary paths.
2. Compute each path relative to the root, then serialize it with `relative_path.as_posix()` into a canonical `/`-delimited string. Reject absolute paths and root-escaping `..`. Do not write `str(Path)` or host separators into the payload.
3. Preserve path spelling, case, and Unicode code points exactly. Do not case-fold or normalize Unicode. Encode canonical path strings as UTF-8. A cross-platform package must not depend on case-colliding filenames that a target platform cannot represent simultaneously.
4. Sort by the canonical POSIX relative-path string before reading and hashing files. Never use direct `sorted(Path)`, enumeration order, or host-filesystem comparison semantics.
5. Feed each item into the directory/package SHA-256 as `path_utf8 + NUL + lowercase_ascii_sha256(raw_file_bytes) + NUL`. Hash file content as raw bytes without text decoding, newline conversion, or Unicode normalization. The empty set uses the standard SHA-256 empty payload.
6. Content bytes are contractual, so LF and CRLF are real content differences. The repository must use precise `.gitattributes` rules to pin participating tracked text types to LF and must avoid marking binary files as text. The hashing implementation must not silently normalize EOL to hide drift.

Windows/POSIX `PurePath` representations, fixed manifests, and raw-byte fixtures may prove this local mechanism host-platform-independent. That deterministic regression evidence proves only the normalization property; it does not replace fresh executable evidence on any target platform.

## Cross-platform test and evidence matrix

Record the following for every platform claimed as supported:

| Platform | runtime/shell | Happy path | Failure path | Filesystem semantics | Outcome |
| --- | --- | --- | --- | --- | --- |
| Windows | actual version | command + exit | command + exit | path/case/junction/replace | pass/fail/unknown |
| macOS | actual version | command + exit | command + exit | path/case/symlink/permission | pass/fail/unknown |
| Linux | actual version | command + exit | command + exit | path/case/symlink/permission | pass/fail/unknown |

Minimum coverage:

- zero writes during dry-run;
- missing, mismatch, extra, and preserved states;
- paths containing spaces and Unicode;
- platform separators and case collisions;
- symlink/junction behavior or an explicit rejection policy;
- recovery after failure during copy, validation, archive, or promotion;
- conflicts across multiple targets and archives;
- unchanged source fingerprint before and after apply.

The same cross-platform test may be reused, but it must execute on every claimed platform. Each platform needs fresh command, exit-code, happy-path, and meaningful failure-path evidence. If any item is missing, that platform remains `unknown`. Cases YAML, deterministic regression evidence for host-platform-independent canonical hashing, results from another platform, static code inspection, or a claim that the runtime is theoretically portable cannot replace execution evidence from the target platform.

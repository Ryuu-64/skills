# Portability

Load this reference when the target, suite, or artifact directory is outside a
repository, or when reporting cross-platform support.

## Runtime

The bundled Python entry points require Python 3.11 or newer and PyYAML in the
same interpreter environment. Harbor behavior runs additionally require the
Harbor CLI, Docker, and the selected Agent or model credentials. These external
dependencies are declared requirements, not bundled implementations.

The deterministic core uses `pathlib`, argument arrays, UTF-8 text, and raw-byte
hashes. It does not require Bash, Git, or a particular repository layout. Git
identity is optional receipt metadata and is reported as `unknown` when absent.

## Path and write boundary

- Resolve the exact target, suite, and artifact paths before execution.
- Require the artifact directory to be outside the target. Reject either path
  containing the other.
- Reject symlinks in copied target and suite trees. This avoids evaluating
  undeclared files outside the snapshot.
- Copy target, suite, adjacent skills, and the evaluator runtime into an
  artifact-owned workspace. Harbor runs only against that workspace.
- Hash the original target before and after validation or behavior execution.
  A changed target blocks the result.
- Never use direct path-string equality to decide file identity. Resolve paths
  for containment and use filesystem identity semantics where aliasing matters.

Artifacts are intentionally retained at the caller-selected location for
review. A pre-existing `workspace` child is rejected rather than overwritten.

## Canonical hashing

Persist directory hashes with canonical POSIX relative paths, sorted by that
serialized path. Hash each entry as `path_utf8 + NUL + file_sha256 + NUL` and
hash file contents as raw bytes. Do not include absolute roots, drive letters,
temporary paths, host separators, or enumeration order. Preserve path spelling,
case, Unicode code points, and line endings; those are contractual bytes.

## Evidence claims

Report only the host that actually executed. Passing deterministic tests on one
host proves the tested path and hashing properties on that host; it does not
prove Windows, macOS, and Linux execution. An untested platform remains
`unknown` until a fresh command, exit code, happy path, and meaningful failure
path are recorded there.

Minimum portable coverage includes:

- a standalone target outside Git;
- paths containing spaces and Unicode;
- target unchanged before and after execution;
- artifacts outside the target;
- missing target, invalid suite, symlink, and unsafe containment failures;
- canonical hashing of raw bytes and POSIX relative paths.

"""Stable hashing for read-only skill evaluation."""

from __future__ import annotations

import hashlib
from pathlib import Path


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_tree(root: Path) -> str:
    """Hash every regular file using canonical POSIX relative paths."""
    root = root.resolve()
    digest = hashlib.sha256()
    if not root.exists():
        return digest.hexdigest()
    if not root.is_dir():
        raise ValueError(f"tree root must be a directory: {root}")
    files: list[tuple[str, Path]] = []
    for path in root.rglob("*"):
        if path.is_symlink():
            raise ValueError(f"symlinks are unsupported in evaluation inputs: {path}")
        if path.is_file():
            files.append((path.relative_to(root).as_posix(), path))
    for relative, path in sorted(files):
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        digest.update(sha256_file(path).encode("ascii"))
        digest.update(b"\0")
    return digest.hexdigest()

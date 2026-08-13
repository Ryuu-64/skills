"""Import task-local verifier modules without changing the process permanently."""

from __future__ import annotations

import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def task_tests_import_scope(tests_dir: Path) -> Iterator[None]:
    """Make modules at the task tests root importable for one verifier run."""

    original_path = sys.path.copy()
    sys.path.insert(0, str(tests_dir.resolve()))
    try:
        yield
    finally:
        sys.path[:] = original_path

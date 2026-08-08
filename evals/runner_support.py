"""Compatibility import for runners not yet migrated to the shared engine."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


_SOURCE = (
    Path(__file__).resolve().parents[1]
    / "skill-writing"
    / "scripts"
    / "runner_support.py"
)
if str(_SOURCE.parent) not in sys.path:
    sys.path.insert(0, str(_SOURCE.parent))
_SPEC = importlib.util.spec_from_file_location(__name__, _SOURCE)
if _SPEC is None or _SPEC.loader is None:
    raise ImportError(f"cannot load shared runner support: {_SOURCE}")
_MODULE = importlib.util.module_from_spec(_SPEC)
sys.modules[__name__] = _MODULE
_SPEC.loader.exec_module(_MODULE)

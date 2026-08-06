#!/usr/bin/env python3
"""Run the skill-validation command."""

from runtime_contract import require_python_runtime
from skill_validation.cli import main


if __name__ == "__main__":
    require_python_runtime()
    raise SystemExit(main())

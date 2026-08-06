#!/usr/bin/env python3
"""Run the shared declarative skill-evaluation command."""

from eval_runner.runner import main
from runtime_contract import require_python_runtime


if __name__ == "__main__":
    require_python_runtime()
    raise SystemExit(main())

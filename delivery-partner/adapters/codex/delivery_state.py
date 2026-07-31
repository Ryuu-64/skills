#!/usr/bin/env python3
"""Codex adapter entry point for the host-neutral Delivery state CLI."""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
from typing import Optional, Sequence


SCRIPT_ROOT = Path(__file__).resolve().parents[2] / "scripts"
sys.path.insert(0, str(SCRIPT_ROOT))

from delivery_state import main as core_main  # noqa: E402


def has_state_root(arguments: Sequence[str]) -> bool:
    return any(
        argument == "--state-root" or argument.startswith("--state-root=")
        for argument in arguments
    )


def main(argv: Optional[Sequence[str]] = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    if has_state_root(arguments):
        return core_main(arguments)

    codex_home = os.environ.get("CODEX_HOME")
    if not codex_home:
        print(
            json.dumps(
                {
                    "ok": False,
                    "error": "STATE_ROOT_REQUIRED",
                    "message": (
                        "Codex adapter requires CODEX_HOME or explicit "
                        "--state-root"
                    ),
                },
                sort_keys=True,
                separators=(",", ":"),
            ),
            file=sys.stderr,
        )
        return 2

    state_root = Path(codex_home).expanduser().resolve() / "orchestrator"
    return core_main(["--state-root", str(state_root), *arguments])


if __name__ == "__main__":
    raise SystemExit(main())

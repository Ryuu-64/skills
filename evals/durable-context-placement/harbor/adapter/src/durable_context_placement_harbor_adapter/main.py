from __future__ import annotations

import argparse
from pathlib import Path

from .adapter import DurableContextSyncHarborAdapter


REPO = Path(__file__).resolve().parents[6]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cases",
        type=Path,
        default=REPO / "evals/durable-context-placement/cases.yaml",
    )
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--case-id", action="append", default=[])
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    generated, skipped, total = DurableContextSyncHarborAdapter(
        args.cases, args.output_dir
    ).run(case_ids=args.case_id or None, overwrite=args.overwrite)
    print(f"generated={generated} skipped={skipped} selected={total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

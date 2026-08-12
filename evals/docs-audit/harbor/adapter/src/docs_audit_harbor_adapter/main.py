from __future__ import annotations

import argparse
from pathlib import Path

from .adapter import DocsAuditAdapter


REPO = Path(__file__).resolve().parents[6]
DEFAULT_CASES = REPO / "evals/docs-audit/cases.yaml"
DEFAULT_OUTPUT = REPO / "evals/docs-audit/artifacts/generated-tasks"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate independent Harbor tasks from docs-audit cases"
    )
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--case-id", action="append", default=[])
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    adapter = DocsAuditAdapter(args.cases, args.output_dir)
    generated, skipped, selected = adapter.run(
        case_ids=args.case_id or None,
        overwrite=args.overwrite,
    )
    print(
        f"docs-audit tasks: generated={generated}, skipped={skipped}, "
        f"selected={selected}, output={args.output_dir}"
    )


if __name__ == "__main__":
    main()

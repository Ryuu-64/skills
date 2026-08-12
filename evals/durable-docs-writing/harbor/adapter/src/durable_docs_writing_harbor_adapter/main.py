from __future__ import annotations

import argparse
from pathlib import Path

from .adapter import DurableDocsWritingHarborAdapter


REPO = Path(__file__).resolve().parents[6]
DEFAULT_CASES = REPO / "evals/durable-docs-writing/cases.yaml"
DEFAULT_OUTPUT = REPO / "evals/durable-docs-writing/artifacts/generated-tasks"


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate durable-docs-writing Harbor tasks")
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--case-id", action="append", default=[])
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    adapter = DurableDocsWritingHarborAdapter(args.cases, args.output_dir)
    generated, skipped, selected = adapter.run(
        case_ids=args.case_id or None, overwrite=args.overwrite
    )
    print(
        f"durable-docs-writing tasks: generated={generated}, skipped={skipped}, "
        f"selected={selected}, output={args.output_dir}"
    )


if __name__ == "__main__":
    main()

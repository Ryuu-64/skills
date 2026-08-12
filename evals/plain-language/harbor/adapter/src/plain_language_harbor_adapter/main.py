from __future__ import annotations

import argparse
from pathlib import Path

from .adapter import PlainLanguageAdapter


REPO = Path(__file__).resolve().parents[6]
DEFAULT_CASES = REPO / "evals/plain-language/cases.yaml"
DEFAULT_OUTPUT = REPO / "evals/plain-language/artifacts/generated-tasks"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate independent Harbor tasks from plain-language cases"
    )
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--case-id", action="append", default=[])
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    adapter = PlainLanguageAdapter(args.cases, args.output_dir)
    generated, skipped, selected = adapter.run(
        case_ids=args.case_id or None,
        overwrite=args.overwrite,
    )
    print(
        f"plain-language tasks: generated={generated}, skipped={skipped}, "
        f"selected={selected}, output={args.output_dir}"
    )


if __name__ == "__main__":
    main()

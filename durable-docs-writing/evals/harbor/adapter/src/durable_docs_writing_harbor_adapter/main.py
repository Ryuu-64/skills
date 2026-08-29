from __future__ import annotations

from .adapter import DurableDocsWritingHarborAdapter, REPO
from harbor_case_adapter import run_adapter_cli


def main() -> int:
    return run_adapter_cli(
        DurableDocsWritingHarborAdapter,
        default_cases=REPO / "durable-docs-writing/evals/cases.yaml",
        default_output=REPO / "durable-docs-writing/evals/artifacts/generated-tasks",
        description="Generate durable-docs-writing Harbor tasks",
    )


if __name__ == "__main__":
    main()

from __future__ import annotations

from .adapter import DocsAuditAdapter, REPO
from harbor_case_adapter import run_adapter_cli


def main() -> int:
    return run_adapter_cli(
        DocsAuditAdapter,
        default_cases=REPO / "docs-audit/evals/cases.yaml",
        default_output=REPO / "docs-audit/evals/artifacts/generated-tasks",
        description="Generate docs-audit Harbor tasks",
    )


if __name__ == "__main__":
    main()

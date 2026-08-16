from __future__ import annotations

from .adapter import DocsAuditAdapter, REPO
from harbor_case_adapter import run_adapter_cli


def main() -> int:
    return run_adapter_cli(
        DocsAuditAdapter,
        default_cases=REPO / "evals/docs-audit/cases.yaml",
        default_output=REPO / "evals/docs-audit/artifacts/generated-tasks",
        description="Generate docs-audit Harbor tasks",
    )


if __name__ == "__main__":
    main()

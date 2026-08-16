from __future__ import annotations

from .adapter import DurableContextSyncHarborAdapter, REPO
from harbor_case_adapter import run_adapter_cli


def main() -> int:
    return run_adapter_cli(
        DurableContextSyncHarborAdapter,
        default_cases=REPO / "evals/durable-context-placement/cases.yaml",
        default_output=REPO / "evals/durable-context-placement/artifacts/generated-tasks",
        description="Generate durable-context-placement Harbor tasks",
    )


if __name__ == "__main__":
    raise SystemExit(main())

from __future__ import annotations

from .adapter import DurableContextSyncHarborAdapter, REPO
from harbor_case_adapter import run_adapter_cli


def main() -> int:
    return run_adapter_cli(
        DurableContextSyncHarborAdapter,
        default_cases=REPO / "durable-context-placement/evals/cases.yaml",
        default_output=REPO / "durable-context-placement/evals/artifacts/generated-tasks",
        description="Generate durable-context-placement Harbor tasks",
    )


if __name__ == "__main__":
    raise SystemExit(main())

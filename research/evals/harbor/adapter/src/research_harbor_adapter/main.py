from __future__ import annotations

from .adapter import REPO, ResearchHarborAdapter
from harbor_case_adapter import run_adapter_cli


def main() -> int:
    return run_adapter_cli(
        ResearchHarborAdapter,
        default_cases=REPO / "research/evals/cases.yaml",
        default_output=REPO / "research/evals/artifacts/generated-tasks",
        description="Generate research Harbor tasks",
    )


if __name__ == "__main__":
    main()

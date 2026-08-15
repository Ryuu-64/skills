from __future__ import annotations

from .adapter import REPO, SkillWritingHarborAdapter
from harbor_case_adapter import run_adapter_cli


def main() -> int:
    return run_adapter_cli(
        SkillWritingHarborAdapter,
        default_cases=REPO / "evals/skill-writing/cases.yaml",
        default_output=REPO / "evals/skill-writing/artifacts/generated-tasks",
        description="Generate skill-writing Harbor tasks",
    )


if __name__ == "__main__":
    raise SystemExit(main())

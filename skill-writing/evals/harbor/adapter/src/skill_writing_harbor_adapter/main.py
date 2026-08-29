from __future__ import annotations

from .adapter import REPO, SkillWritingHarborAdapter
from harbor_case_adapter import run_adapter_cli


def main() -> int:
    return run_adapter_cli(
        SkillWritingHarborAdapter,
        default_cases=REPO / "skill-writing/evals/cases.yaml",
        default_output=REPO / "skill-writing/evals/artifacts/generated-tasks",
        description="Generate skill-writing Harbor tasks",
    )


if __name__ == "__main__":
    raise SystemExit(main())

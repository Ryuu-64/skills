from __future__ import annotations

from .adapter import PlainLanguageAdapter, REPO
from harbor_case_adapter import run_adapter_cli


def main() -> int:
    return run_adapter_cli(
        PlainLanguageAdapter,
        default_cases=REPO / "evals/plain-language/cases.yaml",
        default_output=REPO / "evals/plain-language/artifacts/generated-tasks",
        description="Generate plain-language Harbor tasks",
    )


if __name__ == "__main__":
    main()

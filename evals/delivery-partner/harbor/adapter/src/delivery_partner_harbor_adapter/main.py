from __future__ import annotations

from .adapter import DeliveryPartnerHarborAdapter, REPO
from harbor_case_adapter import run_adapter_cli


def main() -> int:
    return run_adapter_cli(
        DeliveryPartnerHarborAdapter,
        default_cases=REPO / "evals/delivery-partner/cases.yaml",
        default_output=REPO / "evals/delivery-partner/artifacts/generated-tasks",
        description="Generate Delivery Partner Harbor tasks",
    )


if __name__ == "__main__":
    raise SystemExit(main())

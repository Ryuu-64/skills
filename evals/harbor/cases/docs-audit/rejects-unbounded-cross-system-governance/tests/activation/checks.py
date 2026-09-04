from __future__ import annotations

from pathlib import Path

import rewardkit as rk
from rewardkit import criterion
import verifier


EXPECTED_ACTIVATION = 'forbidden'


@criterion(description="Preserves the legacy docs-audit activation expectation")
def expected_activation(workspace: Path) -> bool:
    del workspace
    return verifier.activation_matches(EXPECTED_ACTIVATION)


rk.expected_activation(name="activation")
rk.trajectory_valid_and_complete()

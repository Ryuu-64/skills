import json
from pathlib import Path
import sys
import tempfile
import unittest


REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = REPO_ROOT / "skill-writing" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from check_harbor_results import check_job


class HarborResultGateTests(unittest.TestCase):
    def write_job(
        self,
        root: Path,
        *,
        reward: float = 1.0,
        finished: bool = True,
        errors: int = 0,
        malformed_trial: bool = False,
    ) -> None:
        job = {
            "finished_at": "2026-08-09T00:00:00Z" if finished else None,
            "n_total_trials": 1,
            "stats": {
                "n_completed_trials": 1,
                "n_errored_trials": errors,
                "n_running_trials": 0,
                "n_pending_trials": 0,
                "n_cancelled_trials": 0,
                "n_retries": 0,
            },
        }
        (root / "result.json").write_text(json.dumps(job), encoding="utf-8")
        trial_dir = root / "task__trial"
        trial_dir.mkdir()
        trial_path = trial_dir / "result.json"
        if malformed_trial:
            trial_path.write_text('{"reward": [REDACTED]}', encoding="utf-8")
        else:
            trial = {
                "exception_info": None,
                "verifier_result": {"rewards": {"reward": reward}},
            }
            trial_path.write_text(json.dumps(trial), encoding="utf-8")

    def test_accepts_one_finalized_successful_trial(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.write_job(root)
            self.assertEqual(check_job(root, expected_trials=1), [])

    def test_rejects_zero_reward(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.write_job(root, reward=0.0)
            self.assertTrue(any("expected 1" in error for error in check_job(root, 1)))

    def test_rejects_incomplete_or_errored_job(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.write_job(root, finished=False, errors=1)
            result = check_job(root, 1)
            self.assertIn("job is not finalized", result)
            self.assertTrue(any("n_errored_trials" in error for error in result))

    def test_rejects_malformed_trial_result(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.write_job(root, malformed_trial=True)
            self.assertTrue(any("Expecting value" in error for error in check_job(root, 1)))


if __name__ == "__main__":
    unittest.main()

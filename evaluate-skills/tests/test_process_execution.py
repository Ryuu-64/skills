from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = REPO_ROOT / "evaluate-skills" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from process_execution import run_process  # noqa: E402


class ProcessExecutionTests(unittest.TestCase):
    def test_subprocess_failure_is_preserved_in_receipt(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            result = run_process(
                [sys.executable, "-c", "import sys; print('broken'); sys.exit(7)"],
                Path(tmp),
                timeout=5,
            )

        self.assertEqual(result["status"], "fail")
        self.assertEqual(result["exit_code"], 7)
        self.assertIn("broken", result["stdout"])

    def test_subprocess_can_use_explicit_utf8_environment_and_decoder(self) -> None:
        environment = os.environ.copy()
        environment["PYTHONUTF8"] = "1"
        with tempfile.TemporaryDirectory() as tmp:
            result = run_process(
                [sys.executable, "-c", "print('• 中文')"],
                Path(tmp),
                timeout=5,
                environment=environment,
                output_encoding="utf-8",
            )

        self.assertEqual(result["status"], "pass")
        self.assertEqual(result["stdout"].strip(), "• 中文")

    def test_subprocess_timeout_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            result = run_process(
                [sys.executable, "-c", "import time; time.sleep(10)"],
                Path(tmp),
                timeout=0.01,
            )

        self.assertEqual(result["status"], "timeout")
        self.assertIsNone(result["exit_code"])

    def test_subprocess_timeout_normalizes_partial_bytes_and_bounds_every_drain(self) -> None:
        class Stream:
            def close(self) -> None:
                pass

        class StubbornProcess:
            def __init__(self) -> None:
                self.stdout = Stream()
                self.stderr = Stream()
                self.returncode = None
                self.timeouts: list[float] = []
                self.killed = False

            def communicate(self, *, timeout: float):
                self.timeouts.append(timeout)
                if len(self.timeouts) == 1:
                    raise subprocess.TimeoutExpired(
                        ["fake"],
                        timeout,
                        output=b"partial-out\n",
                        stderr=b"partial-err\n",
                    )
                if len(self.timeouts) == 2:
                    raise subprocess.TimeoutExpired(
                        ["fake"],
                        timeout,
                        output=b"drain-out\n",
                        stderr=b"drain-err\n",
                    )
                return b"final-out\n", b"final-err\n"

            def kill(self) -> None:
                self.killed = True

        process = StubbornProcess()
        with patch("process_execution.subprocess.Popen", return_value=process), patch(
            "process_execution._kill_process_tree"
        ):
            result = run_process(["fake"], Path.cwd(), timeout=0.01)

        self.assertEqual(result["status"], "timeout")
        self.assertEqual(process.timeouts, [0.01, 5.0, 1.0])
        self.assertTrue(process.killed)
        self.assertIn("partial-out", result["stdout"])
        self.assertIn("final-out", result["stdout"])


if __name__ == "__main__":
    unittest.main()

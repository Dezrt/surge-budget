import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

from surge_budget.cli import EXIT_BLOCKED, EXIT_FITS, main

ROOT = Path(__file__).resolve().parents[1]


class CliTests(unittest.TestCase):
    def test_tight_quota_returns_blocked_exit_code(self) -> None:
        output = StringIO()
        with redirect_stdout(output):
            code = main(
                [
                    "--current",
                    str(ROOT / "examples/current-deployment.yaml"),
                    "--candidate",
                    str(ROOT / "examples/candidate-deployment.yaml"),
                    "--quota",
                    str(ROOT / "examples/quota-tight.yaml"),
                ]
            )

        self.assertEqual(code, EXIT_BLOCKED)
        self.assertIn("не хватает 500m CPU", output.getvalue())

    def test_safe_quota_returns_json(self) -> None:
        output = StringIO()
        with redirect_stdout(output):
            code = main(
                [
                    "--current",
                    str(ROOT / "examples/current-deployment.yaml"),
                    "--candidate",
                    str(ROOT / "examples/candidate-deployment.yaml"),
                    "--quota",
                    str(ROOT / "examples/quota-safe.yaml"),
                    "--output",
                    "json",
                ]
            )

        payload = json.loads(output.getvalue())
        self.assertEqual(code, EXIT_FITS)
        self.assertTrue(payload["fits"])
        self.assertEqual(payload["max_surge"], 2)

    def test_missing_file_returns_error(self) -> None:
        error = StringIO()
        with redirect_stderr(error):
            code = main(
                [
                    "--current",
                    "missing.yaml",
                    "--candidate",
                    "missing.yaml",
                    "--quota",
                    "missing.yaml",
                ]
            )

        self.assertEqual(code, 1)
        self.assertIn("файл не найден", error.getvalue())


if __name__ == "__main__":
    unittest.main()


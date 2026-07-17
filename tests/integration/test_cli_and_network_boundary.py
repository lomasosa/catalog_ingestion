from __future__ import annotations

import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tests.support import PROJECT_ROOT, run_pipeline


class CliAndNetworkBoundaryTests(unittest.TestCase):
    def test_pipeline_runs_when_socket_connections_are_blocked(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(socket.socket, "connect", side_effect=AssertionError("network connection attempted")), patch.object(
                socket,
                "create_connection",
                side_effect=AssertionError("network connection attempted"),
            ):
                result = run_pipeline(Path(directory))
            self.assertEqual(result.summary["counts"]["offers"], 10)

    def test_cli_demo_emits_machine_readable_summary(self):
        with tempfile.TemporaryDirectory() as directory:
            environment = dict(os.environ)
            environment["PYTHONPATH"] = str(PROJECT_ROOT / "src")
            completed = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "catalog_ingestion",
                    "demo",
                    "--output",
                    directory,
                ],
                cwd=PROJECT_ROOT,
                env=environment,
                check=True,
                capture_output=True,
                text=True,
            )
            payload = json.loads(completed.stdout)
            self.assertEqual(payload["command"], "demo")
            self.assertEqual(payload["summary"]["counts"]["catalog_items"], 7)
            self.assertFalse(str(payload["run_ref"]).startswith("/"))

    def test_cli_has_no_external_input_argument(self):
        environment = dict(os.environ)
        environment["PYTHONPATH"] = str(PROJECT_ROOT / "src")
        completed = subprocess.run(
            [sys.executable, "-m", "catalog_ingestion", "demo", "--help"],
            cwd=PROJECT_ROOT,
            env=environment,
            check=True,
            capture_output=True,
            text=True,
        )
        self.assertNotIn("--url", completed.stdout)
        self.assertNotIn("--input", completed.stdout)
        self.assertNotIn("--fixture-root", completed.stdout)


if __name__ == "__main__":
    unittest.main()

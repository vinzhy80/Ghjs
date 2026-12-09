import os
import subprocess
import unittest
from unittest.mock import patch

from engine import operator


TOKEN = "B" * 43


class BridgeCliTokenHandoffTests(unittest.TestCase):
    def setUp(self):
        self.old_token = operator._BRIDGE_CLI_TOKEN
        self.old_read = operator._BRIDGE_CLI_TOKEN_READ
        operator._BRIDGE_CLI_TOKEN = None
        operator._BRIDGE_CLI_TOKEN_READ = False

    def tearDown(self):
        operator._BRIDGE_CLI_TOKEN = self.old_token
        operator._BRIDGE_CLI_TOKEN_READ = self.old_read

    def test_reads_token_from_dedicated_pipe_and_caches_it(self):
        read_fd, write_fd = os.pipe()
        try:
            os.write(write_fd, (TOKEN + "\n").encode("ascii"))
            os.close(write_fd)
            write_fd = -1
            self.assertEqual(operator._read_bridge_cli_token(read_fd), TOKEN)
            self.assertEqual(operator._read_bridge_cli_token(read_fd), TOKEN)
        finally:
            os.close(read_fd)
            if write_fd >= 0:
                os.close(write_fd)

    def test_rejects_missing_or_malformed_token(self):
        read_fd, write_fd = os.pipe()
        try:
            os.write(write_fd, b"not-a-token\n")
            os.close(write_fd)
            write_fd = -1
            self.assertIsNone(operator._read_bridge_cli_token(read_fd))
        finally:
            os.close(read_fd)
            if write_fd >= 0:
                os.close(write_fd)

    def test_run_studio_cli_refuses_without_delegated_token(self):
        with patch.object(operator, "_read_bridge_cli_token", return_value=None), patch.object(
            operator.subprocess, "run"
        ) as run:
            result = operator.execute_local_tool("run_studio_cli", {"args": ["project", "list"]}, {})
        self.assertIn("Kanal autentikasi Bridge tidak tersedia", result)
        run.assert_not_called()

    def test_run_studio_cli_delegates_token_only_to_cli_child_environment(self):
        completed = subprocess.CompletedProcess(["python"], 0, '{"status":"ok"}', "")
        captured = {}
        def fake_run(command, **kwargs):
            captured.update(kwargs)
            return completed

        with patch.object(operator, "_read_bridge_cli_token", return_value=TOKEN), patch.object(
            operator.subprocess, "run", side_effect=fake_run
        ):
            result = operator.execute_local_tool("run_studio_cli", {"args": ["project", "list"]}, {})

        self.assertEqual(result, '{"status":"ok"}')
        self.assertEqual(captured["env"]["CONTENT_STUDIO_BRIDGE_TOKEN"], TOKEN)
        self.assertEqual(captured["env"]["PYTHONUNBUFFERED"], "1")


if __name__ == "__main__":
    unittest.main()

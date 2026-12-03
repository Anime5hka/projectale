import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from projectale.llm import find_program

NAME = "claude.cmd" if os.name == "nt" else "claude"


class FindProgramTest(unittest.TestCase):
    def test_a_file_in_the_current_folder_is_never_picked(self):
        with tempfile.TemporaryDirectory() as tmp:
            planted, real = Path(tmp) / "project", Path(tmp) / "bin"
            for folder in (planted, real):
                folder.mkdir()
                (folder / NAME).write_text("x")
                (folder / NAME).chmod(0o755)
            before = os.getcwd()
            os.chdir(planted)
            try:
                with patch.dict(os.environ, {"PATH": os.pathsep.join([".", "", str(real)])}):
                    self.assertEqual(Path(find_program("claude")).parent, real)
                with patch.dict(os.environ, {"PATH": "."}):
                    self.assertIsNone(find_program("claude"))
            finally:
                os.chdir(before)


if __name__ == "__main__":
    unittest.main()


class OfflineTest(unittest.TestCase):
    def test_says_offline_only_when_the_server_surely_cannot_be_reached(self):
        import socket
        from projectale import llm
        clean = {k: v for k, v in os.environ.items() if k not in llm.OTHER_ROUTES}
        with patch.dict(os.environ, clean, clear=True):
            with patch("socket.create_connection", side_effect=socket.gaierror("no DNS")):
                self.assertTrue(llm.offline())
            with patch("socket.create_connection", side_effect=TimeoutError()):
                self.assertTrue(llm.offline())
            with patch("socket.create_connection") as connect:
                self.assertFalse(llm.offline())
                connect.return_value.close.assert_called_once()
            # Through a proxy a direct check proves nothing.
            with patch.dict(os.environ, {"HTTPS_PROXY": "http://proxy:8080"}), \
                    patch("socket.create_connection", side_effect=OSError()) as connect:
                self.assertFalse(llm.offline())
                connect.assert_not_called()

    def test_the_error_reads_as_a_network_problem(self):
        from projectale.llm import LLMError, cause
        self.assertEqual(cause(LLMError("No network connection: api.anthropic.com cannot be reached.")),
                         "err_network")

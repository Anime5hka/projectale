import os
import tempfile
import threading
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


class OfflineTest(unittest.TestCase):
    def setUp(self):
        from projectale import llm
        self.llm = llm
        llm._reachable = False
        self.routes = patch.object(llm, "other_route", return_value=False)
        self.routes.start()

    def tearDown(self):
        self.routes.stop()
        self.llm._reachable = False

    def test_offline_only_when_the_name_surely_does_not_resolve(self):
        import socket
        with patch("socket.getaddrinfo", side_effect=socket.gaierror("no DNS")):
            self.assertTrue(self.llm.offline())
        with patch("socket.getaddrinfo", side_effect=OSError("odd")):
            self.assertFalse(self.llm.offline())  # unknown: let Claude Code decide
        with patch("socket.getaddrinfo", side_effect=lambda *a: threading.Event().wait(1)):
            self.assertFalse(self.llm.offline(wait=0.05))  # a slow resolver is not "offline"

    def test_checks_once_after_success(self):
        with patch("socket.getaddrinfo", return_value=[]) as look_up:
            self.assertFalse(self.llm.offline())
            self.assertFalse(self.llm.offline())
        self.assertEqual(look_up.call_count, 1)

    def test_another_route_skips_the_check(self):
        self.routes.stop()
        try:
            with patch.dict(os.environ, {"HTTPS_PROXY": "http://proxy:8080"}), \
                    patch("socket.getaddrinfo") as look_up:
                self.assertFalse(self.llm.offline())
                look_up.assert_not_called()
            with tempfile.TemporaryDirectory() as home:
                (Path(home) / ".claude").mkdir()
                (Path(home) / ".claude" / "settings.json").write_text('{"env": {"HTTPS_PROXY": "http://corp:8080"}}')
                clean = {k: v for k, v in os.environ.items() if not self.llm.OTHER_ROUTE.search(k)}
                with patch.dict(os.environ, clean, clear=True), patch("pathlib.Path.home", return_value=Path(home)), \
                        patch("urllib.request.getproxies", return_value={}):
                    self.assertTrue(self.llm.other_route())  # a proxy only in Claude Code's settings
        finally:
            self.routes.start()

    def test_the_error_reads_as_a_network_problem(self):
        from projectale.llm import LLMError, cause
        self.assertEqual(cause(LLMError("No network connection: api.anthropic.com cannot be reached.")),
                         "err_network")


if __name__ == "__main__":
    unittest.main()

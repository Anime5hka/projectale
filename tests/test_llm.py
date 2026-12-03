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

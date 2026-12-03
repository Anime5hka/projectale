import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from projectale import config, hook


class HookTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()

    def tearDown(self):
        self.tmp.cleanup()

    def test_on_and_off_keep_other_settings(self):
        path = hook.settings_path(str(self.root))
        path.parent.mkdir()
        mine = {"model": "x", "hooks": {"UserPromptSubmit": [{"hooks": [{"type": "command", "command": "a"}]}]}}
        path.write_text(json.dumps(mine), encoding="utf-8")
        hook.set_hook(str(self.root), True)
        hook.set_hook(str(self.root), True)
        self.assertEqual(len(json.loads(path.read_text(encoding="utf-8"))["hooks"]["UserPromptSubmit"]), 2)
        hook.set_hook(str(self.root), False)
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), mine)

    def test_a_broken_settings_file_is_not_overwritten(self):
        path = hook.settings_path(str(self.root))
        path.parent.mkdir()
        path.write_text("{broken", encoding="utf-8")
        with self.assertRaises(ValueError):
            hook.set_hook(str(self.root), True)
        self.assertEqual(path.read_text(encoding="utf-8"), "{broken")

    def test_asks_once_and_only_when_there_is_code(self):
        code = self.root / "app.py"
        logs = self.root / "logs"
        logs.mkdir()
        log = logs / "s.jsonl"
        typed = {"type": "user", "cwd": str(self.root), "message": {"content": "make an app"}}
        wrote = {"type": "assistant", "message": {"content": [
            {"type": "tool_use", "name": "Write", "input": {"file_path": str(code)}}]}}
        log.write_text("\n".join(map(json.dumps, (typed, wrote))), encoding="utf-8")
        event = {"cwd": str(self.root), "transcript_path": str(log), "prompt": "next step"}
        opened = []

        def window(project):
            opened.append(project)
            return True

        with patch.object(config, "DATA_DIR", self.root / "data"):
            hook.run(event, window, now=lambda: 10_000)  # the file does not exist yet
            self.assertEqual(opened, [])
            code.write_text("x = 1", encoding="utf-8")
            hook.run({**event, "prompt": "/help"}, window, now=lambda: 10_000)
            hook.run(event, window, now=lambda: 10_000)
            hook.run(event, window, now=lambda: 10_001)
            self.assertEqual(opened, [str(self.root)])
            message = hook.run(event, lambda p: False, now=lambda: 20_000)
        self.assertIn("quiz", json.loads(message)["systemMessage"])


if __name__ == "__main__":
    unittest.main()

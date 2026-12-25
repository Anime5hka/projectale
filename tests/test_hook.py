import json
import tempfile
import unittest

from projectale import hook
from projectale.__main__ import build_parser


class OldHookTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = hook.settings_path(self.tmp.name)
        self.path.parent.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_removes_only_our_hook(self):
        other = {"hooks": [{"type": "command", "command": "a"}]}
        ours = {"hooks": [{"type": "command", "command": "python", "args": ["-P", *hook.RUN_ARGS]}]}
        self.path.write_text(json.dumps({"model": "x",
                                         "hooks": {"UserPromptSubmit": [other, ours]}}),
                             encoding="utf-8")
        hook.remove(self.tmp.name)
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8")),
                         {"model": "x", "hooks": {"UserPromptSubmit": [other]}})

    def test_a_file_without_our_hook_stays_as_written(self):
        written = '{"model":"x","hooks":{}}'
        self.path.write_text(written, encoding="utf-8")
        hook.remove(self.tmp.name)
        self.assertEqual(self.path.read_text(encoding="utf-8"), written)

    def test_a_broken_settings_file_is_not_overwritten(self):
        self.path.write_text("{broken", encoding="utf-8")
        with self.assertRaises(ValueError):
            hook.remove(self.tmp.name)
        self.assertEqual(self.path.read_text(encoding="utf-8"), "{broken")

    def test_an_installed_hook_still_runs_without_error(self):
        args = build_parser().parse_args(["hook", "run"])
        self.assertIsNone(args.run(args))


if __name__ == "__main__":
    unittest.main()

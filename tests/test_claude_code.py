import json
import re
import tempfile
import unittest
from pathlib import Path

from projectale.adapters.claude_code import find_logs, folder_logs, parse_session


def user(content, **extra):
    return {"type": "user", "cwd": "C:/demo", "timestamp": "2026-12-02T10:00:00Z",
            "message": {"content": content}, **extra}


def assistant(*blocks):
    return {"type": "assistant", "timestamp": "2026-12-02T10:01:00Z",
            "message": {"content": list(blocks)}}


class ClaudeCodeAdapterTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "project").mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def parse(self, *records, tail=""):
        path = self.root / "project" / "abc.jsonl"
        path.write_text("\n".join(json.dumps(r) for r in records) + "\n" + tail, encoding="utf-8")
        return parse_session(path)

    def test_prompts_answers_and_tools(self):
        s = self.parse(
            {"type": "ai-title", "aiTitle": "Demo"},
            user("make a site"),
            assistant({"type": "thinking", "thinking": "hmm"},
                      {"type": "text", "text": "ok"},
                      {"type": "tool_use", "name": "Edit", "input": {"file_path": "a.py"}}),
            user([{"type": "tool_result", "content": "boom", "is_error": True}]),
        )
        self.assertEqual((s.id, s.title, s.project), ("abc", "Demo", "C:/demo"))
        self.assertEqual(s.ended_at, "2026-12-02T10:00:00Z")
        self.assertEqual([(m.role, m.kind, m.text) for m in s.messages], [
            ("user", "text", "make a site"),
            ("assistant", "text", "ok"),
            ("assistant", "tool_use", "a.py"),
            ("user", "tool_result", "ERROR: boom"),
        ])
        self.assertEqual(s.messages[2].tool_name, "Edit")

    def test_commands_run_with_an_exclamation_mark_and_interruptions_are_not_prompts(self):
        s = self.parse(user("<bash-input>git status</bash-input>"),
                       user("<bash-stdout>clean</bash-stdout><bash-stderr></bash-stderr>"),
                       user([{"type": "text", "text": "[Request interrupted by user]"}]),
                       user([{"type": "text",
                              "text": "[Request interrupted by user for tool use]"}]),
                       user("add a test"))
        self.assertEqual([m.text for m in s.messages], ["add a test"])

    def test_a_file_changed_by_a_shell_command_counts_as_edited(self):
        # "files" has the first few with diffs, "changedFiles" all of them
        diff = {"bashEditDiff": {"changedFiles": ["C:/demo/a.py", "C:/demo/b.py"],
                                 "files": [{"filePath": "C:/demo/a.py", "hunks": []}]}}
        s = self.parse(user("add a function"),
                       assistant({"type": "tool_use", "name": "Bash",
                                  "input": {"command": "python3 edit.py"}}),
                       user([{"type": "tool_result", "content": "done"}], toolUseResult=diff),
                       user([{"type": "tool_result", "content": "x"}],
                            toolUseResult={"bashEditDiff": None}),
                       user([{"type": "tool_result", "content": "y"}], toolUseResult={
                           "bashEditDiff": {"files": [{"filePath": "C:/demo/c.py"}]}}))
        edits = [(m.role, m.text, m.tool_name) for m in s.messages if m.tool_name == "Bash edit"]
        linked = self.parse(user("go"), assistant({"type": "tool_use", "id": "t1", "name": "Bash",
                                                   "input": {"command": "ls"}}),
                            user([{"type": "tool_result", "tool_use_id": "t1", "content": "ok"}]))
        self.assertEqual([m.tool_id for m in linked.messages[1:]], ["t1", "t1"])
        self.assertEqual(edits, [("assistant", f"C:/demo/{n}.py", "Bash edit") for n in "abc"])

    def test_without_a_title_the_first_request_names_the_session(self):
        self.assertEqual(self.parse(user("fix the streak\nit resets")).title, "fix the streak")
        self.assertEqual(self.parse(user("<command-name>/model</command-name>"
                                         "<command-args>opus</command-args>"),
                                    user("use key sk-ant-api03-" + "a" * 40)).title[:8], "use key ")
        self.assertNotIn("aaaa", self.parse(user("use key sk-ant-api03-" + "a" * 40)).title)
        long = self.parse(user("x" * 100)).title
        self.assertEqual((len(long), long[-1]), (60, "…"))
        self.assertEqual(self.parse({"type": "ai-title", "aiTitle": "Demo"}, user("hi")).title,
                         "Demo")

    def test_the_logs_of_one_folder_are_found_by_its_name(self):
        project = self.root / "my app.v2"
        project.mkdir()
        logs = self.root / "logs"
        (logs / re.sub(r"[^A-Za-z0-9]", "-", str(project))).mkdir(parents=True)
        (logs / re.sub(r"[^A-Za-z0-9]", "-", str(project)) / "a.jsonl").write_text("{}")
        (logs / "-other").mkdir()
        (logs / "-other" / "b.jsonl").write_text("{}")
        self.assertEqual([p.name for p in folder_logs(logs, str(project))], ["a.jsonl"])
        self.assertEqual(folder_logs(logs, str(self.root / "unknown")), [])  # then all are read
        for odd in ("\0", "a" * 5000):  # the dashboard passes on what stands in its address
            self.assertEqual(folder_logs(logs, odd), [])

    def test_generated_user_records_are_skipped(self):
        s = self.parse(
            user("real prompt"),
            user("injected", isMeta=True),
            user("subagent task", isSidechain=True),
            user("summary", isCompactSummary=True),
            user("another agent", origin={"kind": "peer"}),
            user("<local-command-stdout>done</local-command-stdout>"),
            user("<task-notification>x</task-notification>"),
        )
        self.assertEqual([m.text for m in s.messages], ["real prompt"])

    def test_slash_command_becomes_typed_text(self):
        s = self.parse(user("<command-name>/review</command-name>\n"
                            "<command-args>app.py</command-args>"))
        self.assertEqual(s.messages[0].text, "/review app.py")

    def test_broken_line_is_ignored(self):
        s = self.parse(user("hi"), tail='{"type": "us')
        self.assertEqual(len(s.messages), 1)

    def test_records_of_another_shape_are_skipped(self):
        # One odd record must not break every question and
        # page: a newer Claude Code or a damaged file.
        odd = [5, "text", None, [1], {"type": "user", "message": None},
               {"type": "user", "message": {"content": [7]}},
               {"type": "assistant", "message": {"content": [{"type": "text", "text": 5}]}},
               {"type": "user", "timestamp": 12, "cwd": ["x"], "message": {"content": "typed"}},
               {"type": "ai-title", "aiTitle": {"x": 1}}]
        s = self.parse(user("hi"), *odd, assistant({"type": "text", "text": "ok"}))
        self.assertEqual([m.text for m in s.messages], ["hi", "typed", "ok"])
        self.assertEqual((s.project, s.ended_at), ("C:/demo", "2026-12-02T10:01:00Z"))

    def test_a_tool_name_of_another_type_is_left_empty(self):
        s = self.parse(user("go"), assistant({"type": "tool_use", "name": {"a": 1},
                                              "input": {"command": "ls"}}))
        self.assertEqual(s.messages[1].tool_name, "")

    def test_terminal_codes_in_texts_are_dropped(self):
        s = self.parse(user("fix this \x1b]52;c;aGk=\x07error\n\tdetails"),
                       {"type": "ai-title", "aiTitle": "T\x1b[2Jitle"})
        self.assertEqual((s.messages[0].text, s.title),
                         ("fix this ]52;c;aGk=error\n\tdetails", "T[2Jitle"))

    def test_a_prompt_of_control_characters_only_is_no_prompt(self):
        # Ctrl+V or Esc sent by accident: its session stopped every command.
        self.assertIsNone(self.parse(user("\x16")))
        s = self.parse(user("\x1b"), user("fix it"))
        self.assertEqual((s.title, [m.text for m in s.messages]), ("fix it", ["fix it"]))

    def test_half_an_emoji_is_dropped(self):
        # A log cuts long output anywhere: half an emoji could be neither sent nor saved.
        s = self.parse(user("go \U0001f600"),
                       user([{"type": "tool_result", "content": "done \ud83d"}]))
        self.assertEqual([m.text for m in s.messages], ["go \U0001f600", "done "])
        for message in s.messages:
            message.text.encode("utf-8")

    def test_session_without_prompts_is_none(self):
        self.assertIsNone(self.parse(assistant({"type": "text", "text": "hello"})))

    def test_subagent_logs_are_not_listed(self):
        self.parse(user("hi"))
        deeper = self.root / "project" / "abc" / "subagents"
        deeper.mkdir(parents=True)
        (deeper / "agent-1.jsonl").write_text("{}", encoding="utf-8")
        self.assertEqual([p.name for p in find_logs(self.root)], ["abc.jsonl"])


if __name__ == "__main__":
    unittest.main()

import os
import subprocess
import sys
import tempfile
import threading
import time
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
                (Path(home) / ".claude" / "settings.json").write_text(
                    '{"env": {"HTTPS_PROXY": "http://corp:8080"}}')
                clean = {k: v for k, v in os.environ.items() if not self.llm.OTHER_ROUTE.search(k)}
                with patch.dict(os.environ, clean, clear=True), \
                        patch("pathlib.Path.home", return_value=Path(home)), \
                        patch("urllib.request.getproxies", return_value={}):
                    # A proxy only in Claude Code's settings
                    self.assertTrue(self.llm.other_route())
        finally:
            self.routes.start()

    def test_the_error_reads_as_a_network_problem(self):
        from projectale.llm import LLMError, cause
        self.assertEqual(cause(LLMError("No network connection: "
                                        "api.anthropic.com cannot be reached.")),
                         "err_network")


if __name__ == "__main__":
    unittest.main()


@unittest.skipIf(os.name == "nt", "the fake claude is a shell script")
class CallClaudeTest(unittest.TestCase):
    """The real call, with a fake claude that records how it was run."""

    def call(self, reply: str, code: int = 0, **options):
        from projectale import llm
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "claude"
            fake.write_text(f"#!/bin/sh\necho \"$@\" > {tmp}/args\npwd > {tmp}/cwd\n"
                            f"env > {tmp}/env\ncat system.txt > {tmp}/system\n"
                            f"cat > {tmp}/stdin\ncat <<'EOF'\n{reply}\nEOF\nexit {code}\n")
            fake.chmod(0o755)
            with patch.object(llm.os, "get_exec_path", return_value=[tmp]), \
                    patch.object(llm, "offline", return_value=False):
                try:
                    return (llm.ask_claude("the prompt", model="sonnet", **options),
                            (Path(tmp) / "args").read_text(), (Path(tmp) / "stdin").read_text(),
                            (Path(tmp) / "cwd").read_text().strip())
                finally:
                    self.ran_in = tmp
                    self.env = (Path(tmp) / "env").read_text().splitlines()
                    self.system = (Path(tmp) / "system").read_text()

    def test_runs_without_tools_or_plugins_in_an_empty_folder_and_returns_the_result(self):
        result, args, stdin, cwd = self.call('{"result": "hello", "is_error": false}')
        self.assertEqual((result, stdin), ("hello", "the prompt"))
        for flag in ("-p", "--model sonnet", "--tools", "--safe-mode", "--strict-mcp-config",
                     "--no-session-persistence"):
            self.assertIn(flag, args)
        self.assertNotEqual(cwd, self.ran_in)  # a fresh empty folder, not where claude lives

    def test_a_request_is_cached_only_when_something_will_read_it_again(self):
        reply = '{"result": "x", "is_error": false}'
        self.call(reply)
        self.assertIn("DISABLE_PROMPT_CACHING=1", self.env)
        self.assertIn("JSON", self.system)  # in place of Claude Code's long instructions
        self.call(reply, system="the rules")
        self.assertEqual(self.system, "the rules")
        self.assertIn("FORCE_PROMPT_CACHING_5M=1", self.env)
        self.assertNotIn("DISABLE_PROMPT_CACHING=1", self.env)

    def test_the_persons_own_effort_level_is_not_used(self):
        # with "max" in the settings a short question cost several times more
        with patch.dict(os.environ, {"CLAUDE_CODE_EFFORT_LEVEL": "max"}):
            args = self.call('{"result": "x", "is_error": false}')[1]
        self.assertIn("--effort medium", args)
        self.assertFalse([line for line in self.env if line.startswith("CLAUDE_CODE_EFFORT")])

    def test_a_list_of_messages_is_read_too(self):
        # what Claude Code prints with "verbose" in the person's settings
        reply = '[{"type": "system"}, {"type": "result", "result": "hello", "is_error": false}]'
        self.assertEqual(self.call(reply)[0], "hello")
        reply = '[{"type": "result", "result": "hello", "is_error": false}, {"type": "system"}]'
        self.assertEqual(self.call(reply)[0], "hello")

    def test_failures_become_llm_errors(self):
        from projectale.llm import LLMError
        for reply, code in (('{"result": "You have hit your limit", "is_error": true}', 1),
                            ("not json", 1), ("[]", 0), ("null", 0)):
            with self.assertRaises(LLMError) as caught:
                self.call(reply, code)
            # What claude said is in the error: friendly() tells a limit from a login by it.
            for words in ("You have hit your limit", "not json"):
                self.assertEqual(words in str(caught.exception), words in reply)


@unittest.skipIf(os.name == "nt", "a shell script stands in for claude")
class StoppedTest(unittest.TestCase):
    def test_the_request_stops_with_the_program(self):
        # Closing Claude Code during a review left the request running, on the person's limits.
        with tempfile.TemporaryDirectory() as tmp:
            pid, temp, fake = Path(tmp, "pid"), Path(tmp, "temp"), Path(tmp, "claude")
            temp.mkdir()
            fake.write_text(f"#!/bin/sh\necho $$ > {pid}.new\nmv {pid}.new {pid}\nexec sleep 30\n")
            fake.chmod(0o755)
            code = ("import sys; from projectale import __main__ as m, llm; "
                    "m.build_parser = lambda: type('P', (), {'parse_args': lambda *_: "
                    "type('A', (), {'run': lambda self, _: llm.ask_claude('hi')})()})(); m.main()")
            program = subprocess.Popen(
                [sys.executable, "-c", code], cwd=Path(__file__).parent.parent,
                env={**os.environ, "PATH": f"{tmp}:{os.environ['PATH']}", "TMPDIR": str(temp)})
            try:
                for _ in range(200):
                    if pid.exists():
                        break
                    time.sleep(0.05)
                program.terminate()
                self.assertEqual(program.wait(10), 143)
                with self.assertRaises(ProcessLookupError):
                    os.kill(int(pid.read_text()), 0)
                self.assertEqual(list(temp.iterdir()), [])
            finally:
                program.kill()
                program.wait()


class JsonObjectTest(unittest.TestCase):
    def test_the_object_is_found_among_words(self):
        from projectale.llm import LLMError, json_object
        for answer in ('{"a": 1}', 'Here: ```json\n{"a": 1}\n``` Done {really}.',
                       'note {x} then {"a": 1}',
                       '{"a": 1} and a closing remark with a } brace'):
            self.assertEqual(json_object(answer), {"a": 1}, answer)
        self.assertEqual(json_object('{"a": {"b": 2}}'), {"a": {"b": 2}})  # the outer object wins
        # Terminal control sequences in a model's answer (a
        # clipboard write) are dropped; line breaks stay.
        self.assertEqual(json_object('{"a": "x\\u001b]52;c;aGk=\\u0007y\\nz", "b": ["\\u009bq"]}'),
                         {"a": "x]52;c;aGk=y\nz", "b": ["q"]})
        for bad in ("", "no json", "[1, 2]", "{broken"):
            with self.assertRaises(LLMError):
                json_object(bad)

"""The offline demo and the recorded answers it plays back."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from projectale import config, demo, i18n, replay
from projectale.analyzer import analyze, build_prompt
from projectale.exercises import ask_choice
from projectale.llm import LLMError, ask_claude, cause
from projectale.models import Message, Session
from projectale.sessions import read_sessions
from projectale.techniques import load_frameworks, load_techniques


def session(first: str) -> Session:
    return Session("s", "claude_code", "/p", "", "", "", [Message("user", "text", first)])


class AboutTest(unittest.TestCase):
    def test_analysis_is_known_by_its_first_prompt(self):
        prompt = build_prompt(session("make a habit tracker"), load_techniques(), load_frameworks())
        self.assertEqual(replay.about(prompt), ("analyze", "make a habit tracker"))

    def test_question_is_known_by_its_file(self):
        prompts = []
        ask = lambda prompt, model: prompts.append(prompt) or json.dumps(
            {"question": "q", "options": ["a", "b", "c"], "explanation": "e"})
        ask_choice("src/app.py", "x = 1", "hi", ask=ask, asked=["earlier one"])
        self.assertEqual(replay.about(prompts[0]), ("choice", "src/app.py"))
        self.assertEqual(replay.asked_before(prompts[0]), {"earlier one"})


class ReplayTest(unittest.TestCase):
    def test_records_then_plays_back_new_questions_first(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "answers.json"
            made = lambda question: json.dumps({"question": question, "options": ["a", "b", "c"],
                                                "explanation": "e"})
            for question in ("first", "second"):
                prompts = []
                ask_choice("app.py", "x = 1", "", ask=lambda p, model: prompts.append(p) or made(question))
                replay.record(path, prompts[0], made(question))
            with mock.patch.dict(os.environ, {"PROJECTALE_REPLAY": str(path)}), \
                    mock.patch.object(replay, "REPLAY_DELAY", 0):
                with mock.patch("projectale.replay.time.sleep"):
                    self.assertEqual(ask_choice("app.py", "x = 1", "", asked=["first"]).question, "second")
                    self.assertEqual(ask_choice("app.py", "x = 1", "", asked=[]).question, "first")
                    with self.assertRaises(LLMError) as error:
                        ask_claude("<session>\n[0] USER: something else\n</session>")
            self.assertEqual(cause(error.exception), "err_offline")


class DemoTest(unittest.TestCase):
    def setUp(self):
        self.saved = (config.DATA_DIR, config.DB_PATH, config.CLAUDE_LOGS_DIR)
        self.env = mock.patch.dict(os.environ)
        self.env.start()

    def tearDown(self):
        config.DATA_DIR, config.DB_PATH, config.CLAUDE_LOGS_DIR = self.saved
        self.env.stop()

    def test_every_session_is_reviewed_offline_from_the_recordings(self):
        for lang in ("ru", "en"):
            if not (demo.DEMO_DIR / lang).is_dir():
                continue
            with tempfile.TemporaryDirectory() as tmp, mock.patch.object(i18n, "LANG", lang), \
                    mock.patch("projectale.replay.time.sleep"), mock.patch.dict(os.environ, {"PATH": ""}):
                project = demo.start(Path(tmp) / "demo")
                sessions = read_sessions()
                self.assertTrue(sessions, lang)
                for found in sessions:
                    self.assertEqual(Path(found.project), project)
                    analyze(found)  # raises if there is no recording: no model is reachable

    def test_never_deletes_a_folder_it_did_not_make(self):
        with tempfile.TemporaryDirectory() as tmp:
            mine = Path(tmp) / "notes.txt"
            mine.write_text("keep me")
            with self.assertRaises(SystemExit):
                demo.prepare(Path(tmp))
            self.assertTrue(mine.exists())
            demo.prepare(Path(tmp) / "demo")
            demo.prepare(Path(tmp) / "demo")  # its own folder is made anew


if __name__ == "__main__":
    unittest.main()

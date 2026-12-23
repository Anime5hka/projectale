import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from projectale import dashboard, profile, quiz, review
from projectale.exercises import ask_batch
from projectale.llm import LLMError
from projectale.storage import Storage

CREATED = {"levels": {"React": {"level": "hard", "note": "knows   hooks"}, "Fake": {}},
           "style": "short", "goal": "understand the code"}


class Model:
    """Answers both requests: the profile, and a question for each line wanted."""

    def __init__(self):
        self.prompts = []

    def __call__(self, prompt, model):
        self.prompts.append(prompt)
        if "<wanted>" not in prompt:
            return json.dumps(CREATED)
        wanted = re.findall(r"^(\d+)\. (.+), (\w+)$", prompt.split("<wanted>\n")[1], re.M)
        return json.dumps({"questions": [
            {"line": int(n), "question": f"{name} {level} {len(self.prompts)}.{n}?",
             "options": ["right", "b", "c"], "explanation": "e", "concept": f"{name} {n}",
             "area": "Frontend"} for n, name, level in wanted]})


class ProfileTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve() / "app"
        self.root.mkdir()
        self.data = self.root.parent / "data"
        self.db = Storage(self.data / "p.db")
        self.addCleanup(self.db.close)
        patcher = patch("projectale.exercises.pick_architecture", lambda: False)
        patcher.start()
        self.addCleanup(patcher.stop)

    def material(self, name="App.tsx", text='import { useState } from "react"\nSECRET_CODE\n'):
        (self.root / name).write_text(text, encoding="utf-8")
        return quiz.Material(self.root, [self.root / name], {}, "make a timer")

    def levels(self):
        return {name: x["level"] for name, x in
                profile.load(self.data)["technologies"].items()}

    def write(self, text):
        profile.path(self.data).write_text(text, encoding="utf-8")

    def test_one_profile_then_one_request_for_several_questions(self):
        model, material = Model(), self.material()
        cards = [quiz.make_choice(self.db, material, "m", model)[1]() for _ in range(3)]
        self.assertEqual(len(model.prompts), 2)  # the profile, one batch
        self.assertEqual(len({card["question"] for card in cards}), 3)
        self.assertEqual({card["file"] for card in cards}, {"App.tsx"})
        self.assertNotIn("SECRET_CODE", "".join(model.prompts))  # no code is sent
        # The model's guess is never above medium, and names it made up are dropped.
        self.assertEqual(self.levels(), {"React": "medium", "TypeScript": "easy"})
        self.assertIn("knows hooks", model.prompts[1])

    def test_answers_move_the_level_and_the_next_questions_follow(self):
        model, material = Model(), self.material()
        for expected in ("medium", "medium", "hard"):
            with patch("projectale.technologies.pick",
                       lambda names: "React" if "React" in names else (names or [""])[0]):
                card = quiz.make_choice(self.db, material, "m", model)[1]()
            self.assertEqual((card["technology"], card["difficulty"]), ("React", expected))
            review.record(self.db, self.root, card, card["correct"], sure=True)
        self.assertEqual(self.levels()["React"], "hard")
        self.assertEqual(len(model.prompts), 2)  # the hard one was made ahead

    def test_a_repeat_does_not_move_the_level(self):
        profile.save(self.data, {"technologies": {"React": {"level": "medium", "note": ""}}})
        card = {"file": "a", "question": "q", "options": ["a", "b", "c"], "correct": 0,
                "explanation": "e", "quote": "", "concept": "state", "area": "Frontend",
                "technology": "React", "difficulty": "medium"}
        review.record(self.db, self.root, card, 1, sure=True)
        self.assertEqual(self.levels(), {"React": "easy"})
        profile.save(self.data, {"technologies": {"React": {"level": "medium", "note": ""}}})
        review.record(self.db, self.root, {**card, "review": True}, 1, sure=True)
        self.assertEqual(self.levels(), {"React": "medium"})

    def test_a_new_technology_joins_at_easy(self):
        profile.save(self.data, {"technologies": {"React": {"level": "hard", "note": ""}}})
        quiz.make_choice(self.db, self.material("a.py", "import fastapi\n"), "m", Model())[1]()
        self.assertEqual(self.levels(), {"React": "hard", "FastAPI": "easy", "Python": "easy"})

    def test_a_broken_file_is_explained_and_never_overwritten(self):
        for text, said in (('{\n"technologies": {}\n"style": ""}', "3"), ("[]", "technologies"),
                           ('{"technologies": {"React": {"level": "expert"}}}', "React")):
            self.write(text)
            with self.assertRaises(profile.ProfileError) as stop:
                quiz.make_choice(self.db, self.material(), "m", Model())
            self.assertIn(said, str(stop.exception))
            profile.answered(self.data, "React", ["good", "good"])  # saving an answer still works
            self.assertEqual(profile.path(self.data).read_text(encoding="utf-8"), text)
            self.assertIn("warning", dashboard.profile_form(self.db))

    def test_more_technologies_than_one_request_names(self):
        model = Model()
        with patch("projectale.profile.MAX_TECHNOLOGIES", 1):
            quiz.make_choice(self.db, self.material(), "m", model)[1]()
        self.assertEqual(self.levels(), {"React": "medium", "TypeScript": "easy"})

    def test_a_locked_profile_does_not_lose_the_answer(self):
        profile.save(self.data, {"technologies": {"React": {"level": "hard", "note": ""}}})
        card = {"file": "a", "question": "q", "options": ["a", "b", "c"], "correct": 0,
                "explanation": "e", "quote": "", "concept": "state", "area": "Frontend",
                "technology": "React", "difficulty": "hard"}
        with patch("projectale.profile.os.replace", side_effect=PermissionError):
            self.assertTrue(review.record(self.db, self.root, card, 1, sure=True))
        self.assertEqual(len(self.db.due_reviews(str(self.root), "9999")), 1)
        self.assertEqual([p.name for p in self.data.glob("profile*")], ["profile.json"])

    def test_only_the_person_can_read_the_file(self):
        profile.save(self.data, {"technologies": {}})
        if os.name != "nt":
            self.assertEqual(profile.path(self.data).stat().st_mode & 0o777, 0o600)
        self.assertEqual([p.name for p in self.data.glob("profile*")], ["profile.json"])

    def test_change_from_the_page(self):
        self.assertEqual(dashboard.profile_form(self.db), "")
        profile.save(self.data, {"technologies": {"C++": {"level": "easy", "note": "n"}},
                                 "style": "<b>", "goal": ""})
        self.assertIn("&lt;b&gt;", dashboard.profile_form(self.db))
        good = {"levels": {"C++": "hard"}, "style": "short", "goal": "x" * 999}
        self.assertTrue(profile.change(self.data, good))
        saved = profile.load(self.data)
        self.assertEqual(saved["technologies"], {"C++": {"level": "hard", "note": "n"}})
        self.assertEqual((saved["style"], len(saved["goal"])), ("short", profile.MAX_TEXT))
        for bad in ({**good, "levels": {"Go": "easy"}}, {**good, "levels": {"C++": "expert"}},
                    {**good, "style": 1}, {}):
            self.assertFalse(profile.change(self.data, bad))

    def test_plan(self):
        mine = {"technologies": {name: {"level": level} for name, level in
                                 (("React", "easy"), ("Python", "hard"), ("Vue", "easy"))}}
        self.assertEqual(profile.plan(mine, ["React"], [], {}),
                         [("React", "easy")] * 2 + [("React", "medium")] * 2)
        self.assertEqual(profile.plan(mine, ["Python", "React"], ["Vue"], {("React", "easy"): 1}),
                         [("React", "easy")] + [("Python", "hard")] * 2 + [("Vue", "easy")] * 2)

    def test_a_bad_question_is_left_out(self):
        good = {"line": 1, "question": "q", "options": ["a", "b", "c"], "explanation": "e",
                "concept": "c", "area": "Tools"}
        bad = [{**good, "options": ["a", "a", "b"]}, {**good, "line": 9}, {**good, "question": ""},
               {"line": 1}, "text", None]
        found = ask_batch([("Go", "easy")], "{}", "hi",
                          ask=lambda prompt, model: json.dumps({"questions": [*bad, good]}))
        self.assertEqual([(c.question, c.technology, c.difficulty) for c in found],
                         [("q", "Go", "easy")])
        with self.assertRaises(LLMError):
            ask_batch([("Go", "easy")], "{}", "hi",
                      ask=lambda prompt, model: json.dumps({"questions": bad}))


if __name__ == "__main__":
    unittest.main()

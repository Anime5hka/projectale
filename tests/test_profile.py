import json
import os
import re
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from projectale import dashboard, profile, quiz, review
from projectale.exercises import Exercise, ask_batch
from projectale.llm import LLMError
from projectale.models import Message, Session
from projectale.storage import Storage


def entry(level, knows=(), gaps=()):
    return {"level": level, "knows": list(knows), "gaps": list(gaps)}


def card(level="medium", concept="state"):
    return {"file": "a", "question": f"q {concept}", "options": ["a", "b", "c", "d"], "correct": 0,
            "explanation": "e", "quote": "", "concept": concept, "area": "Frontend",
            "technology": "React", "difficulty": level}


class Model:
    """A question for each line wanted."""

    def __init__(self):
        self.prompts = []

    def __call__(self, prompt, model):
        self.prompts.append(prompt)
        wanted = re.findall(r"^(\d+)\. (.+?), (\w+)(?:, interview)?(?:, about: .+)?$",
                            prompt.split("<wanted>\n")[1], re.M)
        return json.dumps({"questions": [
            {"line": int(n), "question": f"{name} {level} {len(self.prompts)}.{n}?",
             "options": ["right", "b", "c", "d"], "explanation": "e", "concept": f"{name} {n}",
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

    def test_the_language_comes_from_the_persons_last_messages(self):
        file = self.material().files[0]
        messages = [Message("user", "text", "сделай таймер"), Message("user", "text", "/clear"),
                    Message("assistant", "tool_use", str(file), tool_name="Write"),
                    Message("assistant", "text", "Done, the timer works")]
        session = Session("s", "claude_code", str(self.root), messages=messages)
        self.assertEqual(quiz.prepare([session], str(self.root)).samples, "сделай таймер")

    def test_a_deleted_file_is_not_asked_about(self):
        material = self.material()
        kept = material.files[0]
        gone = self.root / "Gone.tsx"
        material.files = [gone, kept]
        for _ in range(5):
            self.assertEqual(quiz.next_material(self.db, material)[0], "App.tsx")
        self.assertEqual(material.files, [kept])
        kept.unlink()
        with self.assertRaises(quiz.NoMaterial):
            quiz.next_material(self.db, material)

    def test_a_file_asked_about_before_waits_for_the_others(self):
        second = self.root / "Second.tsx"
        material = self.material(text="// a\n" * 60)
        second.write_text("// b\n" * 60, encoding="utf-8")
        for project, wanted in (("/elsewhere", {"App.tsx", "Second.tsx"}),
                                (str(self.root), {"Second.tsx"})):
            self.db.save_exercise(
                Exercise("2026-12-01", project, "App.tsx", project, "", "good", ""))
            found = {quiz.next_material(self.db, quiz.Material(
                self.root, [*material.files, second], {}, "hi"))[0] for _ in range(40)}
            self.assertEqual(found, wanted)

    def test_one_request_for_several_questions_and_none_for_the_profile(self):
        model, material = Model(), self.material()
        cards = []
        for _ in range(3):
            cards.append(quiz.make_choice(self.db, material, "m", model)[1]())
            material.given.append(cards[-1]["technology"])
        self.assertEqual(len(model.prompts), 1)
        self.assertEqual(len({card["question"] for card in cards}), 3)
        self.assertEqual({card["file"] for card in cards}, {"App.tsx"})
        self.assertNotIn("SECRET_CODE", "".join(model.prompts))  # no code is sent
        self.assertEqual(self.levels(), {"React": "easy", "Web security": "easy",
                                         "TypeScript": "easy"})

    def test_the_first_questions_are_on_the_code_and_subjects_come_later(self):
        material = self.material()
        with patch("projectale.technologies.pick", lambda names: max(names, default="")):
            for given, wanted in (["React"], "TypeScript"), (["React"] * 3, "Web security"):
                for tech in ("Web security", "TypeScript"):
                    self.db.add_ready({**card(level="easy", concept=f"{tech} {len(given)}"),
                                       "technology": tech}, False)
                material.given = given
                made = quiz.make_choice(self.db, material, "m", Model())[1]()
                self.assertEqual(made["technology"], wanted)
                self.db.take_ready("Web security", "easy", False)

    def test_a_request_for_one_technology_has_no_empty_places(self):
        person = {"technologies": {"CSS": {"level": "easy"}, "Git": {"level": "easy"}}}
        wanted = profile.plan(person, ["Git", "CSS"], ["Git", "CSS"], {}, {"CSS", "Git"})
        self.assertEqual(sorted(wanted), [("CSS", "easy")] * 2 + [("CSS", "medium"),
                                          ("Git", "easy"), ("Git", "medium")])

    def test_a_question_is_shown_with_a_file_that_uses_its_technology(self):
        class OnlyReact(Model):
            def __call__(self, prompt, **rest):  # it got the others wrong
                data = json.loads(super().__call__(prompt, **rest))
                lines = prompt.split("<wanted>\n")[1].split("\n")
                return json.dumps({"questions": [
                    q for q in data["questions"] if "React," in lines[q["line"] - 1]]})
        material = self.material()
        other = self.root / "job.py"
        other.write_text("import fastapi\n" * 40, encoding="utf-8")
        material.files.append(other)
        with patch("projectale.exercises.pick_file", return_value=other):
            made = quiz.make_choice(self.db, material, "m", OnlyReact())[1]()
        self.assertEqual((made["technology"], made["file"]), ("React", "App.tsx"))

    def test_answers_move_the_level_and_the_next_questions_follow(self):
        model, material = Model(), self.material(text='import * as d3 from "d3"\n')
        for expected in ("easy", "medium"):
            with patch("projectale.technologies.pick",
                       lambda names: "D3" if "D3" in names else (names or [""])[0]):
                made = quiz.make_choice(self.db, material, "m", model)[1]()
            self.assertEqual((made["technology"], made["difficulty"]), ("D3", expected))
            review.record(self.db, self.root, made, made["correct"], sure=True)
        self.assertEqual(self.levels()["D3"], "hard")
        self.assertEqual(len(model.prompts), 1)  # the medium one was made ahead
        # Two of a level only once something went wrong, or where the request has room left: one is
        # enough to go up until then.
        self.assertEqual(re.findall(r"^(\d)\. D3, easy", model.prompts[0], re.M)[1:], ["5"])

    def test_a_missed_question_comes_back_in_other_words(self):
        model, material, missed = Model(), self.material(), card()
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        review.record(self.db, self.root, missed, 1, start, sure=True)
        known = {**card(concept="props"), "question": "q known"}
        review.record(self.db, self.root, known, 0, start, sure=True)
        quiz.make_choice(self.db, material, "m", model)[1]()
        lines = model.prompts[0].split("<wanted>\n")[1].split("\n</wanted>")[0].split("\n")
        self.assertEqual(len(lines), profile.BATCH)  # it takes the place of a new one
        self.assertEqual([line for line in lines if "again" in line],
                         ["5. React, medium, about: state, again: q state (answer: a)"])
        self.assertEqual(review.to_reword(self.db, self.root), [])  # once is enough

        again = review.next_due(self.db, self.root, start + timedelta(days=1))
        self.assertEqual((again["question"], again["first"], again["concept"]),
                         ("React medium 1.5?", "q state", "state"))
        self.assertEqual(again["options"][again["correct"]], "right")
        wrong = (again["correct"] + 1) % 4
        review.record(self.db, self.root, again, wrong, start + timedelta(days=1), sure=True)
        # The old words are gone, and the new ones wait to be changed too.
        self.assertEqual([c["question"] for c in review.to_reword(self.db, self.root)],
                         ["React medium 1.5?"])
        self.assertNotIn("q state", [json.loads(c)["question"] for c in
                                     self.db.due_reviews(str(self.root))])
        self.assertIn(("state", "Frontend"), self.db.asked_concepts())
        self.assertEqual(len(self.db.list_exercises()), 2)  # still not a first try

    def test_the_old_words_are_used_until_there_are_others(self):
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        review.record(self.db, self.root, card(), 1, start, sure=True)
        again = review.next_due(self.db, self.root, start + timedelta(days=1))
        self.assertEqual(again["question"], "q state")
        self.assertNotIn("first", again)

    def test_a_profile_that_cannot_be_written_now_does_not_stop_the_questions(self):
        with patch("projectale.profile.os.replace", side_effect=PermissionError):
            made = quiz.make_choice(self.db, self.material(), "m", Model())[1]()
        self.assertEqual(made["file"], "App.tsx")
        self.assertEqual(list(self.data.glob("*.tmp")), [])

    def react(self):
        return profile.load(self.data)["technologies"]["React"]

    def test_a_repeat_does_not_move_the_level(self):
        profile.save(self.data, {"technologies": {"React": entry("medium")}})
        review.record(self.db, self.root, card(), 1, sure=True)
        self.assertEqual(self.react(), entry("easy", gaps=["state"]))
        review.record(self.db, self.root, {**card(), "review": True}, 1, sure=True)
        self.assertEqual(self.react(), entry("easy", gaps=["state"]))
        # A guess shows nothing; a sure right answer closes the gap.
        review.record(self.db, self.root, {**card(), "review": True}, 0, sure=False)
        self.assertEqual(self.react(), entry("easy", gaps=["state"]))
        review.record(self.db, self.root, {**card(), "review": True}, 0, sure=True)
        self.assertEqual(self.react(), entry("easy", knows=["state"]))
        review.record(self.db, self.root, card(concept="State"), None)  # don't know
        self.assertEqual(self.react(), entry("easy", gaps=["State"]))

    def test_an_old_profile_keeps_its_levels_and_gets_lists_from_answers(self):
        for concept, picked, sure in (("hooks", 0, True), ("keys", 1, True), ("refs", 0, False)):
            review.record(self.db, self.root, card(concept=concept), picked, sure=sure)
        old = {"technologies": {"React": {"level": "hard", "note": "n"}}, "style": "s", "goal": "g"}
        profile.save(self.data, old)
        review.record(self.db, self.root, card(concept="memo"), 0, sure=True)  # before the update
        model = Model()
        quiz.make_choice(self.db, self.material(), "m", model)[1]()
        self.assertEqual(json.loads(profile.path(self.data).read_text(encoding="utf-8")), {
            "technologies": {"React": entry("hard", ["hooks", "memo"], ["keys"]),
                             "Web security": {**entry("easy"), "start": True},
                             "TypeScript": {**entry("easy"), "start": True}}})
        self.assertIn('"keys"', model.prompts[0].split("<profile>\n")[1].split("</profile>")[0])

    def test_lists_keep_the_newest_concepts(self):
        profile.save(self.data, {"technologies": {"React": entry("easy")}})
        for number in range(profile.KEPT + 1):
            profile.answered(self.data, "React", f"c{number}", "good")
        self.assertEqual(self.react()["knows"], [f"c{n}" for n in range(1, profile.KEPT + 1)])

    def test_a_new_technology_joins_at_easy(self):
        profile.save(self.data, {"technologies": {"React": {"level": "hard", "note": ""}}})
        quiz.make_choice(self.db, self.material("a.py", "import fastapi\n"), "m", Model())[1]()
        self.assertEqual(self.levels(), {
            "React": "hard", "FastAPI": "easy", "System design": "easy", "Web security": "easy",
            "Python": "easy"})

    def test_somebody_who_knows_the_first_answers_starts_new_technologies_on_medium(self):
        def level(name, *verdicts):
            answers = [("React", verdict) for verdict in verdicts]
            return profile.update(self.data, [name], answers, [])["technologies"][name]["level"]
        self.assertEqual([level("Go"), level("Go", "good", "good")], ["easy", "easy"])
        self.assertEqual(level("CSS", "good", "good"), "easy")
        self.assertTrue(profile.change(self.data, {"levels": {"Go": "medium"}}))
        self.assertTrue(profile.change(self.data, {"levels": {"Go": "easy"}}))  # their own choice
        three = ["good"] * 3
        self.assertEqual([level("CSS", *three), level("Rust", *three)], ["medium", "medium"])
        self.assertEqual(level("Go", *three), "easy")
        self.assertEqual(level("Vue", *three, "missed"), "easy")  # 3 of 4 is not nearly all
        self.assertEqual(level("CSS", *three, "missed"), "medium")  # the guess is made once

    def test_a_broken_file_is_explained_and_never_overwritten(self):
        for text, said in (('{\n"technologies": {}\n"style": ""}', "3"), ("[]", "technologies"),
                           ('{"technologies": {"React": {"level": "expert"}}}', "React"),
                           ('{"technologies": {"React": {"level": "easy", "gaps": "x"}}}',
                            "gaps")):
            self.write(text)
            with self.assertRaises(profile.ProfileError) as stop:
                quiz.make_choice(self.db, self.material(), "m", Model())
            self.assertIn(said, str(stop.exception))
            # saving an answer still works
            profile.answered(self.data, "React", "x", "good", ["good"])
            self.assertEqual(profile.path(self.data).read_text(encoding="utf-8"), text)
            self.assertIn("warning", dashboard.profile_form(self.db, []))

    def test_a_locked_profile_does_not_lose_the_answer(self):
        profile.save(self.data, {"technologies": {"React": {"level": "hard", "note": ""}}})
        with patch("projectale.profile.os.replace", side_effect=PermissionError):
            self.assertTrue(review.record(self.db, self.root, card(), 1, sure=True))
        self.assertEqual(len(self.db.due_reviews(str(self.root), "9999")), 1)
        self.assertEqual([p.name for p in self.data.glob("profile*")], ["profile.json"])

    def test_only_the_person_can_read_the_file(self):
        profile.save(self.data, {"technologies": {}})
        if os.name != "nt":
            self.assertEqual(profile.path(self.data).stat().st_mode & 0o777, 0o600)
        self.assertEqual([p.name for p in self.data.glob("profile*")], ["profile.json"])

    def test_change_from_the_page(self):
        self.assertEqual(dashboard.profile_form(self.db, []), "")
        profile.save(self.data, {"technologies": {"C++": entry("easy", ["<b>"], ["RAII"])}})
        page = dashboard.profile_form(self.db, [])
        self.assertIn("&lt;b&gt;", page)
        self.assertIn("RAII", page)
        self.assertTrue(profile.change(self.data, {"levels": {"C++": "hard"}}))
        self.assertEqual(profile.load(self.data)["technologies"],
                         {"C++": entry("hard", ["<b>"], ["RAII"])})
        for bad in ({"levels": {"Go": "easy"}}, {"levels": {"C++": "expert"}}, {"levels": 1}, {}):
            self.assertFalse(profile.change(self.data, bad))

    def test_programs_the_person_chose_are_asked_about(self):
        profile.save(self.data, {"technologies": {"React": entry("easy", [], [])}})
        self.assertNotIn("checked", dashboard.profile_form(self.db, []))
        self.assertFalse(profile.change(self.data, {"levels": {}, "programs": ["Paint"]}))
        self.assertFalse(profile.change(self.data, {"levels": {}, "programs": "nmap"}))
        self.assertTrue(profile.change(self.data, {"levels": {}, "programs": ["Burp Suite"]}))
        page = dashboard.profile_form(self.db, [])
        self.assertIn("data-program='Burp Suite' checked", page)
        self.assertIn("data-technology='Burp Suite'", page)  # its level can be set
        with patch("projectale.technologies.pick",
                   lambda names: "Burp Suite" if "Burp Suite" in names else ""):
            made = quiz.make_choice(self.db, self.material(), "m", Model())[1]()
        self.assertEqual((made["technology"], quiz.place(made)), ("Burp Suite", ""))
        # Taken back, it is not asked about any more; levels alone change nothing here.
        self.assertTrue(profile.change(self.data, {"levels": {"Burp Suite": "hard"}}))
        self.assertEqual(profile.programs(self.data), ["Burp Suite"])
        self.assertTrue(profile.change(self.data, {"levels": {}, "programs": []}))
        self.assertEqual(profile.programs(self.data), [])
        self.write('{"technologies": {}, "programs": "nmap"}')
        with self.assertRaises(profile.ProfileError):
            profile.load(self.data)

    def test_plan(self):
        mine = {"technologies": {name: {"level": level} for name, level in
                                 (("React", "easy"), ("Python", "hard"), ("Vue", "easy"))}}
        self.assertEqual(profile.plan(mine, ["React"], [], {}),
                         [("React", "easy")] * 2 + [("React", "medium")] * 2)
        self.assertEqual(profile.plan(mine, ["Python", "React"], ["Vue"], {("React", "easy"): 1}),
                         [("React", "easy")] + [("Python", "hard")] * 2 + [("Vue", "easy")] * 2)
        # Three libraries want six places; system design still gets one.
        libraries = ["Vue", "FastAPI", "PostgreSQL"]
        easy = {"technologies": {name: {"level": "easy"} for name in
                                 [*libraries, "System design", "Python"]}}
        self.assertIn(("System design", "easy"),
                      profile.plan(easy, [*libraries, "System design", "Python"], [], {}))

    def test_a_bad_question_is_left_out(self):
        good = {"line": 1, "question": "q", "options": ["a", "b", "c", "d"], "explanation": "e",
                "concept": "c", "area": "Tools"}
        bad = [{**good, "options": ["a", "b", "c"]}, {**good, "line": 9}, {**good, "question": ""},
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

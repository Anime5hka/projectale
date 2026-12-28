import json
import shutil
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from projectale import knowledge, profile, review
from projectale.storage import Storage

CARD = {"file": "app.py", "question": "Where is data saved?",
        "options": ["file", "memory", "nowhere"],
        "correct": 0, "explanation": "It writes a file.", "quote": "save(data)"}
START = datetime(2026, 1, 1, tzinfo=timezone.utc)
DAY = timedelta(days=1)
LATER = START + DAY  # when a missed question is due


class ReviewTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "app.py").write_text("save(data)\n", encoding="utf-8")
        self.db = Storage(self.root / "test.db")

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def test_a_missed_question_returns_later_until_answered_right(self):
        review.record(self.db, self.root, CARD, 1, START)
        self.assertIsNone(review.next_due(self.db, self.root, START))
        again = review.next_due(self.db, self.root, LATER)
        self.assertTrue(again["review"])
        self.assertFalse(again["known"])  # said next to it: why it is asked again
        self.assertEqual(again["options"][again["correct"]], "file")
        review.record(self.db, self.root, again, again["correct"], LATER)
        # Right once: the next wait is longer.
        self.assertIsNone(review.next_due(self.db, self.root, LATER + 3 * DAY))
        self.assertIsNotNone(review.next_due(self.db, self.root, LATER + 4 * DAY, fresh=False))
        # The first try and the repeat are counted apart.
        self.assertEqual([e.verdict for e in self.db.list_exercises()], ["missed"])
        self.assertEqual(self.db.repeat_score(), (1, 1))

    def test_a_question_saved_before_the_mark_missed_existed_counts_as_missed_everywhere(self):
        review.record(self.db, self.root, CARD, 1, START)
        for data, _ in self.db.waiting_reviews(str(self.root)):
            card = json.loads(data)
            del card["missed"]
            self.db.conn.execute("UPDATE reviews SET card = ?", (json.dumps(card),))
        self.assertEqual(len(review.missed(self.db, self.root)), 1)  # listed as coming back
        self.assertFalse(review.next_due(self.db, self.root, LATER)["known"])

    def test_checks_of_known_answers_take_turns_with_new_questions(self):
        for name, picked in (("known 1", 0), ("known 2", 0), ("missed", 1)):
            review.record(self.db, self.root, {**CARD, "question": name}, picked, START, sure=True)
        now = START + 10 * DAY
        first = review.next_due(self.db, self.root, now)
        self.assertEqual(first["question"], "missed")  # what was not known does not wait
        self.assertFalse(review.will_repeat(self.db, self.root, first))  # so a new one is made
        review.record(self.db, self.root, first, first["correct"], now, sure=True)
        self.assertIsNone(review.next_due(self.db, self.root, now))
        # There is no code for a new question: nothing to wait for.
        old = review.next_due(self.db, self.root, now, fresh=False)
        self.assertEqual((old["question"], old["known"]), ("known 1", True))
        new = {**CARD, "question": "new"}
        self.assertTrue(review.will_repeat(self.db, self.root, new))
        review.record(self.db, self.root, new, 0, now + timedelta(minutes=1), sure=True)
        self.assertEqual(review.next_due(self.db, self.root, now)["question"], "known 1")

    def test_a_new_project_with_the_same_file_names_gets_no_questions_of_a_deleted_one(self):
        gone, new = self.root / "shop", self.root / "blog"
        names = ["app.py", "main.py", "models.py", "utils.py"]
        gone.mkdir()
        for name in names:
            (gone / name).write_text("save(data)\n")
            review.record(self.db, gone, {**CARD, "file": name, "question": name}, 1, START)
        shutil.rmtree(gone)
        new.mkdir()
        for name in names:
            (new / name).write_text("other()\n")
        review.follow(self.db, new)
        self.assertEqual(review.missed(self.db, new), [])
        self.assertEqual(len(review.missed(self.db, gone)), 4)

    def test_an_easy_known_question_is_not_asked_again_above_easy(self):
        def names(level):
            profile.save(self.root, {"technologies": {"React": {"level": level}}})
            return [json.loads(data)["question"] for data in review.due(self.db, self.root, now)]
        now = START + 10 * DAY
        for name, difficulty, picked in (("known easy", "easy", 0), ("missed easy", "easy", 1),
                                         ("known hard", "hard", 0)):
            review.record(self.db, self.root, {**CARD, "question": name, "technology": "React",
                                               "difficulty": difficulty}, picked, START, sure=True)
        self.assertEqual(sorted(names("easy")), ["known easy", "known hard", "missed easy"])
        self.assertEqual(sorted(names("medium")), ["known hard", "missed easy"])
        profile.path(self.root).write_text("{broken", encoding="utf-8")
        self.assertEqual(len(review.due(self.db, self.root, now)), 3)

    def test_an_answer_moves_the_level_of_its_own_technology(self):
        easy = {"level": "easy", "knows": [], "gaps": []}
        profile.save(self.root, {"technologies": {"React": dict(easy), "SQL": dict(easy)}})
        raised = []
        for number, (technology, picked) in enumerate([("React", 0), ("SQL", 1), ("React", 0)]):
            card = {**CARD, "question": f"Q{number}", "concept": f"c{number}", "area": "Tools",
                    "technology": technology, "difficulty": "easy"}
            review.record(self.db, self.root, card, picked, START)
            raised.append(review.raised(self.db, self.root, card))
        self.assertEqual(raised, ["medium", "", "hard"])  # said under the answer
        found = profile.load(self.root)["technologies"]
        self.assertEqual((found["React"]["level"], found["React"]["knows"]),
                         ("hard", ["c0", "c2"]))
        self.assertEqual((found["SQL"]["level"], found["SQL"]["gaps"]), ("easy", ["c1"]))
        self.assertEqual({row[:2] for row in self.db.knowledge()},
                         {("c0", "Tools"), ("c1", "Tools"), ("c2", "Tools")})
        # and the question comes back with them
        again = review.next_due(self.db, self.root, LATER)
        self.assertEqual((again["technology"], again["difficulty"], again["area"]),
                         ("SQL", "easy", "Tools"))
        self.assertEqual(review.raised(self.db, self.root, again), "")  # repeats move no level

    def answer(self, question, picked, level="medium", **card):
        card = {**CARD, "question": question, "concept": "joins", "area": "Databases",
                "technology": "SQL", "difficulty": level, **card}
        review.record(self.db, self.root, card, picked, START, sure=True)
        return card

    def sql(self):
        return profile.load(self.root)["technologies"]["SQL"]

    def test_a_wrong_question_leaves_no_trace_but_is_not_made_again(self):
        start = {"level": "medium", "knows": [], "gaps": []}
        profile.save(self.root, {"technologies": {"SQL": dict(start)}})
        card = self.answer("Q", 1)
        self.assertEqual((self.sql()["level"], self.sql()["gaps"]), ("easy", ["joins"]))
        review.reject(self.db, self.root, card, "two right options", START)
        self.assertEqual(self.sql(), start)
        for table in ("exercises", "concepts", "technologies", "confidence", "reviews", "levels"):
            self.assertEqual(self.db.conn.execute(f"SELECT * FROM {table}").fetchall(), [], table)
        self.assertIsNone(review.next_due(self.db, self.root, LATER))
        self.assertEqual(self.db.technology_questions(["SQL"]), ["Q"])

    def test_a_wrong_question_gives_back_what_other_answers_showed(self):
        profile.save(self.root, {"technologies": {
            "SQL": {"level": "medium", "knows": [], "gaps": []}}})
        self.answer("Right", 0)
        self.assertEqual(self.sql()["level"], "hard")
        card = self.answer("Wrong", 1)
        self.assertEqual((self.sql()["level"], self.sql()["gaps"]), ("medium", ["joins"]))
        review.reject(self.db, self.root, card, "why", START)
        self.assertEqual(self.sql(), {"level": "hard", "knows": ["joins"], "gaps": []})

    def test_a_level_that_was_changed_since_stays(self):
        profile.save(self.root, {"technologies": {
            "SQL": {"level": "medium", "knows": [], "gaps": []}}})
        card = self.answer("By hand", 1)
        profile.change(self.root, {"levels": {"SQL": "hard"}})
        review.reject(self.db, self.root, card, "why", START)
        self.assertEqual(self.sql()["level"], "hard")
        old = self.answer("Old", 1)
        self.answer("New", 1)
        self.assertEqual(self.sql()["level"], "easy")
        review.reject(self.db, self.root, old, "why", START)
        self.assertEqual(self.sql()["level"], "easy")

    def test_a_wrong_repeat_goes_with_its_first_answer(self):
        self.answer("Q", 1)
        again = review.next_due(self.db, self.root, LATER)
        review.record(self.db, self.root, again, again["correct"], LATER)
        review.reject(self.db, self.root, again, "why", LATER)
        self.assertEqual((self.db.repeat_score(), self.db.list_exercises()), ((0, 0), []))

    def test_the_code_goes_with_a_check_only_when_the_question_is_about_it(self):
        prompts = []

        def ask(prompt, model):
            prompts.append(prompt)
            return '{"right": [1], "verdict": "good", "why": "w"}'
        self.assertEqual(review.check(self.root, CARD, 1, ask=ask), (False, "w"))
        self.assertIn("<code>\nsave(data)", prompts[0])
        review.check(self.root, {**CARD, "concept": "joins"}, 1, ask=ask)
        self.assertNotIn("<code>", prompts[1])
        for name in ("../secret.py", "gone.py"):
            review.check(self.root, {**CARD, "file": name}, 1, ask=ask)
            self.assertNotIn("<code>", prompts[-1])

    def twin(self, question="Q again"):
        """Miss "Q", have it put in other words and get it back in them."""
        self.answer("Q", 1)
        words = {**CARD, "question": question, "hint": "", "simple": ""}
        review.reword(self.db, self.root, "Q", words)
        return review.next_due(self.db, self.root, LATER)

    def test_other_words_do_not_undo_an_answer_given_meanwhile(self):
        # They take the model a while, and the question may be on the screen right then.
        self.answer("Q", 1)
        again = review.next_due(self.db, self.root, LATER)
        review.record(self.db, self.root, again, again["correct"], LATER, sure=True)
        saved = self.db.get_review(str(self.root), "Q")
        review.reword(self.db, self.root, "Q", {**CARD, "hint": "", "simple": ""})
        self.assertEqual(self.db.get_review(str(self.root), "Q"), saved)
        self.assertIsNone(review.next_due(self.db, self.root, LATER + 3 * DAY))
        review.reword(self.db, self.root, "gone", {**CARD, "hint": "", "simple": ""})
        self.assertIsNone(self.db.get_review(str(self.root), "gone"))

    def test_a_right_answer_to_the_other_words_closes_the_gap(self):
        twin = self.twin()
        self.assertEqual([row[0] for row in self.db.sure_but_wrong()], ["Q"])
        review.record(self.db, self.root, twin, twin["correct"], LATER, sure=True)
        self.assertEqual(self.db.sure_but_wrong(), [])

    def test_the_progress_page_says_what_became_of_a_missed_question(self):
        from projectale.dashboard import exercise_section
        page = exercise_section(self.db) if self.db.list_exercises() else ""
        self.assertNotIn("then right", page)
        twin = self.twin()
        self.assertIn("Comes back", exercise_section(self.db))
        review.record(self.db, self.root, twin, twin["correct"], LATER, sure=True)
        page = exercise_section(self.db)  # the other words were answered, the first ones are shown
        self.assertIn("Not yet, then right</span>", page)
        due = self.db.waiting_reviews(str(self.root))[0][1]
        self.assertEqual(review.later(self.db, str(self.root)), ({"Q": due}, {"Q": True}))

    def test_a_question_waits_again_when_its_other_words_were_wrong(self):
        twin = self.twin()
        before = json.loads(self.db.get_review(str(self.root), "Q"))
        review.record(self.db, self.root, twin, (twin["correct"] + 1) % 3, LATER, sure=True)
        self.assertEqual([row[0] for row in self.db.sure_but_wrong()], ["Q again"])
        self.assertIsNone(self.db.get_review(str(self.root), "Q"))
        review.reject(self.db, self.root, twin, "why", LATER)
        waiting = [json.loads(card) for card in self.db.due_reviews(str(self.root))]
        before.pop("twin")  # the wrong words are not used again
        self.assertEqual(waiting, [before])
        self.assertEqual([row[0] for row in self.db.sure_but_wrong()], ["Q"])
        self.assertEqual(review.next_due(self.db, self.root, LATER)["question"], "Q")

    def test_other_words_that_are_the_same_words_still_wait(self):
        twin = self.twin("Q")
        review.record(self.db, self.root, twin, twin["correct"], LATER, sure=True)
        self.assertIsNotNone(review.next_due(self.db, self.root, LATER + 4 * DAY, fresh=False))
        self.assertEqual(self.db.sure_but_wrong(), [])

    def test_a_repeat_keeps_the_hint_and_the_simpler_words(self):
        help_words = {"hint": "What survives a restart?", "simple": "Like a diary."}
        review.record(self.db, self.root, {**CARD, **help_words}, 1, START)
        again = review.next_due(self.db, self.root, LATER)
        self.assertEqual({key: again[key] for key in help_words}, help_words)

    def test_says_whether_the_question_comes_back(self):
        self.assertTrue(review.record(self.db, self.root, CARD, 1, START))
        self.assertTrue(review.record(self.db, self.root, CARD, 0, START))  # right: once more
        gone = {**CARD, "file": "gone.py", "question": "Where else?"}
        # Nothing left to ask about
        self.assertFalse(review.record(self.db, self.root, gone, 1, START))

    def test_a_concept_known_at_once_can_become_known_well(self):
        # It was never asked about again, so only concepts missed first could light up on the map.
        card = {**CARD, "concept": "File I/O", "area": "Python"}
        review.record(self.db, self.root, card, 0, START, sure=True)
        self.assertIsNone(review.next_due(self.db, self.root, START + timedelta(days=3)))
        later = START + timedelta(days=5)
        again = review.next_due(self.db, self.root, later)
        self.assertTrue(again["known"])
        self.assertFalse(review.record(self.db, self.root, again, again["correct"], later,
                                       sure=True))  # remembered: done
        self.assertIsNone(review.next_due(self.db, self.root, later + timedelta(days=300)))
        self.assertEqual(knowledge.concepts(self.db.knowledge())[0].level, "strong")

    def test_right_guesses_are_never_known_well(self):
        card = {**CARD, "concept": "File I/O", "area": "Python"}
        review.record(self.db, self.root, card, 0, START, sure=False)
        again = review.next_due(self.db, self.root, START + 2 * DAY)
        review.record(self.db, self.root, again, again["correct"], START + 2 * DAY, sure=False)
        self.assertEqual([e.verdict for e in self.db.list_exercises()], ["guessed"])
        self.assertEqual([row[-1] for row in self.db.knowledge()], [0.5, 0.5])
        self.assertEqual(knowledge.concepts(self.db.knowledge())[0].level, "learning")

    def waits(self, answers):
        """Miss the question, then answer it as given each time it is due: the days between."""
        review.record(self.db, self.root, CARD, 1, START)
        moment, days = START, []
        for right, sure in answers:
            wait = next((n for n in range(1, 60)
                         if review.next_due(self.db, self.root, moment + n * DAY, fresh=False)),
                        None)
            days.append(wait)
            if wait is None:
                break
            moment += wait * DAY
            card = json.loads(json.dumps(  # as sent
                review.next_due(self.db, self.root, moment, fresh=False)))
            review.record(self.db, self.root, card, card["correct"] if right else None, moment,
                          sure=sure)
        return days

    def test_right_repeats_come_less_often_until_the_question_is_done(self):
        self.assertEqual(self.waits([(True, None)] * 4), [1, 4, 17, None])
        self.assertEqual(self.db.repeat_score(), (3, 3))

    def test_a_question_missed_again_needs_more_repeats(self):
        days = self.waits([(True, None), (False, None)] + [(True, None)] * 5)
        self.assertEqual(days[:3], [1, 4, 1])  # the second miss starts from a day again
        self.assertGreater(len(days), 5)

    def test_a_guess_comes_back_sooner_than_a_known_answer_and_is_never_done(self):
        days = self.waits([(True, False)] * 8)
        self.assertLess(days[1], 4)
        self.assertNotIn(None, days)
        self.assertLessEqual(max(days), review.LEARNED.days)

    def test_a_question_saved_before_fsrs_still_works(self):
        old = {**CARD, "concept": "", "area": "", "step": 1,
               "digest": review._digest("save(data)\n")}
        self.db.save_review(str(self.root), CARD["question"], json.dumps(old),
                            review._stamp(START))
        card = review.next_due(self.db, self.root, START)
        self.assertTrue(review.record(self.db, self.root, card, card["correct"], START))
        self.assertIsNotNone(review.next_due(self.db, self.root, START + 4 * DAY))

    def test_the_concept_is_saved_with_first_tries_and_repeats(self):
        card = {**CARD, "concept": "atomic file writes", "area": "Python"}
        review.record(self.db, self.root, card, 1, START)
        again = review.next_due(self.db, self.root, LATER)
        self.assertEqual((again["concept"], again["area"]), ("atomic file writes", "Python"))
        review.record(self.db, self.root, again, again["correct"], LATER)
        self.assertEqual(self.db.concept_names(), ["atomic file writes"])
        self.assertEqual([row[0] for row in self.db.knowledge()], ["atomic file writes"] * 2)
        # No concept: none saved
        review.record(self.db, self.root, {**CARD, "question": "Other?"}, 0, LATER)
        self.assertEqual(self.db.concept_names(), ["atomic file writes"])

    def test_right_answers_are_not_repeated(self):
        review.record(self.db, self.root, CARD, 0, START)
        self.assertIsNone(review.next_due(self.db, self.root, LATER))

    def test_changed_code_drops_the_question(self):
        review.record(self.db, self.root, CARD, None, START)
        (self.root / "app.py").write_text("send(data)\n", encoding="utf-8")
        self.assertIsNone(review.next_due(self.db, self.root, LATER))
        (self.root / "app.py").write_text("save(data)\n", encoding="utf-8")
        self.assertIsNone(review.next_due(self.db, self.root, LATER))

    def test_a_missed_concept_returns_even_when_the_code_changed(self):
        # General knowledge stays true when the AI edits the file; only the quote may be gone.
        card = {**CARD, "concept": "atomic file writes", "area": "Python"}
        review.record(self.db, self.root, card, None, START)
        (self.root / "app.py").write_text("x = 1\nsave(data)\n", encoding="utf-8")
        self.assertEqual(review.next_due(self.db, self.root, LATER)["quote"], "save(data)")
        (self.root / "app.py").write_text("send(data)\n", encoding="utf-8")
        again = review.next_due(self.db, self.root, LATER)
        self.assertEqual((again["question"], again["quote"]), (CARD["question"], ""))
        (self.root / "app.py").unlink()
        self.assertEqual(review.next_due(self.db, self.root, LATER)["quote"], "")
        review.record(self.db, self.root, again, None, LATER)  # missed again, the file is gone
        self.assertIsNone(review.next_due(self.db, self.root, LATER))
        self.assertIsNotNone(review.next_due(self.db, self.root, LATER + DAY))
        # Missed with no file
        review.record(self.db, self.root, {**card, "question": "New?"}, None, LATER)
        self.assertIsNotNone(review.next_due(self.db, self.root, LATER + 2 * DAY))

    def test_a_project_question_does_not_come_back_when_claude_rewrote_the_file_before_the_answer(
            self):
        # It is made while Claude still works on the task, so the file may change on the screen.
        made = review.version(self.root, "app.py")
        for quote, stays in (("save(data)", True), ("", False)):  # the lines it is about are there
            (self.root / "app.py").write_text("save(data)\n", encoding="utf-8")
            card = {**CARD, "question": f"Q {quote}", "quote": quote, "made": made}
            self.assertFalse(review.changed(self.root, card))
            (self.root / "app.py").write_text("import json\nsave(data)\n", encoding="utf-8")
            self.assertEqual(review.changed(self.root, card), not stays)
            self.assertEqual(review.record(self.db, self.root, card, 1, START), stays)
        self.assertFalse(review.changed(self.root, {**card, "concept": "File I/O"}))  # general
        (self.root / "app.py").unlink()
        self.assertTrue(review.changed(self.root, card))

    def test_an_architecture_question_still_needs_the_same_code(self):
        card = {**CARD, "concept": "Project architecture", "area": "Architecture", "quote": ""}
        review.record(self.db, self.root, card, None, START)
        (self.root / "app.py").write_text("send(data)\n", encoding="utf-8")
        self.assertIsNone(review.next_due(self.db, self.root, LATER))


if __name__ == "__main__":
    unittest.main()

import json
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
        self.assertEqual(again["options"][again["correct"]], "file")
        review.record(self.db, self.root, again, again["correct"], LATER)
        # Right once: the next wait is longer.
        self.assertIsNone(review.next_due(self.db, self.root, LATER + 3 * DAY))
        self.assertIsNotNone(review.next_due(self.db, self.root, LATER + 4 * DAY))
        # The first try and the repeat are counted apart.
        self.assertEqual([e.verdict for e in self.db.list_exercises()], ["missed"])
        self.assertEqual(self.db.repeat_score(), (1, 1))

    def test_an_answer_moves_the_level_of_its_own_technology(self):
        easy = {"level": "easy", "knows": [], "gaps": []}
        profile.save(self.root, {"technologies": {"React": dict(easy), "SQL": dict(easy)}})
        for number, (technology, picked) in enumerate([("React", 0), ("SQL", 1), ("React", 0)]):
            review.record(self.db, self.root, {
                **CARD, "question": f"Q{number}", "concept": f"c{number}", "area": "Tools",
                "technology": technology, "difficulty": "easy"}, picked, START)
        found = profile.load(self.root)["technologies"]
        self.assertEqual((found["React"]["level"], found["React"]["knows"]),
                         ("medium", ["c0", "c2"]))
        self.assertEqual((found["SQL"]["level"], found["SQL"]["gaps"]), ("easy", ["c1"]))
        self.assertEqual({row[:2] for row in self.db.knowledge()},
                         {("c0", "Tools"), ("c1", "Tools"), ("c2", "Tools")})
        # and the question comes back with them
        again = review.next_due(self.db, self.root, LATER)
        self.assertEqual((again["technology"], again["difficulty"], again["area"]),
                         ("SQL", "easy", "Tools"))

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
                         if review.next_due(self.db, self.root, moment + n * DAY)), None)
            days.append(wait)
            if wait is None:
                break
            moment += wait * DAY
            card = json.loads(json.dumps(review.next_due(self.db, self.root, moment)))  # as sent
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

    def test_an_architecture_question_still_needs_the_same_code(self):
        card = {**CARD, "concept": "Project architecture", "area": "Architecture", "quote": ""}
        review.record(self.db, self.root, card, None, START)
        (self.root / "app.py").write_text("send(data)\n", encoding="utf-8")
        self.assertIsNone(review.next_due(self.db, self.root, LATER))


if __name__ == "__main__":
    unittest.main()

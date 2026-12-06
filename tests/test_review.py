import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from projectale import review
from projectale.storage import Storage

CARD = {"file": "app.py", "question": "Where is data saved?", "options": ["file", "memory", "nowhere"],
        "correct": 0, "explanation": "It writes a file.", "quote": "save(data)"}
START = datetime(2026, 1, 1, tzinfo=timezone.utc)
LATER = START + review.DELAY + timedelta(seconds=1)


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
        self.assertIsNone(review.next_due(self.db, self.root, LATER + timedelta(days=30)))
        # The first try and the repeat are counted apart.
        self.assertEqual([e.verdict for e in self.db.list_exercises()], ["missed"])
        self.assertEqual(self.db.repeat_score(), (1, 1))

    def test_the_concept_is_saved_with_first_tries_and_repeats(self):
        card = {**CARD, "concept": "atomic file writes", "area": "Python"}
        review.record(self.db, self.root, card, 1, START)
        again = review.next_due(self.db, self.root, LATER)
        self.assertEqual((again["concept"], again["area"]), ("atomic file writes", "Python"))
        review.record(self.db, self.root, again, again["correct"], LATER)
        self.assertEqual(self.db.concept_names(), ["atomic file writes"])
        self.assertEqual([row[0] for row in self.db.knowledge()], ["atomic file writes"] * 2)
        review.record(self.db, self.root, {**CARD, "question": "Other?"}, 0, LATER)  # no concept: none saved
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
        self.assertIsNotNone(review.next_due(self.db, self.root, LATER + review.DELAY))
        review.record(self.db, self.root, {**card, "question": "New?"}, None, LATER)  # missed with no file
        self.assertIsNotNone(review.next_due(self.db, self.root, LATER + review.DELAY * 2))

    def test_an_architecture_question_still_needs_the_same_code(self):
        card = {**CARD, "concept": "Project architecture", "area": "Architecture", "quote": ""}
        review.record(self.db, self.root, card, None, START)
        (self.root / "app.py").write_text("send(data)\n", encoding="utf-8")
        self.assertIsNone(review.next_due(self.db, self.root, LATER))


if __name__ == "__main__":
    unittest.main()

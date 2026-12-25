import json
import re
import unittest

from projectale.models import SKILLS
from projectale.techniques import MERGED, TECHNIQUES_PATH, load_techniques


class TechniqueBaseTest(unittest.TestCase):
    def test_base_is_consistent(self):
        techniques = load_techniques()
        ids = [t.id for t in techniques]
        self.assertEqual(len(ids), len(set(ids)), "duplicate id")
        self.assertEqual({t.skill for t in techniques}, set(SKILLS))
        for t in techniques:
            self.assertTrue(t.name and t.summary and t.signs and t.details
                            and t.example and t.not_a_problem_when, t.id)
            self.assertTrue(t.source.startswith("https://"), t.id)

    def test_merged_ids_lead_to_a_practice_that_exists(self):
        ids = {t.id for t in load_techniques()}
        self.assertEqual({new for new in MERGED.values() if new not in ids}, set())
        self.assertEqual({old for old in MERGED if old in ids}, set())

    def test_every_practice_has_russian_text(self):
        path = TECHNIQUES_PATH.with_name("techniques.ru.json")
        russian = json.loads(path.read_text(encoding="utf-8"))
        for t in load_techniques():
            for field in ("name", "summary", "details"):
                self.assertRegex(russian[t.id][field], re.compile("[а-яё]", re.I), t.id)


if __name__ == "__main__":
    unittest.main()

import unittest

from projectale.models import SKILLS
from projectale.techniques import load_techniques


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


if __name__ == "__main__":
    unittest.main()

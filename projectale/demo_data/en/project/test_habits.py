import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

import habits


class HabitsTest(unittest.TestCase):
    def run_app(self, *inputs):
        with patch("builtins.input", side_effect=inputs), patch("builtins.print"):
            habits.main()

    def test_add_mark_unmark_persist(self):
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(habits, "DATA", Path(folder) / "habits.json"):
                self.run_app("a", "Read", "1", "a", "Read", "9", "q")
                self.assertEqual(habits.load(), {"Read": [date.today().isoformat()]})
                self.run_app("1", "q")
                self.assertEqual(habits.load(), {"Read": []})

    def test_rename_delete_export(self):
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(habits, "DATA", Path(folder) / "habits.json"):
                self.run_app("a", "Read", "a", "Run", "1", "r", "1", "Run", "r", "1", "Books", "q")
                today = date.today().isoformat()
                self.assertEqual(list(habits.load().items()), [("Books", [today]), ("Run", [])])
                self.run_app("e", "d", "2", "n", "d", "9", "q")
                self.assertEqual(list(habits.load()), ["Books", "Run"])
                csv_text = (Path(folder) / "habits.csv").read_text(encoding="utf-8-sig")
                self.assertEqual(csv_text.splitlines(), ["habit,date", f"Books,{today}"])
                self.run_app("d", "2", "y", "s", "q")
                self.assertEqual(habits.load(), {"Books": [today]})

    def test_stats_and_remind(self):
        today = date(2026, 3, 8)
        data = {"Read": ["2026-03-01", "2026-03-02", "2026-03-08"], "Run": []}
        with patch("builtins.print") as out:
            habits.show_stats(data, today)
        text = "\n".join(call.args[0] for call in out.call_args_list)
        self.assertIn("2/7", text)  # 1 March is outside the 7 days
        self.assertIn("Overall: 14%", text)
        with patch("builtins.print") as out:
            habits.remind(data, today)
        out.assert_called_once_with("Still to do today: Run")
        with patch("builtins.print") as out:
            habits.remind({"Read": data["Read"]}, today)
        out.assert_not_called()

    def test_keypress_after_midnight_keeps_yesterday(self):
        before, after = date(2026, 3, 1), date(2026, 3, 2)
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(habits, "DATA", Path(folder) / "habits.json"):
                habits.save({"Read": ["2026-03-01"]})
                with patch.object(habits, "date") as clock:
                    clock.today.return_value = before

                    def answers():
                        clock.today.return_value = after  # midnight passes at the prompt
                        yield "1"  # typed on the old screen: only redraws
                        yield "1"  # typed on the new screen: marks the new day
                        yield "q"

                    replies = answers()
                    with patch("builtins.input", lambda _: next(replies)), patch("builtins.print"):
                        habits.main()
                self.assertEqual(habits.load(), {"Read": ["2026-03-01", "2026-03-02"]})

    def test_streak(self):
        today = date(2026, 3, 1)
        self.assertEqual(habits.streak([], today), 0)
        self.assertEqual(habits.streak(["2026-02-27", "2026-02-28"], today), 2)
        self.assertEqual(habits.streak(["2026-02-28", "2026-03-01"], today), 2)
        self.assertEqual(habits.streak(["2026-02-27"], today), 0)


if __name__ == "__main__":
    unittest.main()

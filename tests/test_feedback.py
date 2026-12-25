import sqlite3
import tempfile
import unittest
from pathlib import Path

from projectale import feedback
from projectale.exercises import Exercise
from projectale.models import Finding, Message, Report, Session
from projectale.storage import Storage


class FeedbackTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "test.db"
        self.db = Storage(self.path)
        self.finding = Finding("verification", 0, "no check in SecretProject", "give-a-check",
                               "one", "two")
        self.db.save_session(Session("s1", "claude_code", "C:/SecretProject", title="SecretProject",
                                     messages=[Message("user", "text", "fix SecretProject")]))
        self.db.save_report(Report("s1", "now", "m", [self.finding]))

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def test_counts_the_understood_answers(self):
        for number, verdict in enumerate(("good", "good", "missed")):
            self.db.save_exercise(Exercise("2026-12-01T10:00:00+00:00", "/p", "a.py", f"q{number}",
                                           "a", verdict, "f"))
        self.assertIn("Quiz answers understood: 2 of 3", feedback.build(self.db, "", False))

    def test_the_dashboard_shows_everything_before_github(self):
        from projectale.dashboard import feedback_page
        form = feedback_page(self.db, {})
        self.assertIn("<textarea", form)
        self.assertNotIn("github.com", form)  # nothing to open before the text is shown
        self.db.save_rating("s1", self.finding, True)
        shown = feedback_page(self.db, {"comment": ["<b>nice</b>"], "preview": ["1"]})
        self.assertIn("&lt;b&gt;nice&lt;/b&gt;", shown)
        self.assertIn("Findings rated right: 1 of 1", shown)
        self.assertIn("https://github.com/Anime5hka/projectale/issues/new?", shown)
        self.assertNotIn("SecretProject", shown)  # finding texts only when asked
        self.assertIn("SecretProject", feedback_page(self.db, {"texts": ["1"], "preview": ["1"]}))

    def test_both_versions_are_kept(self):
        self.assertEqual(self.db.get_latest_report("s1").findings, [self.finding])

    def test_session_text_only_when_asked(self):
        self.db.save_rating("s1", self.finding, True)
        self.db.save_note("s1", self.finding, "good, password=hunter2222", 2)
        report = feedback.build(self.db, "nice, mail me a@b.com", with_texts=False)
        self.assertIn("give-a-check: right, preferred version 2", report)
        for private in ("SecretProject", "hunter2222", "a@b.com"):
            self.assertNotIn(private, report)
        self.assertIn("Version 2: two", feedback.build(self.db, "", with_texts=True))

    def test_long_text_is_not_put_in_the_link(self):
        self.assertTrue(feedback.issue_url("short")[1])
        url, filled = feedback.issue_url("я" * 5000)
        self.assertFalse(filled)
        self.assertNotIn("body=", url)

    def test_a_database_without_the_new_tables_still_opens(self):
        self.db.close()
        old = sqlite3.connect(self.path)
        old.executescript("DROP TABLE alternatives; DROP TABLE notes;")
        old.close()
        self.db = Storage(self.path)
        self.assertEqual(self.db.get_latest_report("s1").findings[0].alternative, "")


if __name__ == "__main__":
    unittest.main()


class ReleaseVersionTest(unittest.TestCase):
    def test_the_plugin_version_is_reported(self):
        import json
        from pathlib import Path

        from projectale.feedback import release_version
        manifest = Path(__file__).resolve().parent.parent / ".claude-plugin" / "plugin.json"
        self.assertEqual(release_version(), json.loads(manifest.read_text())["version"])

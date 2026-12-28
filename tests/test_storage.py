import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from projectale.exercises import Exercise
from projectale.models import Finding, Message, Report, Session, local_day
from projectale.storage import Storage


class DatesTest(unittest.TestCase):
    @unittest.skipUnless(hasattr(time, "tzset"), "Windows has no way to change the zone")
    def test_a_date_is_the_one_where_the_person_is(self):
        self.addCleanup(time.tzset)
        for zone, day in (("XXX-5", "2026-12-26"), ("XXX8", "2026-12-25"), ("UTC0", "2026-12-25")):
            with mock.patch.dict(os.environ, {"TZ": zone}):
                time.tzset()
                self.assertEqual(local_day("2026-12-25T22:10:00.123Z"), day, zone)
                self.assertEqual(local_day("2026-12-25"), "2026-12-25")  # no zone: as it is
                self.assertEqual(local_day("someday"), "someday")


class StorageTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Storage(Path(self.tmp.name) / "test.db")

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def make_session(self, n_messages=2):
        return Session(
            id="s1", source="claude_code", project="C:/demo",
            started_at="2026-12-02T10:00:00Z", title="Demo",
            messages=[Message("user", "text", f"msg {i}") for i in range(n_messages)],
        )

    def test_sure_but_wrong_keeps_only_the_gaps_still_there(self):
        for at, question, sure, correct in (
                ("01", "sure and wrong", True, False), ("02", "guessed wrong", False, False),
                ("03", "sure and right", True, True), ("04", "learned since", True, False),
                ("05", "learned since", True, True), ("06", "newest", True, False)):
            self.db.save_confidence(at, "/p", "a.py", question, sure, correct)
        self.assertEqual([row[0] for row in self.db.sure_but_wrong()],
                         ["newest", "sure and wrong"])

    def test_earlier_questions_are_those_of_the_technologies_asked_for(self):
        for question, technology in (("q1", "React"), ("q2", "SQL"), ("q3", "React")):
            self.db.save_technology("/p", question, technology, "easy")
        self.assertEqual(self.db.technology_questions(["React"]), ["q3", "q1"])

    def test_session_roundtrip(self):
        self.db.save_session(self.make_session())
        s = self.db.get_session("s1")
        self.assertEqual(s.title, "Demo")
        self.assertEqual([m.text for m in s.messages], ["msg 0", "msg 1"])

    def test_resaving_replaces_messages(self):
        self.db.save_session(self.make_session(2))
        self.db.save_session(self.make_session(5))  # the session grew
        self.assertEqual(len(self.db.get_session("s1").messages), 5)
        self.assertEqual(len(self.db.list_sessions()), 1)

    def test_findings_of_a_merged_technique_move_to_the_one_that_took_its_place(self):
        self.db.save_session(self.make_session())
        old = Finding("task_setting", 0, "p", "name-the-boundaries", "a")
        self.db.save_report(Report("s1", "now", "m", [old]))
        self.db.save_rating("s1", old, True)
        self.db.conn.execute("PRAGMA user_version = 0")  # as a database from before the merge
        self.db.close()
        self.db = Storage(Path(self.tmp.name) / "test.db")
        self.assertEqual([f.technique_id for f in self.db.get_latest_report("s1").findings],
                         ["limit-the-scope"])
        self.assertEqual(self.db.conn.execute("SELECT technique_id FROM ratings").fetchall(),
                         [("limit-the-scope",)])

    def test_missing_session(self):
        self.assertIsNone(self.db.get_session("nope"))

    def test_report_roundtrip(self):
        self.db.save_session(self.make_session())
        finding = Finding("decomposition", 1, "Asked for everything at once",
                          "small-steps", "Split the task into 3 prompts")
        self.db.save_report(Report("s1", "2026-12-02T11:00:00Z", "claude", [finding]))
        r = self.db.get_latest_report("s1")
        self.assertEqual((r.findings, r.good), ([finding], ""))
        self.db.save_report(Report("s1", "2026-12-02T12:00:00Z", "claude", good="Named the file"))
        self.assertEqual(self.db.get_latest_report("s1").good, "Named the file")


class StoredSecretsTest(unittest.TestCase):
    def test_the_stored_copy_is_masked(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Storage(Path(tmp) / "test.db")
            db.save_session(Session("a", "claude_code", "p", title="token=abcdef123456",
                                    messages=[Message("user", "text", "password=hunter2222")]))
            saved = db.get_session("a")
            db.close()
        self.assertNotIn("hunter2222", saved.messages[0].text)
        self.assertNotIn("abcdef123456", saved.title)  # pragma: allowlist secret


if __name__ == "__main__":
    unittest.main()


class KnowledgeTest(unittest.TestCase):
    def test_answers_are_joined_to_their_concept(self):
        with tempfile.TemporaryDirectory() as tmp, Storage(Path(tmp) / "k.db") as db:
            db.save_concept("/p", "Why await?", "app.py", "async/await", "Python")
            db.save_exercise(Exercise("2026-12-01T00:00:00+00:00", "/p", "app.py", "Why await?",
                                      "x", "missed", "f"))
            db.save_repeat("2026-12-03T00:00:00+00:00", "/p", "Why await?", True)
            db.save_exercise(Exercise("2026-12-02T00:00:00+00:00", "/p", "app.py", "No concept",
                                      "x", "good", "f"))
            self.assertEqual([(r[0], r[5]) for r in db.knowledge()],
                             [("async/await", 0.0), ("async/await", 1.0)])
            self.assertEqual(db.concept_names(), ["async/await"])

    def test_concept_names_differing_in_case_are_listed_once(self):
        with tempfile.TemporaryDirectory() as tmp, Storage(Path(tmp) / "k.db") as db:
            db.save_concept("/p", "Q1", "a.py", "CORS", "Web & HTTP")
            db.save_concept("/p", "Q2", "a.py", "cors ", "Web & HTTP")
            db.save_concept("/p", "Q3", "a.py", "SQL JOIN", "Databases")
            # The latest spelling, as in the graph
            self.assertEqual(db.concept_names(), ["cors", "SQL JOIN"])


@unittest.skipIf(os.name == "nt", "Windows has no such file modes")
class PrivateTest(unittest.TestCase):
    def test_only_the_person_can_read_what_is_stored(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / ".projectale"
            folder.mkdir(mode=0o755)  # as older versions left it
            Storage(folder / "projectale.db").close()
            self.assertEqual(folder.stat().st_mode & 0o777, 0o700)
            self.assertEqual((folder / "projectale.db").stat().st_mode & 0o777, 0o600)

import json
import re
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from projectale import i18n
from projectale.__main__ import is_new, suggestion
from projectale.dashboard import index_page, make_server, session_page, techniques_page
from projectale.models import Finding, Message, Report, Session
from projectale.storage import Storage
from projectale.techniques import load_frameworks, load_techniques


def make_session(ended="2026-12-01T10:00:00"):
    return Session("s1", "claude_code", "C:/demo", "2026-12-01T09:00:00", ended, "Demo",
                   [Message("user", "text", "fix the bug")])


class LanguageTest(unittest.TestCase):
    def test_russian_word_forms(self):
        with mock.patch.object(i18n, "LANG", "ru"):
            self.assertEqual([i18n.count(n, "finding") for n in (1, 3, 5, 11, 21, 22, 112)],
                             ["1 замечание", "3 замечания", "5 замечаний", "11 замечаний",
                              "21 замечание", "22 замечания", "112 замечаний"])
        self.assertEqual(i18n.count(1, "finding"), "1 finding")
        self.assertEqual(i18n.count(2, "finding"), "2 findings")

    def test_every_string_has_both_languages(self):
        for key, pair in i18n.STRINGS.items():
            self.assertEqual(len(pair), 2, key)
            self.assertEqual(re.findall(r"{\w+}", pair[0]), re.findall(r"{\w+}", pair[1]), key)

    def test_every_technique_is_translated(self):
        names = json.loads(Path(i18n.__file__).with_name("techniques.ru.json").read_text(encoding="utf-8"))
        ids = {x.id for x in load_techniques()} | {x.id for x in load_frameworks()}
        self.assertEqual(set(names), ids)
        self.assertEqual(load_techniques(lang="ru")[0].name, names[load_techniques()[0].id]["name"])
        self.assertNotIn("Пре-мортем", [x.name for x in load_frameworks()])  # the analyzer reads English

    def test_russian_dashboard(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(i18n, "LANG", "ru"):
            db = Storage(Path(tmp) / "test.db")
            db.save_session(make_session())
            db.save_report(Report("s1", "now", "m", [Finding("verification", 0, "p", "give-a-check", "a")]))
            index, library = index_page(db), techniques_page(db)
            db.close()
        self.assertIn("<html lang='ru'>", index)
        self.assertIn("Твой прогресс", index)
        self.assertIn("1 замечание", index)
        self.assertIn("Проверка", library)


class NewSessionTest(unittest.TestCase):
    def test_new_until_analyzed_and_again_when_it_grows(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Storage(Path(tmp) / "test.db")
            session = make_session()
            self.assertTrue(is_new(db, session))
            self.assertEqual(suggestion(db, [session], "C:/demo")[1][:2], ["analyze", "--project"])
            db.save_session(session)
            self.assertTrue(is_new(db, session))  # stored, but never analyzed
            db.save_report(Report("s1", "now", "m"))
            self.assertFalse(is_new(db, session))
            self.assertEqual(suggestion(db, [session], "C:/demo")[1][0], "quiz")
            self.assertTrue(is_new(db, make_session(ended="2026-12-01T11:00:00")))
            db.close()


class RatingTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "test.db"
        db = Storage(self.path)
        db.save_session(make_session())
        db.save_report(Report("s1", "now", "m", [Finding("verification", 0, "p", "give-a-check", "a", "b")]))
        db.close()
        self.server = make_server(self.path, 0)
        self.thread = threading.Thread(target=self.server.serve_forever)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.tmp.cleanup()

    def post(self, data, token):
        request = Request(self.base + "/rate", json.dumps(data).encode(), method="POST",
                          headers={"Content-Type": "application/json", "X-Projectale-Token": token})
        try:
            return urlopen(request).status
        except HTTPError as error:
            return error.code

    def test_rating_needs_the_page_token(self):
        page = urlopen(self.base + "/session?id=s1").read().decode()
        token = re.search(r"name='projectale-token' content='([^']+)'", page).group(1)
        self.assertIn("data-technique='give-a-check'", page)
        finding = {"session": "s1", "index": 0, "technique": "give-a-check"}

        self.assertEqual(self.post({**finding, "correct": False}, "wrong"), 403)
        self.assertEqual(self.post({**finding, "correct": False}, ""), 403)
        self.assertEqual(self.post({**finding, "technique": "made-up", "correct": True}, token), 400)
        self.assertEqual(self.post({**finding, "index": True, "correct": True}, token), 400)
        self.assertEqual(self.post({**finding, "choice": 7}, token), 400)

        self.assertEqual(self.post({**finding, "correct": False}, token), 204)
        self.assertEqual(self.post({**finding, "choice": 2}, token), 204)
        db = Storage(self.path)
        self.assertEqual(db.get_ratings(), {("s1", 0, "give-a-check"): False})
        self.assertEqual(db.get_notes()[("s1", 0, "give-a-check")], ("", 2))
        self.assertIn("data-correct='no' data-choice='2'", session_page(db, "s1"))
        db.close()

    def test_other_host_names_are_refused(self):
        request = Request(self.base + "/rate", b"{}", method="POST", headers={"Host": "evil.example"})
        with self.assertRaises(HTTPError) as error:
            urlopen(request)
        self.assertEqual(error.exception.code, 403)


if __name__ == "__main__":
    unittest.main()

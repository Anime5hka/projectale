import io
import json
import os
import re
import tempfile
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from projectale import i18n, profile, review, technologies
from projectale.__main__ import is_new, suggestion
from projectale.dashboard import (
    index_page,
    knowledge_page,
    make_server,
    project_filter,
    rows,
    session_page,
    techniques_page,
)
from projectale.llm import LLMError
from projectale.models import Finding, Message, Report, Session, Tip
from projectale.sessions import project_list
from projectale.storage import Storage
from projectale.techniques import load_frameworks, load_techniques


def make_session(ended="2026-12-01T10:00:00"):
    return Session("s1", "claude_code", "C:/demo", "2026-12-01T09:00:00", ended, "Demo",
                   [Message("user", "text", "fix the bug")])


class LanguageTest(unittest.TestCase):
    def test_other_cyrillic_languages_are_not_russian(self):
        # Kazakh and Ukrainian prompts got questions and reviews in Russian.
        for text in ("Маған тапсырмалар тізімін жасап бер, өтінемін", "Бұл қатені түзет",
                     "Зроби мені список справ, будь ласка",
                     "Додай пошук нотаток за словом і тегами"):
            self.assertFalse(i18n.writes_russian(text), text)
        for text in ("сделай список дел", "хорошо", "Ёлка", "почини login в app.py, пожалуйста",
                     "сделай сайт про Қазақстан и историю города Шымкент для школы",
                     "привет, Әсел, добавь поиск",
                     # file names and a pasted log outweighed the words of the person
                     "почини Header.tsx и App.tsx в src/components/navigation",
                     "что это?\nTypeError: Cannot read properties of undefined (reading 'map')\n"
                     "    at renderCart (src/components/Cart.tsx:14:22)",
                     "сделай так:\n```\nconst total = items.length\nreturn total\n```"):
            self.assertTrue(i18n.writes_russian(text), text)
        for text in ("make a todo list", "", "123", "fix the страница in app.py",
                     "translate the title «Мой сад» in index.html to English please",
                     "TypeError: x is not a function\nfix it", "```\nпривет\n```"):
            self.assertFalse(i18n.writes_russian(text), text)

    def test_subjects_have_russian_names_and_products_keep_theirs(self):
        self.assertEqual(i18n.technology("Web security"), "Web security")
        with mock.patch.object(i18n, "LANG", "ru"):
            self.assertEqual([i18n.technology(name) for name in ("Web security", "Git", "")],
                             ["Веб-безопасность", "Git", ""])
            self.assertLessEqual(set(i18n.TECHNOLOGIES_RU), {
                *technologies.SUBJECTS, "Vector databases", "Chrome extensions"})

    def test_russian_word_forms(self):
        with mock.patch.object(i18n, "LANG", "ru"):
            self.assertEqual([i18n.count(n, "finding") for n in (1, 3, 5, 11, 21, 22, 112)],
                             ["1 замечание", "3 замечания", "5 замечаний", "11 замечаний",
                              "21 замечание", "22 замечания", "112 замечаний"])
        self.assertEqual(i18n.count(1, "finding"), "1 finding")
        self.assertEqual(i18n.count(2, "finding"), "2 findings")

    def test_totals_agree_with_their_numbers(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(i18n, "LANG", "ru"):
            db = Storage(Path(tmp) / "test.db")
            db.save_session(Session("a", "claude_code", "/p", "2026-12-01", "2026-12-01", "App"))
            db.save_report(Report("a", "now", "m",
                                  [Finding("verification", 0, "p", "give-a-check", "a")],
                                  [Tip(0, "x", "why", "example")]))
            html = index_page(db)
            db.close()
        self.assertIn("<p class='subtitle'>1 сессия разобрана, 1 замечание, 1 идея</p>", html)

    def test_the_dashboard_names_technologies_in_russian_as_the_program_does(self):
        script = (Path(__file__).parent.parent / "projectale" / "dashboard.js").read_text("utf-8")
        for name, russian in i18n.TECHNOLOGIES_RU.items():
            self.assertIn(f'"{name}": "{russian}"', script)

    def test_enter_after_an_answer_leaves_focused_controls_alone(self):
        # Enter on "Explain it more simply" went on to the next question instead.
        script = (Path(__file__).parent.parent / "projectale" / "dashboard.js").read_text("utf-8")
        enter = next(x for x in script.splitlines() if 'key === "Enter"' in x and "go.click" in x)
        self.assertIn('!document.activeElement.closest("button, a, select")', enter)

    def test_a_held_enter_does_not_leave_the_explanation(self):
        # The first press answered, the repeats pressed "Next question" at once.
        script = (Path(__file__).parent.parent / "projectale" / "dashboard.js").read_text("utf-8")
        self.assertIn('event.repeat && event.key === "Enter" && event.target.closest("button")',
                      script)
        self.assertIn("if (onKey && !event.repeat", script)

    def test_a_long_word_does_not_widen_the_page(self):
        css = (Path(__file__).parent.parent / "projectale" / "dashboard.css").read_text("utf-8")
        body = next(x for x in css.splitlines() if x.startswith("body {"))
        self.assertIn("overflow-wrap: break-word", body)

    def test_projects_says_when_there_are_none(self):
        from projectale.__main__ import cmd_projects
        printed = io.StringIO()
        with mock.patch("projectale.__main__.read_sessions", return_value=[]), \
                redirect_stdout(printed):
            cmd_projects(None)  # it printed "Choose a project" over an empty list
        self.assertIn(i18n.t("no_projects")[:30], printed.getvalue())
        self.assertNotIn(i18n.t("pick_folder"), printed.getvalue())

    def test_a_wrong_number_is_refused(self):
        from projectale.__main__ import build_parser
        for wrong in (["analyze", "--last", "-1"], ["quiz", "--count", "0"],
                      ["analyze", "--last", "two"], ["dashboard", "--port", "99999"]):
            with redirect_stderr(io.StringIO()) as printed, self.assertRaises(SystemExit):
                build_parser().parse_args(wrong)
            self.assertRegex(printed.getvalue(), "must be a (whole )?number")
        self.assertEqual(build_parser().parse_args(["analyze", "--last", "3"]).last, 3)

    def test_version_can_be_asked(self):
        from projectale.__main__ import build_parser
        from projectale.feedback import release_version
        printed = io.StringIO()
        with redirect_stdout(printed), self.assertRaises(SystemExit) as stop:
            build_parser().parse_args(["--version"])
        self.assertEqual(stop.exception.code, 0)
        self.assertEqual(printed.getvalue().strip(), f"projectale {release_version()}")

    def test_long_lists_show_five_rows_and_keep_the_rest(self):
        with mock.patch.object(i18n, "LANG", "ru"):
            html = rows([str(n) for n in range(12)])
            self.assertEqual(rows(["a"] * 6).count("<li>a</li>"), 6)  # one more is not hidden
            self.assertNotIn("<details", rows(["a"] * 6))
        shown, rest = html.split("<details class='rest'>")
        self.assertEqual((shown.count("<li>"), rest.count("<li>")), (5, 7))
        self.assertIn("<summary>Ещё 7</summary>", rest)

    def test_every_string_has_both_languages(self):
        for key, pair in i18n.STRINGS.items():
            self.assertEqual(len(pair), 2, key)
            self.assertEqual(re.findall(r"{\w+}", pair[0]), re.findall(r"{\w+}", pair[1]), key)

    def test_every_technique_is_translated(self):
        names = json.loads(Path(i18n.__file__).with_name("techniques.ru.json")
                           .read_text(encoding="utf-8"))
        ids = {x.id for x in load_techniques()} | {x.id for x in load_frameworks()}
        self.assertEqual(set(names), ids)
        self.assertEqual(load_techniques(lang="ru")[0].name, names[load_techniques()[0].id]["name"])
        # The analyzer reads English
        self.assertNotIn("Пре-мортем", [x.name for x in load_frameworks()])

    def test_russian_dashboard(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(i18n, "LANG", "ru"):
            db = Storage(Path(tmp) / "test.db")
            db.save_session(make_session())
            db.save_report(Report("s1", "now", "m",
                                  [Finding("verification", 0, "p", "give-a-check", "a")]))
            index, library = index_page(db), techniques_page(db)
            db.close()
        self.assertIn("<html lang='ru'>", index)
        self.assertIn("Твой прогресс", index)
        self.assertIn("1 замечание", index)
        self.assertIn("Проверка", library)


    def test_the_release_badge_shows_the_current_version(self):
        # The badges are files in the repo (shields.io did not load for a reader), so the
        # version in this one has to be changed with each release.
        root = Path(i18n.__file__).parents[1]
        version = re.search(r'^version = "(.+)"$', (root / "pyproject.toml").read_text("utf-8"),
                            re.M).group(1)
        badge = (root / "docs/assets/badge-release.svg").read_text("utf-8")
        self.assertIn(f"release: v{version}", badge)

    def test_the_agent_skill_does_not_take_the_plugins_command(self):
        # Claude Code loads SKILL.md at the plugin root as a skill; named "projectale" it took the
        # /projectale command, and the plugin's own command was refused at start.
        skill = Path(i18n.__file__).parents[1] / "SKILL.md"
        name = re.search(r"^name: (.+)$", skill.read_text(encoding="utf-8"), re.M).group(1)
        self.assertNotEqual(name.strip(), "projectale")

    def test_header_keeps_room_when_the_nav_wraps(self):
        # on a phone the nav wraps to two lines and the brand touched the top of the screen
        css = Path(i18n.__file__).with_name("dashboard.css").read_text(encoding="utf-8")
        self.assertRegex(css, r"\.top \{[^}]*padding-block: 1\.25rem;")

    def test_dark_unless_light_was_chosen(self):
        css = Path(i18n.__file__).with_name("dashboard.css").read_text(encoding="utf-8")
        self.assertNotIn("prefers-color-scheme", css)  # the system does not decide
        self.assertRegex(css, r":root \{\s+color-scheme: dark;")
        with tempfile.TemporaryDirectory() as folder:
            server = make_server(Path(folder) / "t.db", 0, sessions=lambda: [])
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                for cookie, light in (("", False), ("projectale_theme=dark", False),
                                      ("a=b; projectale_theme=light", True)):
                    url = f"http://127.0.0.1:{server.server_address[1]}/knowledge"
                    page = urlopen(Request(url, headers={"Cookie": cookie})).read().decode()
                    self.assertEqual("<html data-theme='light' " in page, light)
            finally:
                server.shutdown()
                server.server_close()

    def test_every_file_of_the_pages_is_in_the_package(self):
        # graph.js was missing there: installed with pip, the Knowledge page had no map
        root = Path(i18n.__file__).parent
        listed = re.search(r"^projectale = \[(.*?)\]", (root.parent / "pyproject.toml").read_text(
            encoding="utf-8"), re.M | re.S)[1]
        for path in root.iterdir():
            if path.is_file() and path.suffix not in (".py", ".pyc"):
                self.assertIn(f'"{path.name}"', listed)

    def test_fonts_come_from_this_computer(self):
        # the pages work with no internet, and nobody learns that they were opened
        css = Path(i18n.__file__).with_name("dashboard.css").read_text(encoding="utf-8")
        fonts = re.findall(r'url\("([^"]+)"\)', css)
        self.assertTrue(fonts)
        with tempfile.TemporaryDirectory() as folder:
            server = make_server(Path(folder) / "t.db", 0, sessions=lambda: [])
            threading.Thread(target=server.serve_forever, daemon=True).start()
            base = f"http://127.0.0.1:{server.server_address[1]}"
            try:
                for font in fonts:
                    self.assertTrue(font.startswith("/fonts/"), font)
                    self.assertEqual(urlopen(base + font).read(4), b"wOF2")
                for other in ("/fonts/", "/fonts/jetbrains-mono-LICENSE.txt",
                              "/fonts/../storage.py"):
                    with self.assertRaises(HTTPError) as error:
                        urlopen(base + other)
                    self.assertEqual(error.exception.code, 404)
                    error.exception.close()
            finally:
                server.shutdown()
                server.server_close()

    def test_worth_repeating_does_not_touch_the_copy_button(self):
        # with no reports yet the panel came right under the "Copy prompt" button
        css = Path(i18n.__file__).with_name("dashboard.css").read_text(encoding="utf-8")
        self.assertRegex(css, r"\nh2 \{ margin: 4rem 0")
        self.assertNotIn(".weak-concepts h2", css)


class NewSessionTest(unittest.TestCase):
    def test_new_until_analyzed_and_again_when_it_grows(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Storage(Path(tmp) / "test.db")
            session = make_session()
            self.assertTrue(is_new(db, session))
            self.assertEqual(suggestion(db, [session], "C:/demo"), "Review 1 new session")
            db.save_session(session)
            self.assertTrue(is_new(db, session))  # stored, but never analyzed
            db.save_report(Report("s1", "now", "m"))
            self.assertFalse(is_new(db, session))
            self.assertEqual(suggestion(db, [session], "C:/demo"),
                             "Answer 3 questions about your code")
            self.assertTrue(is_new(db, make_session(ended="2026-12-01T11:00:00")))
            db.close()


class ProjectNamesTest(unittest.TestCase):
    def pairs(self, *projects):
        return [(Session(str(n), "claude_code", p, "2026-12-01", "2026-12-01", "",
                         [Message("user", "text", "hi")]), None) for n, p in enumerate(projects)]

    def test_one_folder_written_in_two_ways_is_one_project(self):
        pairs = self.pairs("C:\\work\\shop", "c:/work/shop")
        self.assertEqual(project_filter(pairs, None), "")
        self.assertEqual(project_list([s for s, _ in pairs]), {"C:\\work\\shop": 2})

    def test_two_folders_of_one_name_are_told_apart(self):
        html = project_filter(self.pairs("/a/shop", "/b/shop", "/b/site"), None)
        for name in (">a/shop<", ">b/shop<", ">site<"):
            self.assertIn(name, html)


class RatingTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "test.db"
        db = Storage(self.path)
        db.save_session(make_session())
        db.save_report(Report("s1", "now", "m",
                              [Finding("verification", 0, "p", "give-a-check", "a", "b")]))
        db.close()
        self.server = make_server(self.path, 0)
        self.thread = threading.Thread(target=self.server.serve_forever, args=(0.02,))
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
            error.close()
            return error.code

    def test_rating_needs_the_page_token(self):
        page = urlopen(self.base + "/session?id=s1").read().decode()
        token = re.search(r"name='projectale-token' content='([^']+)'", page).group(1)
        self.assertIn("data-technique='give-a-check'", page)
        finding = {"session": "s1", "index": 0, "technique": "give-a-check"}

        self.assertEqual(self.post({**finding, "correct": False}, "wrong"), 403)
        self.assertEqual(self.post({**finding, "correct": False}, ""), 403)
        self.assertEqual(self.post({**finding, "technique": "made-up", "correct": True}, token),
                         400)
        self.assertEqual(self.post({**finding, "index": True, "correct": True}, token), 400)
        self.assertEqual(self.post({**finding, "choice": 7}, token), 400)

        self.assertEqual(self.post({**finding, "correct": False}, token), 204)
        self.assertEqual(self.post({**finding, "choice": 2}, token), 204)
        db = Storage(self.path)
        self.assertEqual(db.get_ratings(), {("s1", 0, "give-a-check"): False})
        self.assertEqual(db.get_notes()[("s1", 0, "give-a-check")], ("", 2))
        self.assertIn("data-correct='no' data-choice='2'", session_page(db, "s1"))
        db.close()

    def test_odd_headers_are_refused_and_many_levels_fit(self):
        for headers in ({"X-Projectale-Token": "\xe9"}, {"Content-Length": "abc"}):
            request = Request(self.base + "/rate", b"{}", method="POST", headers={
                "X-Projectale-Token": self.token(), **headers})
            with self.assertRaises(HTTPError) as error:
                urlopen(request)
            error.exception.close()
            self.assertIn(error.exception.code, (400, 403))
        names = {f"library-number-{n}": {"level": "easy"} for n in range(200)}
        profile.save(self.path.parent, {"technologies": names})
        body = json.dumps({"levels": {name: "hard" for name in names}}).encode()
        request = Request(self.base + "/profile", body, method="POST",
                          headers={"X-Projectale-Token": self.token()})
        self.assertEqual(json.loads(urlopen(request).read()), {"status": "saved"})

    def token(self):
        page = urlopen(self.base + "/session?id=s1").read().decode()
        return re.search(r"name='projectale-token' content='([^']+)'", page).group(1)

    def test_other_host_names_are_refused(self):
        request = Request(self.base + "/rate", b"{}", method="POST",
                          headers={"Host": "evil.example"})
        with self.assertRaises(HTTPError) as error:
            urlopen(request)
        error.exception.close()
        self.assertEqual(error.exception.code, 403)


if __name__ == "__main__":
    unittest.main()


class BrowserQuizTest(unittest.TestCase):
    CARD = {"question": "Where is data saved?",
            "options": ["In a file", "In memory", "Nowhere", "In a cache"],
            "explanation": "app.py writes a file.", "quote": "path.write_text(data)",
            "concept": "file I/O", "area": "Python"}

    def setUp(self):
        # Questions made from the code, one per request, but with a concept that stays true when
        # the code changes. The ones made from the profile are in test_profile.py.
        for name, value in (("pick_architecture", True), ("_concept", ("file I/O", "Python"))):
            patcher = mock.patch(f"projectale.exercises.{name}", return_value=value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name).resolve()
        self.root = base / "project"
        self.root.mkdir()
        code = self.root / "app.py"
        code.write_text("def save(path, data):\n    path.write_text(data)\n" + "# filler\n" * 30,
                        encoding="utf-8")
        session = Session("s1", "claude_code", str(self.root), "2026-12-01", "2026-12-01", "Demo",
                          [Message("user", "text", "save the data"),
                           Message("assistant", "tool_use", str(code), tool_name="Write")])
        self.asked, self.sessions = [], [session]

        def ask(prompt, model="sonnet", system=""):
            self.asked.append(prompt)
            return json.dumps(self.CARD)

        self.db_path = base / "test.db"
        self.server = make_server(self.db_path, 0, project=str(self.root),
                                  sessions=lambda: self.sessions, ask=ask)
        self.thread = threading.Thread(target=self.server.serve_forever, args=(0.02,))
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"
        page = urlopen(self.base + "/quiz").read().decode()
        self.assertIn("selected", page)
        self.token = re.search(r"name='projectale-token' content='([^']+)'", page).group(1)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.tmp.cleanup()

    def missed(self):
        """The id of a question that was just answered wrong."""
        card = self.card(left=0)
        wrong = next(n for n, option in enumerate(card["card"]["options"])
                     if option != self.CARD["options"][0])
        self.assertFalse(self.post("/quiz/answer", {"id": card["id"], "picked": wrong})["right"])
        return card["id"]

    def test_a_wrong_question_is_taken_back(self):
        card_id = self.missed()
        with mock.patch("projectale.review.check", return_value=(True, "Both are right.")):
            self.assertEqual(self.post("/quiz/dispute", {"id": card_id}),
                             {"status": "done", "bad": True, "why": "Both are right."})
        with Storage(self.db_path) as db:
            self.assertEqual((db.list_exercises(), db.knowledge()), ([], []))
            self.assertEqual(db.rejected_questions(str(self.root)), [self.CARD["question"]])
        self.assertEqual(self.post("/quiz/dispute", {"id": card_id}), 400)  # once is enough

    def test_a_missed_question_can_be_repeated_before_its_day_as_practice(self):
        project = {"project": str(self.root)}
        self.assertEqual(self.post("/quiz/missed", project), {"missed": []})
        self.missed()
        [waiting] = self.post("/quiz/missed", project)["missed"]
        self.assertEqual((waiting["question"], waiting["file"]),
                         (self.CARD["question"], "app.py"))
        self.assertGreaterEqual(waiting["days"], 0)
        with Storage(self.db_path) as db:
            before = (len(db.list_exercises()), db.waiting_reviews(str(self.root)))
        asked = len(self.asked)

        reply = self.post("/quiz/repeat", {**project, "question": waiting["question"]})
        right = reply["card"]["options"].index(self.CARD["options"][0])
        self.assertNotIn("correct", reply["card"])
        result = self.post("/quiz/answer", {"id": reply["id"], "picked": right})
        self.assertEqual((result["right"], result["back"]), (True, True))

        self.assertEqual(len(self.asked), asked)  # no model call
        with Storage(self.db_path) as db:  # nothing is written down, the day stays
            self.assertEqual((len(db.list_exercises()), db.waiting_reviews(str(self.root))), before)

    def test_a_due_question_repeated_from_the_list_counts(self):
        self.missed()
        with Storage(self.db_path) as db:
            db.conn.execute("UPDATE reviews SET due_at = '2020-01-01T00:00:00+00:00'")
            db.conn.commit()
        project = {"project": str(self.root)}
        [waiting] = self.post("/quiz/missed", project)["missed"]
        self.assertEqual(waiting["days"], -1)
        reply = self.post("/quiz/repeat", {**project, "question": waiting["question"]})
        right = reply["card"]["options"].index(self.CARD["options"][0])
        self.assertTrue(self.post("/quiz/answer", {"id": reply["id"], "picked": right})["right"])
        with Storage(self.db_path) as db:
            self.assertGreater(db.waiting_reviews(str(self.root))[0][1], "2020-01-02")

    def test_a_past_git_question_is_shown_as_code_and_without_a_file(self):
        from projectale import review
        card = {**self.CARD, "correct": 0, "file": "app.py"}
        with Storage(self.db_path) as db:
            review.record(db, self.root, {**card, "question": "What does `git add` <do>?",
                                          "technology": "Git", "difficulty": "easy"}, 1, sure=True)
            for path in ("/", "/knowledge"):
                page = urlopen(self.base + path).read().decode()
                self.assertIn("What does <code>git add</code> &lt;do&gt;?", page)
                self.assertNotIn("<span class='file'>app.py</span>", page)
            review.record(db, self.root, card, 1, sure=True)
        self.assertIn("<span class='file'>app.py</span>", urlopen(self.base + "/").read().decode())

    def test_missed_questions_are_given_only_for_a_known_project(self):
        self.missed()
        for path in ("/quiz/missed", "/quiz/repeat"):
            self.assertEqual(self.post(path, {"project": "/etc", "question": "x"}), 400)
        self.assertEqual(self.post("/quiz/repeat", {"project": str(self.root), "question": "x"}),
                         {"status": "gone"})

    def test_missed_questions_outlive_the_logs_of_an_allowed_project(self):
        # Claude Code deletes logs after a month; the page said there were no sessions at all.
        self.missed()
        self.sessions = []
        with Storage(self.db_path) as db:
            db.allow(str(self.root), "2026-12-01")
            db.allow(str(self.root / "deleted"), "2026-12-01")
        page = urlopen(self.base + "/quiz").read().decode()
        self.assertIn(f"value='{self.root}'", page)
        self.assertNotIn("deleted", page)
        [waiting] = self.post("/quiz/missed", {"project": str(self.root)})["missed"]
        self.assertEqual(waiting["question"], self.CARD["question"])

        start = {"project": str(self.root), "left": 2}
        reply = self.post("/quiz/next", start)
        self.assertEqual(reply, {"status": "error", "message": i18n.t("no_ai_code")})
        with Storage(self.db_path) as db:
            db.conn.execute("UPDATE reviews SET due_at = '2020-01-01T00:00:00+00:00'")
            db.conn.commit()
        self.assertEqual(self.post("/quiz/next", start)["card"]["question"],
                         self.CARD["question"])

    def test_a_right_question_keeps_the_answer_and_a_failed_check_can_be_repeated(self):
        card_id = self.missed()
        with mock.patch("projectale.review.check", side_effect=LLMError("no answer")):
            self.assertEqual(self.post("/quiz/dispute", {"id": card_id})["status"], "error")
        with mock.patch("projectale.review.check", return_value=(False, "It is a file.")):
            self.assertFalse(self.post("/quiz/dispute", {"id": card_id})["bad"])
        with Storage(self.db_path) as db:
            self.assertEqual(len(db.list_exercises()), 1)

    def post(self, path, data, token=None):
        request = Request(self.base + path, json.dumps(data).encode(), method="POST",
                          headers={"Content-Type": "application/json",
                                   "X-Projectale-Token": token or self.token})
        try:
            return json.loads(urlopen(request).read() or b"null")
        except HTTPError as error:
            error.close()
            return error.code

    def card(self, left):
        self.assertEqual(self.post("/consent", {"project": str(self.root)}), {"status": "allowed"})
        reply = self.post("/quiz/next", {"project": str(self.root), "left": left})
        for _ in range(100):
            if reply["status"] != "working":
                return reply
            reply = self.post("/quiz/poll", {"job": reply["job"], "left": left})
        self.fail("no question")

    def test_question_answer_and_the_next_made_ahead(self):
        reply = self.card(left=2)
        self.assertEqual(reply["card"]["question"], "Where is data saved?")
        self.assertNotIn("correct", reply["card"])  # the page never holds the answer
        self.assertNotIn("explanation", reply["card"])
        wrong = next(i for i, o in enumerate(reply["card"]["options"]) if o != "In a file")

        result = self.post("/quiz/answer", {"id": reply["id"], "picked": wrong})
        self.assertFalse(result["right"])
        self.assertEqual(reply["card"]["options"][result["correct"]], "In a file")
        self.assertIn("write_text", result["quote"])
        # Only once
        self.assertEqual(self.post("/quiz/answer", {"id": reply["id"], "picked": 0}), 400)

        with Storage(self.db_path) as db:
            self.assertEqual(db.list_exercises()[0].verdict, "missed")
            self.assertEqual(len(db.due_reviews(str(self.root), "2100-01-01")), 1)
            self.assertEqual(db.concept_names(), ["file I/O"])

        self.card(left=1)
        self.assertEqual(len(self.asked), 3)  # the second was made while the first was answered
        self.assertIn("<known_concepts>\nfile I/O\n</known_concepts>", self.asked[-1])

    def test_the_hint_comes_with_the_question_and_an_answer_after_it_comes_back(self):
        self.CARD = {**self.CARD, "hint": "What survives a restart?", "simple": "Like a diary."}
        reply = self.card(left=0)
        self.assertEqual(reply["card"]["hint"], self.CARD["hint"])
        self.assertNotIn("simple", reply["card"])
        right = reply["card"]["options"].index("In a file")
        # The page sends sure: false once the hint was opened.
        result = self.post("/quiz/answer", {"id": reply["id"], "picked": right, "sure": False})
        self.assertEqual((result["right"], result["back"]), (True, True))
        self.assertEqual(result["simple"], "Like a diary.")
        with Storage(self.db_path) as db:
            self.assertEqual(db.list_exercises()[0].verdict, "guessed")

    def test_four_answers_and_a_saved_question_with_three_still_works(self):
        reply = self.card(left=0)
        self.assertEqual(len(reply["card"]["options"]), 4)
        for bad in (4, -1, None):  # "don't know" is no answer any more
            self.assertEqual(self.post("/quiz/answer", {"id": reply["id"], "picked": bad}), 400)
        self.assertIn("right", self.post("/quiz/answer", {"id": reply["id"], "picked": 3}))
        with Storage(self.db_path) as db:
            db.conn.execute("DELETE FROM reviews")
            db.conn.commit()
            old = {"file": "app.py", "question": "Old?", "options": ["a", "b", "c"], "correct": 0,
                   "explanation": "E.", "quote": "", "concept": "c", "area": "Python"}
            review.record(db, self.root, old, 1, now=datetime(2026, 1, 1, tzinfo=timezone.utc))
        reply = self.card(left=0)
        self.assertEqual(sorted(reply["card"]["options"]), ["a", "b", "c"])
        self.assertEqual(self.post("/quiz/answer", {"id": reply["id"], "picked": 3}), 400)
        right = reply["card"]["options"].index("a")
        self.assertTrue(self.post("/quiz/answer", {"id": reply["id"], "picked": right})["right"])

    def test_a_failed_question_says_why_and_the_next_try_works(self):
        card = self.CARD
        self.CARD = "not json at all"
        reply = self.card(left=1)
        self.assertEqual(reply["status"], "error")
        self.assertTrue(reply["message"])
        self.CARD = card
        self.assertEqual(self.card(left=1)["card"]["question"], "Where is data saved?")

    def test_a_wrong_answer_without_the_hint_is_listed_and_a_right_one_with_it_comes_back(self):
        reply = self.card(left=1)
        wrong = next(i for i, o in enumerate(reply["card"]["options"]) if o != "In a file")
        self.assertEqual(self.post("/quiz/answer",
                                   {"id": reply["id"], "picked": wrong, "sure": "yes"}), 400)
        answered = self.post("/quiz/answer", {"id": reply["id"], "picked": wrong, "sure": True})
        self.assertEqual((answered["right"], answered["back"]), (False, True))
        with Storage(self.db_path) as db:
            self.assertEqual([row[0] for row in db.sure_but_wrong()], ["Where is data saved?"])
            self.assertIn("Wrong without a hint", knowledge_page(db))
            db.drop_review(str(self.root), "Where is data saved?")
        again = self.card(left=0)
        right = again["card"]["options"].index("In a file")
        self.assertTrue(self.post("/quiz/answer",
                                  {"id": again["id"], "picked": right, "sure": False})["right"])
        with Storage(self.db_path) as db:
            self.assertEqual(db.sure_but_wrong(), [])  # the latest answer was right
            # An answer after the hint is not known yet
            self.assertEqual(len(db.due_reviews(str(self.root), "2100-01-01")), 1)

    def test_asks_once_before_sending_anything(self):
        reply = self.post("/quiz/next", {"project": str(self.root), "left": 0})
        self.assertEqual(reply["status"], "consent")
        self.assertIn("Nothing is sent to us", reply["text"])
        self.assertEqual(self.asked, [])
        # Only known folders
        self.assertEqual(self.post("/consent", {"project": str(self.root.parent)}), 400)
        self.assertEqual(self.post("/consent", {"project": str(self.root)}, token="x"), 403)
        self.assertEqual(self.card(left=0)["status"], "done")
        with Storage(self.db_path) as db:
            self.assertTrue(db.is_allowed(str(self.root)))
            self.assertFalse(db.is_allowed(str(self.root.parent)))

    def test_last_question_makes_nothing_ahead(self):
        self.card(left=0)
        self.assertEqual(len(self.asked), 1)

    def test_refuses_other_folders_bad_values_and_missing_token(self):
        self.assertEqual(self.post("/quiz/next", {"project": str(self.root.parent), "left": 0}),
                         400)
        self.assertEqual(self.post("/quiz/next", {"project": str(self.root), "left": 99}), 400)
        self.assertEqual(self.post("/quiz/next", {"project": str(self.root), "left": 0}, token="x"),
                         403)
        self.assertEqual(self.post("/quiz/answer", {"id": "made-up", "picked": True}), 400)
        self.assertEqual(self.post("/quiz/poll", {"job": "made-up", "left": 0}), 400)
        self.assertEqual(self.asked, [])


class BrowserAnalysisTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name).resolve()
        self.root = base / "project"
        self.root.mkdir()
        self.session = Session("s1", "claude_code", str(self.root), "2026-12-01", "2026-12-01",
                               "Demo", [Message("user", "text", "build it")])
        self.answer = '{"findings": []}'

        def ask(prompt, model="sonnet", system=""):
            if isinstance(self.answer, Exception):
                raise self.answer
            return self.answer

        self.db_path = base / "test.db"
        self.server = make_server(self.db_path, 0, sessions=lambda: [self.session], ask=ask)
        self.thread = threading.Thread(target=self.server.serve_forever, args=(0.02,))
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"
        page = urlopen(self.base + "/").read().decode()
        self.assertIn("id='new-sessions'", page)
        self.token = re.search(r"name='projectale-token' content='([^']+)'", page).group(1)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.tmp.cleanup()

    post = BrowserQuizTest.post

    def run_review(self):
        self.assertEqual(self.post("/analyze/start", {"project": str(self.root)})["status"],
                         "consent")
        self.post("/consent", {"project": str(self.root)})
        reply = self.post("/analyze/start", {"project": str(self.root)})
        for _ in range(100):
            state = self.post("/analyze/poll", {"job": reply["job"]})
            if state["status"] != "working":
                return state
            threading.Event().wait(0.05)
        self.fail("the review did not finish")

    def test_review_new_sessions_from_the_page(self):
        found = self.post("/analyze/new", {})["projects"]
        self.assertEqual([(p["project"], p["count"], p["titles"]) for p in found],
                         [(str(self.root), 1, ["Demo"])])
        state = self.run_review()
        self.assertEqual((state["status"], state["done"], state["total"]), ("done", 1, 1))
        with Storage(self.db_path) as db:
            self.assertIsNotNone(db.get_latest_report("s1"))
        self.assertEqual(self.post("/analyze/new", {})["projects"], [])
        self.assertEqual(self.post("/analyze/start", {"project": str(self.root)}),
                         {"status": "nothing"})

    def test_a_failed_review_says_why(self):
        from projectale.llm import LLMError
        self.answer = LLMError("claude failed: limit reached")
        state = self.run_review()
        self.assertEqual(state["status"], "error")
        self.assertIn("limit reached", state["message"])

    def test_refuses_other_folders_and_missing_token(self):
        self.assertEqual(self.post("/analyze/start", {"project": str(self.root.parent)}), 400)
        self.assertEqual(self.post("/analyze/new", {}, token="x"), 403)
        self.assertEqual(self.post("/analyze/poll", {"job": "made-up"}), 400)


class OneReviewAtATimeTest(unittest.TestCase):
    def test_the_same_project_gets_its_running_job_another_waits(self):
        from projectale.browser_analysis import BrowserAnalysis
        release = threading.Event()

        def ask(prompt, model="sonnet", system=""):
            release.wait(5)
            return '{"findings": []}'
        with tempfile.TemporaryDirectory() as tmp:
            reviews = BrowserAnalysis(Path(tmp) / "t.db", ask=ask)
            todo = [Session("s1", "claude_code", "/a", "2026-12-01", "2026-12-01", "A",
                            [Message("user", "text", "go")])]
            with Storage(Path(tmp) / "t.db") as db:
                db.save_session(todo[0])
            first = reviews.start("/a", todo)
            self.assertEqual(reviews.start("/a", todo), first)  # a second click on the same project
            self.assertEqual(reviews.start("/b", todo), {"status": "busy"})
            release.set()
            for _ in range(100):
                if reviews.state["finished"]:
                    break
                threading.Event().wait(0.05)
            self.assertTrue(reviews.state["finished"])
            self.assertNotEqual(reviews.start("/b", todo), {"status": "busy"})
            for _ in range(100):  # let it finish before the folder goes
                if reviews.state["finished"]:
                    break
                threading.Event().wait(0.05)


class FriendlyErrorTest(unittest.TestCase):
    def test_common_failures_say_what_to_do(self):
        from projectale.llm import LLMError, friendly
        cases = {"claude failed: Claude AI usage limit reached|1733500000": "limits",
                 "claude failed: Invalid API key · Please run /login": "/login",
                 "The model did not answer within 300 seconds.": "too long",
                 "claude failed: API Error: 529 overloaded": "busy",
                 "The model did not return the expected JSON: sorry": "unexpected form",
                 "The model did not return 4 different options: {}": "unexpected form",
                 "The model did not return a question on the level asked for.":
                     "unexpected form",
                 "claude failed: something new": "Try again"}
        for message, words in cases.items():
            text = friendly(LLMError(message))
            self.assertIn(words, text.splitlines()[0], message)
            self.assertIn(message[:40], text)  # the original stays visible

    def test_a_broken_answer_is_not_poured_onto_the_screen(self):
        from projectale.llm import LLMError, friendly
        start = "The model did not return the expected JSON"
        for answer, shown in (('{"line": 1, "question": "What', ""), ("```json\n[1, 2", ""),
                              ("I cannot help with that.", ": I cannot help with that.")):
            text = friendly(LLMError(f"{start}: {answer}"))
            self.assertEqual(text.splitlines()[1], f"({start}{shown})")

    def test_messages_seen_from_real_claude_code(self):
        """Copied from Claude Code 2.1.335 output, so a change in wording shows up here."""
        from projectale.llm import LLMError, cause
        cases = {"claude failed: You've hit your 5-hour limit · resets 1:20am (UTC)": "err_limit",
                 "claude failed: You've hit your weekly limit · resets Dec 6, 9am (UTC)":
                     "err_limit",
                 "claude failed: Not logged in · Please run /login": "err_login"}
        for message, key in cases.items():
            self.assertEqual(cause(LLMError(message)), key, message)


class ProjectFilterTest(unittest.TestCase):
    def test_removed_worktrees_are_one_project_on_the_progress_page(self):
        with tempfile.TemporaryDirectory() as folder, Storage(Path(folder) / "db") as db:
            main = Path(folder).resolve() / "shop"
            for id, project in (("1", main), ("2", main / ".claude" / "worktrees" / "red-fox"),
                                ("3", main.parent / "blog")):
                db.save_session(Session(id, "claude_code", str(project), "2026-12-01",
                                        "2026-12-01", f"Task {id}", []))
                db.save_report(Report(id, "2026-12-01", "sonnet", [], []))
            read = []
            page = index_page(db)
            shop = index_page(db, str(main), read=lambda p: read.append(p) or [])
        self.assertNotIn("red-fox", page)
        self.assertEqual(page.count("class='filter'"), 3)  # all, shop, blog
        self.assertTrue("Task 1" in shop and "Task 2" in shop and "Task 3" not in shop)
        self.assertEqual(len(read), 2)

    def test_progress_of_one_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Storage(Path(tmp) / "test.db")
            for sid, project, title in (("a", "C:/one", "First app"),
                                        ("b", "C:/two", "Second app")):
                db.save_session(Session(sid, "claude_code", project, "2026-12-01", "2026-12-01",
                                        title))
                db.save_report(Report(sid, "now", "m",
                                      [Finding("verification", 0, "p", "give-a-check", "a")]))
            db.save_repeat("now", "C:/one", "q", True)
            db.save_repeat("now", "C:/two", "q", False)
            every, one = index_page(db), index_page(db, "C:\\one")
            self.assertEqual(db.repeat_score("C:/one"), (1, 1))
            self.assertEqual(db.repeat_score(), (1, 2))
            db.close()
        self.assertIn("First app", every)
        self.assertIn("Second app", every)
        self.assertIn("First app", one)
        self.assertNotIn("Second app", one)
        self.assertIn("href='/?project=C%3A/one' aria-current='page'", one)


class ChartTest(unittest.TestCase):
    def test_findings_per_session_from_three_sessions(self):
        from projectale import dashboard
        from projectale.dashboard import findings_chart
        def pair(number, *skills):
            session = Session(f"s{number}", "claude_code", "C:/p", f"2026-12-0{number}", "",
                              f"<b>{number}</b>")
            return session, Report(session.id, "now", "m",
                                   [Finding(s, 0, "p", "give-a-check", "a") for s in skills])
        two = [pair(1, "verification"), pair(2)]
        self.assertEqual(findings_chart(two), "")
        chart = findings_chart(two + [pair(3, "task_setting", "task_setting", "architecture")])
        self.assertIn("data-counts='2,0,0,1'", chart)   # skills in their fixed order
        self.assertIn("data-counts='0,0,1,0'", chart)
        self.assertIn("&lt;b&gt;3&lt;/b&gt;", chart)
        self.assertNotIn("<b>3</b>", chart)
        self.assertEqual(chart.count("class='bar'"), 3)
        many = [pair(1, "verification")] * 21
        note = "The chart shows the 20 latest sessions"
        with mock.patch.object(i18n, "LANG", "en"):
            self.assertIn(note, dashboard.session_list(many, findings_chart(many)))
            self.assertNotIn(note, dashboard.session_list(many[1:], findings_chart(many[1:])))

    def test_sessions_without_findings_show_no_empty_chart_and_name_their_ideas(self):
        from projectale.dashboard import session_list
        pairs = [(Session(f"s{n}", "claude_code", "C:/p", f"2026-12-0{n}", "", f"Task {n}"),
                  Report(f"s{n}", "now", "m", [], tips)) for n, tips in
                 ((1, []), (2, [Tip(0, "definition-of-done", "w", "e")]), (3, []))]
        html = session_list(pairs, "<svg></svg>")
        self.assertNotIn("<svg>", html)
        self.assertNotIn("legend", html)
        self.assertIn("<span class='count'>1 idea</span>", html)
        self.assertEqual(html.count("<span class='count'>no findings</span>"), 2)


class ConsentTest(unittest.TestCase):
    def test_terminal_asks_once_per_project(self):
        from projectale.__main__ import allowed
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {}, clear=False):
            db = Storage(Path(tmp) / "test.db")
            with mock.patch("sys.stdin.isatty", return_value=False), \
                    redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as stop:
                allowed(db, "/one")  # nobody to ask: nothing is sent, and the exit code says so
            self.assertIn("--allow", str(stop.exception.code))
            self.assertFalse(db.is_allowed("/one"))
            with mock.patch("sys.stdin.isatty", return_value=True), \
                    mock.patch("builtins.input", return_value="lf"), redirect_stdout(io.StringIO()):
                self.assertTrue(allowed(db, "/one"))  # "да" typed with the English layout
            self.assertTrue(allowed(db, "/one"))  # asked once
            with mock.patch("sys.stdin.isatty", return_value=True), \
                    mock.patch("builtins.input", return_value=""), redirect_stdout(io.StringIO()):
                self.assertFalse(allowed(db, "/two"))  # Enter means no
            self.assertTrue(allowed(db, "/two", allow=True))
            db.close()


class SessionCacheTest(unittest.TestCase):
    def test_a_log_is_parsed_again_only_when_it_changes(self):
        from projectale import config, sessions
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(config, "CLAUDE_LOGS_DIR", Path(tmp)), \
                mock.patch("projectale.adapters.claude_code.parse_session",
                           wraps=sessions.claude_code.parse_session) as parse:
            log = Path(tmp) / "project" / "s1.jsonl"
            log.parent.mkdir()
            line = json.dumps({"type": "user", "cwd": "/p", "timestamp": "2026-12-01T10:00:00Z",
                               "message": {"content": "build it"}}) + "\n"
            log.write_text(line)
            first = sessions.read_sessions()
            self.assertIs(sessions.read_sessions()[0], first[0])
            self.assertEqual(parse.call_count, 1)
            log.write_text(line + line.replace("build it", "and test it"))  # the session grew
            self.assertEqual(len(sessions.read_sessions()[0].messages), 2)
            self.assertEqual(parse.call_count, 2)


class EnoughSessionsTest(unittest.TestCase):
    def test_only_the_newest_logs_are_read_until_enough_sessions_of_the_project(self):
        import os
        import time

        from projectale import config, sessions
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(config, "CLAUDE_LOGS_DIR", Path(tmp)), \
                mock.patch.dict(sessions._parsed, clear=True), \
                mock.patch("projectale.adapters.claude_code.parse_session",
                           wraps=sessions.claude_code.parse_session) as parse:
            # A name that does not match the project: all logs are candidates
            folder = Path(tmp) / "elsewhere"
            folder.mkdir()
            now = time.time()
            for i, (cwd, text) in enumerate([("/p", "old one"), ("/other", "not mine"),
                                             ("/p", "/clear"), ("/p", "second"), ("/p", "newest")]):
                log = folder / f"s{i}.jsonl"
                log.write_text(json.dumps({"type": "user", "cwd": cwd,
                                           "timestamp": f"2026-12-0{i + 1}T10:00:00Z",
                                           "message": {"content": text}}) + "\n")
                os.utime(log, (now - 100 + i, now - 100 + i))
            found = sessions.read_sessions("/p", enough=2)
            self.assertEqual([s.messages[0].text for s in sessions.pick_sessions(found, "/p", 5)],
                             ["newest", "second"])
            self.assertEqual(parse.call_count, 2)
            self.assertEqual(len(sessions.read_sessions("/p")), 5)  # without enough, every log

    def test_code_edited_before_a_run_of_sessions_with_only_talk_is_still_asked_about(self):
        from projectale import __main__ as cli
        from projectale import config, quiz, sessions
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(config, "CLAUDE_LOGS_DIR", Path(tmp) / "logs"), \
                mock.patch.dict(sessions._parsed, clear=True), \
                mock.patch("projectale.adapters.claude_code.parse_session",
                           wraps=sessions.claude_code.parse_session) as parse:
            root = Path(tmp).resolve() / "p"
            folder = Path(tmp) / "logs" / "elsewhere"
            root.mkdir(), folder.mkdir(parents=True)
            (root / "app.py").write_text("x = 1\n" * 50)

            def log(number, *blocks):
                rows = [("user", "hello")] + [("assistant", [b]) for b in blocks]
                path = folder / f"s{number}.jsonl"
                path.write_text("".join(json.dumps(
                    {"type": kind, "cwd": str(root), "timestamp": f"2026-12-{number:02}T10:00:00Z",
                     "message": {"role": kind, "content": content}}) + "\n"
                    for kind, content in rows))
                os.utime(path, (10 ** 9 + number, 10 ** 9 + number))

            edit = {"type": "tool_use", "id": "t", "name": "Edit",
                    "input": {"file_path": str(root / "app.py"), "new_string": ""}}
            for number in range(1, 10):
                log(number, *([edit] if number in (1, 2) else []))
            self.assertEqual(cli.material_of(str(root)).files, [root / "app.py"])
            self.assertEqual(quiz.prepare(sessions.read_sessions(), str(root)).files,
                             [root / "app.py"])  # the dashboard has read them all
            log(10, edit)
            sessions._parsed.clear()
            parse.reset_mock()
            self.assertEqual(cli.material_of(str(root)).files, [root / "app.py"])
            self.assertEqual(parse.call_count, quiz.RECENT)  # no need to look further back


class StaleFilesTest(unittest.TestCase):
    @mock.patch("projectale.exercises.pick_architecture", lambda: True)  # those read the code
    def test_questions_follow_files_deleted_and_written_while_the_dashboard_runs(self):
        from projectale.quiz import BrowserQuiz, NoMaterial
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "p"
            root.mkdir()
            old, new = root / "old.py", root / "new.py"
            old.write_text("x = 1\n" * 100)

            def session(*files):
                return Session("s", "claude_code", str(root), "2026", "2026", "t",
                               [Message("user", "text", "make it")]
                               + [Message("assistant", "tool_use", str(f), "", "Write")
                                  for f in files])

            known = [[session(old)]]
            asked = []
            card = json.dumps({"question": "q", "options": ["a", "b", "c", "d"],
                               "explanation": "e"})
            quiz = BrowserQuiz(Path(tmp) / "t.db", lambda: known[0],
                               ask=lambda prompt, model: asked.append(prompt) or card)
            self.assertEqual(quiz.next(str(root), 0)["status"], "working")
            old.unlink()
            with self.assertRaises(NoMaterial):  # a clear message instead of a crash
                quiz.next(str(root), 0)
            with self.assertRaises(NoMaterial):  # and again when the person tries again
                quiz.next(str(root), 0)
            new.write_text("y = 2\n" * 100)
            known[0] = [session(old, new)]  # the dashboard read the sessions again
            self.assertEqual(quiz.next(str(root), 0)["status"], "working")
            for _ in range(100):
                if len(asked) == 2:
                    break
                threading.Event().wait(0.02)
            self.assertIn('<code file="new.py">', asked[-1])


class RatingAfterNewReviewTest(unittest.TestCase):
    def test_a_rating_stays_with_the_finding_it_was_given_to(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Storage(Path(tmp) / "test.db")
            db.save_session(make_session())
            same = Finding("verification", 0, "no check", "give-a-check", "run the tests")
            other = Finding("task_setting", 0, "vague", "specific-prompt", "say what")
            db.save_report(Report("s1", "1", "m", [same, other]))
            db.save_rating("s1", same, True)
            db.save_rating("s1", other, False)
            db.save_note("s1", other, "not true", 0)
            changed = Finding("task_setting", 0, "something else now", "specific-prompt",
                              "another advice")
            db.save_report(Report("s1", "2", "m", [same, changed]))  # reviewed again
            self.assertEqual(db.get_ratings(), {("s1", 0, "give-a-check"): True})
            self.assertEqual(db.get_notes(), {})
            db.close()


class ClosedPageTest(unittest.TestCase):
    def test_a_page_closed_while_it_waits_prints_nothing(self):
        from projectale.dashboard import Server
        server = Server(("127.0.0.1", 0), None)
        self.addCleanup(server.server_close)
        for error, printed in ((BrokenPipeError(), False), (ConnectionResetError(), False),
                               (ValueError("a real one"), True)):
            said = io.StringIO()
            with redirect_stderr(said):
                try:
                    raise error
                except Exception:
                    server.handle_error(None, ("127.0.0.1", 1))
            self.assertEqual("a real one" in said.getvalue(), printed)
            self.assertEqual(bool(said.getvalue()), printed, error)


class ProjectFolderTest(unittest.TestCase):
    def test_a_short_form_is_the_same_folder(self):
        from projectale.__main__ import folder
        with tempfile.TemporaryDirectory() as tmp:
            real = os.path.realpath(tmp)
            os.mkdir(os.path.join(real, "app"))
            before = os.getcwd()
            os.chdir(os.path.join(real, "app"))
            try:
                self.assertEqual(folder("."), os.path.join(real, "app"))
                self.assertEqual(folder("../app/"), os.path.join(real, "app"))
                if os.name != "nt":
                    os.symlink("app", os.path.join(real, "link"))
                    self.assertEqual(folder("../link"), os.path.join(real, "app"))
            finally:
                os.chdir(before)
        for gone in ("C:\\work\\shop", os.path.join(real, "app")):
            self.assertEqual(folder(gone), gone)


class DamagedDatabaseTest(unittest.TestCase):
    def test_commands_say_which_file_to_look_at(self):
        # It was a Python traceback, and in the plugin its last line.
        from projectale import __main__ as cli
        from projectale import config

        class Stream(io.StringIO):
            def reconfigure(self, **_):
                pass

        with tempfile.TemporaryDirectory() as tmp:
            damaged = Path(tmp) / "projectale.db"
            damaged.write_text("not a database, " * 10, encoding="utf-8")
            no_folder = damaged / "projectale.db"  # it cannot be made: a file has its place
            for path, command in ((damaged, ["ask", "--project", tmp]), (damaged, ["rate"]),
                                  (damaged, ["dashboard"]), (no_folder, ["ask", "--project", tmp])):
                said = Stream()
                with mock.patch.object(config, "DB_PATH", path), \
                        mock.patch.object(cli.sys, "argv", ["projectale", *command]), \
                        mock.patch.object(cli.sys, "stderr", said), \
                        mock.patch.object(cli.sys, "stdout", Stream()), \
                        self.assertRaises(SystemExit) as end:
                    cli.main()
                self.assertEqual(end.exception.code, 3)
                self.assertIn(str(path), said.getvalue())
                self.assertEqual(said.getvalue().count("\n"), 1)

    def test_the_dashboard_says_so_on_the_page(self):
        # The connection closed without a word: the browser showed its own empty error page.
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "projectale.db"
            server = make_server(path, 0, sessions=lambda: [])
            path.write_text("not a database, " * 10, encoding="utf-8")
            threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True).start()
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)
            for address in ("/", "/quiz", "/knowledge"):
                with urlopen(f"http://127.0.0.1:{server.server_address[1]}{address}") as reply:
                    self.assertIn(str(path), reply.read().decode())

    def test_a_damaged_database_is_not_left_open(self):
        import sqlite3
        opened, connect = [], sqlite3.connect
        with tempfile.TemporaryDirectory() as tmp:
            damaged = Path(tmp) / "projectale.db"
            damaged.write_text("not a database, " * 10, encoding="utf-8")
            with mock.patch("projectale.storage.sqlite3.connect", side_effect=lambda *a: (
                    opened.append(connect(*a)) or opened[-1])), \
                    self.assertRaises(sqlite3.DatabaseError):
                Storage(damaged)
        with self.assertRaises(sqlite3.ProgrammingError):  # closed
            opened[0].execute("SELECT 1")


class OpenQuizTest(unittest.TestCase):
    def test_an_open_answer_saves_its_concept(self):
        from argparse import Namespace

        from projectale import __main__ as cli
        from projectale import config, quiz
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "app.py").write_text("x = 1\n" * 50, encoding="utf-8")
            material = quiz.Material(root, [root / "app.py"], {}, "hi")
            args = Namespace(project=str(root), count=1, model="m", open=True, allow=True)
            with mock.patch.object(config, "DB_PATH", root / "t.db"), \
                    mock.patch.object(cli, "prepare_quiz", return_value=material), \
                    mock.patch.object(cli, "allowed", return_value=True), \
                    mock.patch.object(cli.exercises, "ask_question",
                                      return_value=("Q?", "CORS", "Web & HTTP")), \
                    mock.patch.object(cli, "run_open",
                                      return_value=("Q?", "my answer", "good", "Yes.")), \
                    redirect_stdout(io.StringIO()):
                cli.cmd_quiz(args)
            with Storage(root / "t.db") as db:
                self.assertEqual(db.list_exercises()[0].question, "Q?")
                self.assertEqual(db.knowledge()[0][:2], ("CORS", "Web & HTTP"))

    def test_the_quiz_counts_the_right_answers(self):
        from argparse import Namespace

        from projectale import __main__ as cli
        from projectale import config, quiz
        cards = [{**TerminalQuestionTest.CARD, "file": "app.py", "question": f"Q{n}?"}
                 for n in range(3)]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "app.py").write_text("x = 1\n" * 50, encoding="utf-8")
            args = Namespace(project=str(root), count=3, model="m", open=False, allow=True)
            made = iter(cards)
            with mock.patch.object(config, "DB_PATH", root / "t.db"), \
                    mock.patch.object(cli, "prepare_quiz", return_value=quiz.Material(
                        root, [root / "app.py"], {}, "hi")), \
                    mock.patch.object(cli, "allowed", return_value=True), \
                    mock.patch.object(cli.quiz, "start_choice", side_effect=lambda *_: (
                        quiz.Background("app.py", lambda card=next(made): card))), \
                    mock.patch.object(cli.ui, "ask", side_effect=["1", "", "2", "", "1", ""]), \
                    redirect_stdout(io.StringIO()) as printed:
                cli.cmd_quiz(args)
            with Storage(root / "t.db") as db:
                self.assertEqual(sorted((e.question, e.verdict) for e in db.list_exercises()),
                                 [("Q0?", "good"), ("Q1?", "missed"), ("Q2?", "good")])
        self.assertIn(i18n.t("right_score", right=2, count=3), printed.getvalue())
        self.assertEqual(list(made), [])  # none is made that nobody will see

    def test_files_deleted_during_a_quiz_end_it_with_a_message(self):
        from argparse import Namespace

        from projectale import __main__ as cli
        from projectale import config, quiz
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            for is_open in (False, True):
                # The AI deleted it meanwhile
                material = quiz.Material(root, [root / "gone.py"], {}, "hi")
                args = Namespace(project=str(root), count=1, model="m", open=is_open, allow=True)
                with mock.patch.object(config, "DB_PATH", root / "t.db"), \
                        mock.patch.object(cli, "prepare_quiz", return_value=material), \
                        mock.patch.object(cli, "allowed", return_value=True), \
                        redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as stop:
                    cli.cmd_quiz(args)
                self.assertEqual(stop.exception.code, i18n.t("no_ai_code"))


class TerminalQuestionTest(unittest.TestCase):
    CARD = {"file": "app.py", "question": "Where is data saved?",
            "options": ["In a file", "In memory", "Nowhere", "In a cache"],
            "correct": 0, "explanation": "It writes a file.", "quote": ""}

    def pick(self, *replies, back=True, dispute=None):
        """(picked, sure) as saved, or None if nothing was; and what was printed."""
        from projectale import __main__ as cli
        saved = []

        def save(picked, sure):
            saved.append((picked, sure))
            return back

        with mock.patch.object(cli.ui, "ask", side_effect=replies), \
                redirect_stdout(io.StringIO()) as out:
            cli.show_choice("app.py", self.CARD, save, dispute)
        return (saved or [None])[0], out.getvalue()

    def test_one_of_four_answers(self):
        self.assertEqual(self.pick("4", "")[0], (3, True))
        self.assertEqual(self.pick("x", "5", "0", "1")[0], (0, True))  # no hint here, so no key 5
        self.assertIsNone(self.pick("q")[0])
        with mock.patch.object(i18n, "LANG", "en"):
            self.assertIn("again soon", self.pick("2", "")[1])
            self.assertNotIn("again soon", self.pick("2", "", back=False)[1])

    def test_the_hint_only_before_the_answer_and_then_the_answer_is_not_sure(self):
        self.CARD = {**self.CARD, "hint": "What survives a restart?", "simple": "Like a diary."}
        with mock.patch.object(i18n, "LANG", "en"):
            saved, out = self.pick("5", "5", "1", "")
            self.assertEqual(saved, (0, False))
            self.assertEqual(out.count("What survives"), 1)
            self.assertIn("with the hint", out)
            self.assertNotIn("diary", out)
            self.assertNotIn("with the hint", self.pick("5", "1", "", back=False)[1])
            saved, out = self.pick("2", "s", "")  # a miss shows the answer at once, no hint
            self.assertEqual(saved, (1, True))
            self.assertNotIn("What survives", out)
            self.assertLess(out.index("It is 1"), out.index("Like a diary."))
            self.assertIsNone(self.pick("5", "q")[0])
            self.assertEqual(self.pick("1")[0], (0, True))  # right at once: no extra key

    def test_a_doubted_question_is_checked_once(self):
        with mock.patch.object(i18n, "LANG", "en"):
            for bad, words in ((True, "does not count"), (False, "The question is right")):
                dispute = mock.Mock(return_value=(bad, "Because."))
                out = self.pick("2", "w", dispute=dispute)[1]  # nothing left to press after it
                dispute.assert_called_once_with(1)
                self.assertIn(words, out)
                self.assertIn("Because.", out)
            # The simpler words of a wrong question are not offered; those of a right one are.
            self.CARD = {**self.CARD, "simple": "Like a diary."}
            self.pick("2", "w", dispute=mock.Mock(return_value=(True, "Because.")))
            self.assertIn("diary", self.pick(
                "2", "w", "s", dispute=mock.Mock(return_value=(False, "Because.")))[1])
            del self.CARD
            # Without an answer from the model the round goes on.
            dispute = mock.Mock(side_effect=LLMError("no answer"))
            self.assertNotIn("The question is", self.pick("2", "w", dispute=dispute)[1])

    def test_the_plugin_checks_a_doubted_question(self):
        from projectale import __main__ as cli
        for bad, left in ((True, 0), (False, 1)):
            with self.subTest(bad), tempfile.TemporaryDirectory() as folder, \
                    mock.patch.object(cli.config, "DB_PATH", Path(folder) / "db"), \
                    mock.patch.object(cli.review, "check", return_value=(bad, "Потому.")):
                root = Path(folder).resolve()
                card = {**self.CARD, "file": "app.py", "concept": "file I/O", "picked": 1}
                with Storage(Path(folder) / "db") as db:
                    cli.review.record(db, root, card, 1)
                stdin = mock.Mock(buffer=io.BytesIO(json.dumps(card).encode()))
                out = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
                with mock.patch.object(cli.sys, "stdin", stdin), redirect_stdout(out):
                    cli.cmd_ask(mock.Mock(save=False, dispute=True, project=folder))
                out.flush()
                self.assertEqual(json.loads(out.buffer.getvalue()), {"bad": bad, "why": "Потому."})
                with Storage(Path(folder) / "db") as db:
                    self.assertEqual(len(db.list_exercises()), left)
                    self.assertEqual(len(db.due_reviews(str(root), "2100-01-01")), left)

    def test_the_terminal_quiz_saves_answers(self):
        from projectale import __main__ as cli
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(cli.config, "DB_PATH", Path(folder) / "db"):
            root = Path(folder).resolve()
            (root / "app.py").write_text("path.write_text(data)\n")
            card = {**self.CARD, "file": "app.py", "hint": "What survives?"}
            material = mock.Mock(root=root, asked=[])
            job = mock.Mock(name="job")
            job.name = "app.py"
            for replies, sure in ((["1"], 1), (["5", "1", ""], 0)):
                with mock.patch.object(cli, "prepare_quiz", return_value=material), \
                        mock.patch.object(cli, "allowed", return_value=True), \
                        mock.patch.object(cli.quiz, "start_choice", return_value=job), \
                        mock.patch.object(cli, "wait", return_value=card), \
                        mock.patch.object(cli.ui, "ask", side_effect=replies), \
                        redirect_stdout(io.StringIO()):
                    cli.cmd_quiz(mock.Mock(project=folder, count=1, open=False, model="sonnet",
                                           allow=True))
                with Storage(Path(folder) / "db") as db:
                    rows = db.conn.execute(
                        "SELECT sure, correct FROM confidence ORDER BY rowid").fetchall()
                self.assertEqual(rows[-1], (sure, 1))

    def test_the_plugin_answer_after_a_hint_comes_back(self):
        from projectale import __main__ as cli
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(cli.config, "DB_PATH", Path(folder) / "db"):
            (Path(folder) / "app.py").write_text("path.write_text(data)\n")
            card = {**self.CARD, "file": "app.py", "picked": 0, "sure": False}
            stdin = mock.Mock(buffer=io.BytesIO(json.dumps(card).encode()))
            out = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")  # it reconfigures stdout
            with mock.patch.object(cli.sys, "stdin", stdin), redirect_stdout(out):
                cli.cmd_ask(mock.Mock(save=True, project=folder))
            out.flush()
            self.assertEqual(json.loads(out.buffer.getvalue()),
                             {"back": True, "level": "", "changed": False})
            with Storage(Path(folder) / "db") as db:
                self.assertEqual(len(db.due_reviews(str(Path(folder).resolve()), "2100-01-01")), 1)

    def test_a_project_without_ai_code_exits_with_4_for_the_plugin(self):
        from projectale import __main__ as cli
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(cli.config, "DB_PATH", Path(folder) / "db"), \
                mock.patch.object(cli, "read_sessions", return_value=[]), \
                mock.patch.object(cli.sys, "stderr", io.StringIO()):
            with self.assertRaises(SystemExit) as stop:
                cli.cmd_ask(mock.Mock(save=False, dispute=False, project=folder))
            self.assertEqual(stop.exception.code, cli.NO_MATERIAL)


class TerminalAnalyzeTest(unittest.TestCase):
    """projectale analyze: also what /projectale analyze runs in Claude Code."""

    def run_analyze(self, folder, sessions=None, **flags):
        from projectale import __main__ as cli
        from projectale.models import Finding, Report, Tip
        session = Session("abc12345", "claude_code", folder, "2026-12-01T09:00:00",
                          "2026-12-01T10:00:00", "Fix the streak",
                          [Message("user", "text", "fix it")])
        report = Report("abc12345", "2026-12-01T11:00:00", "sonnet",
                        [Finding("task_setting", 0, "It did not say how to reproduce.",
                                 "specific-prompt", "Say the steps first.")],
                        [Tip(0, "definition-of-done", "Say when it is done.",
                             "Done when the test passes.")])
        args = mock.Mock(**{"project": folder, "last": 1, "again": False, "allow": False,
                            "model": "sonnet", "count": False, "summary": False, "skip": None,
                            "chat": False,
                            **flags})
        out = io.StringIO()
        with mock.patch.object(cli.config, "DB_PATH", Path(folder) / "db"), \
                mock.patch.object(cli, "read_sessions",
                                  return_value=[session] if sessions is None else sessions), \
                mock.patch.object(cli, "analyze", side_effect=lambda session, model: replace(
                    report, session_id=session.id)) as model, \
                mock.patch.object(i18n, "LANG", "en"), redirect_stdout(out):
            cli.cmd_analyze(args)
        return out.getvalue(), model.call_count

    def test_a_review_with_no_findings_says_what_it_looked_at(self):
        from projectale import __main__ as cli
        from projectale import dashboard, ui
        from projectale.models import Report
        session = Session("abc12345", "claude_code", "/p", "2026-12-01T09:00:00",
                          "2026-12-01T10:00:00", "t", [Message("user", "text", "fix it")])
        report = Report("abc12345", "2026-12-01T11:00:00", "sonnet", [], [], "Named a file & line")
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        db = Storage(Path(folder.name) / "db")
        self.addCleanup(db.close)
        db.save_session(session)
        db.save_report(report)
        for lang, areas in (("en", ("tasks", "steps", "result", "architecture", "Done well")),
                            ("ru", ("задачи", "шаги", "результата", "архитектуры",
                                    "Что получилось"))):
            out = io.StringIO()
            with mock.patch.object(i18n, "LANG", lang), redirect_stdout(out):
                cli.print_report(session, report)
                page = dashboard.session_page(db, session.id)
            for area in areas:
                self.assertIn(area, out.getvalue())
                self.assertIn(area, page)
            self.assertIn("Named a file & line", out.getvalue())
            self.assertIn("Named a file &amp; line", page)
            self.assertLessEqual(max(map(len, out.getvalue().splitlines())), ui.width())

    def test_an_idea_under_no_findings_is_called_an_idea_for_next_time(self):
        # "No findings" with a bullet right under it read as a contradiction.
        from projectale import __main__ as cli
        from projectale.models import Finding, Report, Tip
        session = Session("abc12345", "claude_code", "/p", "2026-12-01T09:00:00",
                          "2026-12-01T10:00:00", "t", [Message("user", "text", "fix it")])
        tip = Tip(0, "definition-of-done", "Say when it is done.", "Done when the test passes.")
        found = Finding("task_setting", 0, "Vague.", "specific-prompt", "Say the steps.")
        for findings, tips, said in (([], [tip], True), ([], [], False), ([found], [tip], False)):
            out = io.StringIO()
            with mock.patch.object(i18n, "LANG", "en"), redirect_stdout(out):
                cli.print_report(session, Report("abc12345", "2026-12-01T11:00:00", "sonnet",
                                                 findings, tips))
            self.assertEqual("Ideas for next time" in out.getvalue(), said)

    def test_needs_consent_then_analyzes_once_and_shows_the_saved_report_after(self):
        with tempfile.TemporaryDirectory() as folder:
            with mock.patch("sys.stdin", mock.Mock(isatty=lambda: False)):
                with self.assertRaises(SystemExit):  # no terminal to ask in, and no --allow
                    self.run_analyze(folder)
            printed, calls = self.run_analyze(folder, allow=True)
            self.assertEqual(calls, 1)
            for part in ("Fix the streak", "fix it", "Say the steps first.",
                         "Done when the test passes."):
                self.assertIn(part, printed)
            printed, calls = self.run_analyze(folder)  # allowed now, and nothing new
            self.assertEqual(calls, 0)
            self.assertIn("Already reviewed", printed)
            self.assertIn("Say the steps first.", printed)

    def test_in_the_chat_a_review_has_no_boxes_and_nothing_about_waiting(self):
        # The plugin pasted what the terminal shows: a box, "Reading the session", uneven indents.
        with tempfile.TemporaryDirectory() as folder:
            for note in (False, True):  # reviewed now, then the saved report
                printed, _ = self.run_analyze(folder, allow=True, chat=True)
                self.assertEqual("Already reviewed" in printed, note)
                self.assertNotIn("Reading the session", printed)
                self.assertNotIn("in Claude Code", printed)
                self.assertNotRegex(printed, r"[╭│╰└+|]|(?m:^ )")
                for part in ("**Fix the streak**", "You wrote: fix it", "> Say the steps first.",
                             "> Done when the test passes.", "All reports: /projectale"):
                    self.assertIn(part, printed)

    def past(self, folder, number):
        return Session(f"past{number}", "claude_code", folder, "2026-12-01T09:00:00",
                       f"2026-12-0{number}T10:00:00", "", [Message("user", "text", "fix it")])

    def test_the_plugin_counts_past_sessions_not_reviewed_without_sending_anything(self):
        with tempfile.TemporaryDirectory() as folder:
            sessions = [self.past(folder, n) for n in (3, 2, 1)]
            commands = Session("cmds", "claude_code", folder, "2026-12-04T09:00:00",
                               "2026-12-04T10:00:00", "", [Message("user", "text", "/model")])
            printed, calls = self.run_analyze(folder, [commands, *sessions], count=True,
                                              last=5, skip="past3")
            self.assertEqual((printed, calls), ("2\n", 0))  # neither the commands nor this one
            self.run_analyze(folder, sessions, last=5, allow=True)
            printed, _ = self.run_analyze(folder, sessions, count=True, last=5)
            self.assertEqual(printed, "0\n")  # reviewed, so nothing to offer
            printed, _ = self.run_analyze(folder, [], count=True, last=5)
            self.assertEqual(printed, "0\n")  # no sessions at all is not an error here

    def test_the_summary_ends_with_how_many_sessions_and_findings(self):
        with tempfile.TemporaryDirectory() as folder:
            sessions = [self.past(folder, n) for n in (2, 1)]
            printed, calls = self.run_analyze(folder, sessions, last=5, allow=True, summary=True)
            self.assertEqual(calls, 2)
            self.assertEqual(json.loads(printed.strip().splitlines()[-1]),
                             {"sessions": 2, "findings": 2, "ideas": 2})
            printed, calls = self.run_analyze(folder, sessions, last=5, summary=True)
            self.assertEqual(json.loads(printed.strip().splitlines()[-1]),
                             {"sessions": 0, "findings": 0, "ideas": 0})

    def test_the_hidden_plugin_flags_stay_out_of_the_help(self):
        from projectale import __main__ as cli
        parser = cli.build_parser()
        args = parser.parse_args(["analyze", "--last", "5", "--count", "--summary",
                                  "--skip", "abc"])
        self.assertEqual((args.count, args.summary, args.skip), (True, True, "abc"))
        commands = next(a for a in parser._actions if a.dest == "command" or a.choices)
        text = commands.choices["analyze"].format_help()
        for flag in ("--count", "--summary", "--skip"):
            self.assertNotIn(flag, text)


class RateAndFeedbackTest(unittest.TestCase):
    """The terminal commands that measure accuracy and send it, driven by typed keys."""

    def setUp(self):
        from projectale import __main__ as cli
        self.cli = cli
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.db_path = self.root / "t.db"
        with Storage(self.db_path) as db:
            db.save_session(Session("s1", "claude_code", "/p", title="Demo",
                                    messages=[Message("user", "text", "fix it"),
                                              Message("user", "text", "add CSV")]))
            db.save_report(Report("s1", "now", "m", [
                Finding("task_setting", 0, "No steps", "specific-prompt", "Give the steps"),
                Finding("verification", 1, "No check", "give-a-check", "Run the tests",
                        alternative="Ask for output")]))

    def tearDown(self):
        self.tmp.cleanup()

    def run_with(self, command, keys, data_dir=None):
        from contextlib import ExitStack
        out = io.StringIO()
        with ExitStack() as stack:
            stack.enter_context(mock.patch.object(self.cli.config, "DB_PATH", self.db_path))
            stack.enter_context(mock.patch("builtins.input", side_effect=list(keys)))
            if data_dir:
                stack.enter_context(mock.patch.object(self.cli.config, "DATA_DIR", data_dir))
            stack.enter_context(redirect_stdout(out))
            command(mock.Mock())
        return out.getvalue()

    def test_rating_saves_right_wrong_and_the_chosen_version(self):
        # "x" is not a key and is asked again; "n" asks what
        # was wrong; "2" rates right and picks version 2
        self.run_with(self.cli.cmd_rate, ["x", "n", "too picky", "2"])
        with Storage(self.db_path) as db:
            self.assertEqual(db.get_ratings(), {("s1", 0, "specific-prompt"): False,
                                                ("s1", 1, "give-a-check"): True})
            notes = db.conn.execute("SELECT technique_id, comment, choice FROM notes "
                                    "ORDER BY technique_id").fetchall()
        self.assertEqual(notes, [("give-a-check", "", 2), ("specific-prompt", "too picky", 0)])

    def test_q_stops_and_skip_leaves_it_for_later(self):
        out = self.run_with(self.cli.cmd_rate, ["s", "q"])
        with Storage(self.db_path) as db:
            self.assertEqual(db.get_ratings(), {})
        self.assertIn(i18n.t("nothing_rated"), out)

    def test_feedback_is_written_locally_and_not_sent_unless_asked(self):
        with Storage(self.db_path) as db:
            db.save_rating("s1", db.get_latest_report("s1").findings[0], True)
        with mock.patch.object(self.cli.webbrowser, "open") as browser:
            out = self.run_with(self.cli.cmd_feedback, ["works well", "n", "n"], data_dir=self.root)
        browser.assert_not_called()
        report = (self.root / "feedback.md").read_text(encoding="utf-8")
        self.assertIn("works well", report)
        self.assertNotIn("fix it", report)  # the person said no to including their texts
        self.assertIn(i18n.t("fb_not_sent"), out)

    def test_feedback_opens_the_prefilled_issue_only_on_yes(self):
        with mock.patch.object(self.cli.webbrowser, "open") as browser:
            # No ratings: no texts question
            self.run_with(self.cli.cmd_feedback, ["nice", "y"], data_dir=self.root)
        self.assertTrue(browser.call_args[0][0].startswith("https://github.com/"))


class LevelBeforeTheFirstQuestionTest(unittest.TestCase):
    def test_the_knowledge_page_offers_the_level_before_any_answer(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve() / "shop"
            root.mkdir()
            (root / "app.py").write_text("import flask\n" * 30)
            session = Session("s1", "claude_code", str(root), "2026-12-01", "2026-12-01", "Demo",
                              [Message("user", "text", "add a cart"),
                               Message("assistant", "tool_use", str(root / "app.py"),
                                       tool_name="Write")])
            with mock.patch("projectale.dashboard.folder_sessions", return_value=[session]):
                server = make_server(Path(tmp) / "t.db", 0, project=str(root),
                                     sessions=lambda: [session])
                thread = threading.Thread(target=server.serve_forever, args=(0.02,))
                thread.start()
                try:
                    page = urlopen(f"http://127.0.0.1:{server.server_address[1]}/knowledge"
                                   ).read().decode()
                finally:
                    server.shutdown()
                    server.server_close()
                    thread.join()
            self.assertIn("id='profile'", page)
            self.assertIn("data-technology='Flask'", page)


class PluginAskTest(unittest.TestCase):
    """projectale ask: what the plugin runs for each question, and the exit codes it relies on."""

    def ask(self, folder, **patches):
        from contextlib import ExitStack

        from projectale import __main__ as cli
        out = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")  # it reconfigures stdout
        with ExitStack() as stack:
            stack.enter_context(mock.patch.object(cli.config, "DB_PATH", Path(folder) / "db"))
            stack.enter_context(mock.patch.object(cli.sys, "stderr", io.StringIO()))
            for name, value in patches.items():
                stack.enter_context(mock.patch.object(cli, name, value))
            stack.enter_context(redirect_stdout(out))
            cli.cmd_ask(mock.Mock(save=False, dispute=False, project=folder, model="m"))
        out.flush()
        return json.loads(out.buffer.getvalue())

    def test_a_new_question_is_printed_as_json_and_the_project_is_allowed(self):
        from projectale import __main__ as cli
        from projectale import quiz
        from projectale.exercises import Choice
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            (root / "app.py").write_text("x = 1\n" * 50)
            material = quiz.Material(root, [root / "app.py"], {}, "hi")
            choice = Choice("Why?", ["a", "b", "c"], 1, "Because.", "", "CORS", "Web & HTTP")
            with mock.patch.object(cli.quiz, "prepare", return_value=material), \
                    mock.patch.object(cli.exercises, "pick_architecture", return_value=True), \
                    mock.patch.object(cli.exercises, "ask_choice", return_value=choice):
                card = self.ask(folder, read_sessions=mock.Mock(return_value=[]))
            self.assertEqual((card["file"], card["question"], card["correct"], card["concept"]),
                             ("app.py", "Why?", 1, "CORS"))
            with Storage(Path(folder) / "db") as db:
                self.assertTrue(db.is_allowed(folder))

    def test_a_due_question_comes_back_without_calling_the_model(self):
        from projectale import __main__ as cli
        due = {"file": "a.py", "question": "Again?", "options": ["a", "b", "c"], "correct": 0}
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(cli.review, "next_due", return_value=due), \
                mock.patch.object(cli.exercises, "ask_choice") as model:
            self.assertEqual(self.ask(folder), {**due, "place": "a.py", "read": {}})
        model.assert_not_called()

    def test_a_worktree_shares_the_answers_and_permission_of_its_repository(self):
        import shutil

        from projectale import review
        from projectale.models import repository
        card = {"file": "app.py", "question": "Where?", "options": ["file", "memory"],
                "correct": 0, "explanation": "A file.", "quote": "", "concept": "Closures",
                "area": "JavaScript", "technology": "JavaScript", "difficulty": "easy"}
        with tempfile.TemporaryDirectory() as folder:
            top = Path(folder).resolve()
            main, tree = top / "shop", top / "shop" / ".claude" / "worktrees" / "one"
            (main / ".git" / "worktrees" / "one").mkdir(parents=True)
            tree.mkdir(parents=True)
            for link in (f"gitdir: {(main / '.git' / 'worktrees' / 'one').as_posix()}\n",
                         "gitdir: ../../../.git/worktrees/one\n"):
                (tree / ".git").write_text(link)
                self.assertEqual(repository(tree), str(main))
            self.assertEqual(repository(main), str(main))
            self.assertEqual(repository(top), str(top))
            (top / ".git").write_text("gitdir: ../.git/modules/lib\n")  # a submodule
            self.assertEqual(repository(top), str(top))
            with Storage(top / "db") as db:
                db.allow(str(main), "2026-12-01")
                self.assertTrue(db.is_allowed(str(tree)))
                review.record(db, tree, card, 1)
                self.assertEqual(len(review.missed(db, main)), 1)
                self.assertEqual(len(review.missed(db, tree)), 1)
                shutil.rmtree(tree)
                self.assertEqual([c["question"] for c in review.missed(db, main)], ["Where?"])
                self.assertEqual({e.project for e in db.list_exercises()}, {str(main)})

    def test_missed_questions_follow_a_renamed_or_moved_folder(self):
        import shutil

        from projectale import consent, review
        card = {"file": "app.py", "question": "Where?", "options": ["file", "memory"],
                "correct": 0, "explanation": "A file.", "quote": "", "concept": "Closures",
                "area": "JavaScript", "technology": "JavaScript", "difficulty": "easy"}
        with tempfile.TemporaryDirectory() as folder:
            top = Path(folder).resolve()
            old, other = top / "shop", top / "blog"
            for place in (old, other):
                place.mkdir()
            (old / "app.py").write_text("save(data)\n")
            with Storage(top / "db") as db:
                def waiting(root):
                    consent.give(db, str(root))
                    return [c["question"] for c in review.missed(db, root)]
                review.record(db, old, card, 1)
                self.assertEqual(waiting(other), [])  # the old folder is still there
                (top / "code").mkdir()
                for new in (top / "store", top / "code" / "store"):  # renamed, then moved
                    old = old.rename(new)
                    self.assertEqual(waiting(other), [])  # its place, but none of the files
                    self.assertEqual(waiting(new), ["Where?"])
                    self.assertEqual({e.project for e in db.list_exercises()}, {str(new)})
                    self.assertEqual({row[2] for row in db.knowledge()}, {str(new)})
                back = old.rename(top / "store")  # allowed already: nobody asks for it again
                later = datetime.now(timezone.utc) + timedelta(days=2)
                self.assertEqual(review.next_due(db, back, later)["question"], "Where?")
                shutil.rmtree(back)
                (top / "store2").mkdir()  # a new project with a file of the same name
                (top / "store2" / "app.py").write_text("other()\n")
                self.assertEqual(waiting(top / "store2"), [])

    def test_status_counts_the_answers_of_this_project_without_calling_the_model(self):
        from projectale import __main__ as cli
        from projectale import review
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            (root / "app.py").write_text("save(data)\n")
            session = Session("s1", "claude_code", str(root), "2026-12-01", "2026-12-01", "Demo",
                              [Message("user", "text", "save the data")])
            card = {"file": "app.py", "question": "Where?", "options": ["file", "memory"],
                    "correct": 0, "explanation": "A file.", "quote": "save(data)",
                    "concept": "State", "area": "Frontend"}
            with Storage(Path(folder) / "db") as db:
                review.record(db, root, card, 1)
                review.record(db, root, {**card, "question": "Why?"}, 0)
                review.record(db, root / "other", {**card, "concept": "Props"}, 0)
                db.save_repeat("2026-12-02T10:00:00+00:00", str(root), "Where?", True)
            out = io.StringIO()
            with mock.patch.object(cli.config, "DB_PATH", Path(folder) / "db"), \
                    mock.patch.object(cli, "read_sessions", return_value=[session]), \
                    mock.patch("projectale.llm.ask_claude") as model, redirect_stdout(out):
                cli.cmd_status(mock.Mock(project=str(root), skip=""))
                cli.cmd_status(mock.Mock(project=str(root), skip="s1"))  # the one going on now
            model.assert_not_called()
            first, second = map(json.loads, out.getvalue().splitlines())
            self.assertEqual(first, {"answered": 3, "right": 2, "today": ["State"], "back": 1,
                                     "sessions": 1})
            self.assertEqual(second["sessions"], 0)

    def test_a_known_question_is_asked_when_a_new_one_cannot_be_made(self):
        from projectale import __main__ as cli
        from projectale import quiz, review
        from projectale.llm import LLMError
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            card = {"file": "app.py", "question": "Known?", "options": ["a", "b", "c", "d"],
                    "correct": 0, "explanation": "e", "quote": "", "concept": "c", "area": "Tools",
                    "technology": "Python"}
            asked = mock.Mock(side_effect=LLMError("claude failed: You've hit your 5-hour limit"))
            (root / "app.py").write_text("x = 1\n" * 50)
            now = datetime.now(timezone.utc)
            with Storage(root / "db") as db:
                for name in ("Known?", "Known too?"):
                    review.record(db, root, {**card, "question": name}, 0,
                                  now - timedelta(days=9), sure=True)
                again = review.next_due(db, root)
                review.record(db, root, again, again["correct"], sure=True)  # so a new one is next
            with mock.patch.object(cli.quiz, "prepare", side_effect=quiz.NoMaterial("no code")):
                found = self.ask(folder, read_sessions=mock.Mock(return_value=[]))
            self.assertTrue(found["review"])
            written = Session("s", "claude_code", str(root), "2026", "2026", "t", [
                Message("user", "text", "make it"),
                Message("assistant", "tool_use", str(root / "app.py"), "", "Write")])
            browser = quiz.BrowserQuiz(root / "db", lambda: [written], ask=asked)
            reply = browser.next(str(root), 0)
            self.assertEqual(reply["status"], "working")
            browser.jobs[reply["job"]][1].done.wait(5)
            reply = browser.poll(reply["job"], 0)
            self.assertEqual((reply["status"], reply["card"]["question"]),
                             ("done", found["question"]))
            asked.assert_called_once()

    def test_a_failure_the_person_must_fix_exits_3_others_1(self):
        from projectale import __main__ as cli
        from projectale import quiz
        from projectale.llm import LLMError
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            (root / "app.py").write_text("x = 1\n" * 50)
            material = quiz.Material(root, [root / "app.py"], {}, "hi")
            for message, code in (("Not logged in. Please run /login", 3), ("socket hang up", 1)):
                with mock.patch.object(cli.quiz, "prepare", return_value=material), \
                        mock.patch.object(cli.exercises, "pick_architecture", return_value=True), \
                        mock.patch.object(cli.exercises, "ask_choice",
                                          side_effect=LLMError(message)), \
                        self.assertRaises(SystemExit) as stop:
                    self.ask(folder, read_sessions=mock.Mock(return_value=[]))
                self.assertEqual(stop.exception.code, code, message)


class TerminalMenuTest(unittest.TestCase):
    def test_pick_a_folder_run_a_command_and_quit(self):
        from projectale import __main__ as cli
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp, "alpha"), Path(tmp, "beta")
            a.mkdir(), b.mkdir()
            found = [Session(n, "claude_code", str(p), "2026-12-01", f"2026-12-0{i}",
                             messages=[Message("user", "text", "build")])
                     for i, (n, p) in enumerate((("s1", a), ("s2", b)), 1)]
            ran = []
            with mock.patch.object(cli.config, "DB_PATH", Path(tmp) / "db"), \
                    mock.patch.object(cli, "read_sessions", return_value=found), \
                    mock.patch.object(cli.os, "getcwd", return_value=tmp), \
                    mock.patch.object(cli, "cmd_analyze", side_effect=lambda args: ran.append(
                        ("analyze", args.project))), \
                    mock.patch.object(cli, "cmd_rate",
                                      side_effect=lambda args: ran.append(("rate",))), \
                    mock.patch.object(cli.ui, "ask", side_effect=["9", "2", "1", "x", "3", "q"]), \
                    redirect_stdout(io.StringIO()) as out:
                parser = cli.build_parser()  # built after the patches, so it runs the mocks
                cli.cmd_menu(parser)
            # "9" is not a folder and asks again; "2" picks the second folder listed
            self.assertEqual(ran, [("analyze", str(b)), ("rate",)])
            self.assertIn(i18n.t("menu_wrong", count=len(cli.MENU)), out.getvalue())

    def test_the_hint_names_the_command_that_was_used(self):
        from projectale import __main__ as cli
        server = mock.Mock(serve_forever=mock.Mock(side_effect=KeyboardInterrupt))
        for started, shown in (("/x/projectale/__main__.py", "python -m projectale --help"),
                               ("/x/bin/projectale", ": projectale --help")):
            with mock.patch.object(cli, "start_dashboard", return_value=(server, "http://x")), \
                    mock.patch.object(cli.webbrowser, "open"), \
                    mock.patch.object(cli.sys, "argv", [started]), \
                    redirect_stdout(io.StringIO()) as out:
                cli.cmd_dashboard(None)
            self.assertIn(shown, out.getvalue())

    def test_a_long_path_stays_on_its_line(self):
        from projectale import __main__ as cli
        with tempfile.TemporaryDirectory() as tmp:
            deep = Path(tmp, "a-rather-long-name-of-a-folder", "and-one-more-inside-of-it")
            deep.mkdir(parents=True)
            session = Session("s1", "claude_code", str(deep), "2026-12-01", "2026-12-01",
                              messages=[Message("user", "text", "build")])
            for columns in (70, 80, 120):
                size = os.terminal_size((columns, 40))
                with mock.patch("shutil.get_terminal_size", return_value=size), \
                        mock.patch.object(cli.ui, "ask", return_value=""), \
                        redirect_stdout(io.StringIO()) as out:
                    cli.choose_project([session])
                self.assertLessEqual(max(map(len, out.getvalue().splitlines())), columns)

    def test_the_menu_answers_while_its_dashboard_is_open(self):
        # The server held the terminal: the menu was on the screen and ignored what was typed.
        from projectale import __main__ as cli
        with tempfile.TemporaryDirectory() as tmp:
            session = Session("s1", "claude_code", tmp, "2026-12-01", "2026-12-01",
                              messages=[Message("user", "text", "build")])
            ran, servers, seen = [], [], []

            def server(*args, **more):
                servers.append(make_server(args[0], 0, sessions=lambda: [session]))
                return servers[-1]

            def look(url):
                with urlopen(url, timeout=5) as page:
                    seen.append((url, page.status))
            with mock.patch.object(cli.config, "DB_PATH", Path(tmp) / "db"), \
                    mock.patch.object(cli, "read_sessions", return_value=[session]), \
                    mock.patch.object(cli.os, "getcwd", return_value=tmp), \
                    mock.patch.object(cli, "make_server", side_effect=server), \
                    mock.patch.object(cli.webbrowser, "open", side_effect=look), \
                    mock.patch.object(cli, "cmd_rate", side_effect=lambda args: ran.append(1)), \
                    mock.patch.object(cli.ui, "ask", side_effect=["", "3", "", "q"]), \
                    redirect_stdout(io.StringIO()):
                cli.cmd_menu(cli.build_parser())
            servers[0].shutdown()
            servers[0].server_close()
            self.assertEqual(ran, [1])
            self.assertEqual(len(servers), 1)  # the second Enter opens the same page
            self.assertEqual([status for _, status in seen], [200, 200])

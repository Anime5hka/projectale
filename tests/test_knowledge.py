import json
import re
import shutil
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock
from urllib.request import urlopen

from projectale import dashboard, exercises, i18n, knowledge, profile, sources
from projectale.dashboard import index_page, knowledge_page, make_server
from projectale.exercises import Exercise
from projectale.storage import Storage


def answer(db, project, file, concept, area, verdict, day, question=None):
    question = question or f"{concept}?"
    db.save_concept(project, question, file, concept, area)
    db.save_exercise(Exercise(f"2026-12-{day:02d}T10:00:00", project, file, question, "a", verdict,
                              "f"))


class MasteryTest(unittest.TestCase):
    def test_levels(self):
        def level(scores, days=None):
            days = days or range(1, len(scores) + 1)
            return knowledge.mastery(scores, [f"2026-12-{d:02d}T10:00:00" for d in days])

        self.assertEqual(level([0.0]), (0.0, "weak"))
        self.assertEqual(level([1.0])[1], "learning")  # one answer can be luck
        self.assertEqual(level([1.0, 1.0], [1, 4])[1], "strong")
        # Two days apart: not yet remembered
        self.assertEqual(level([1.0, 1.0], [1, 3])[1], "learning")
        self.assertEqual(level([1.0, 1.0], [1, 1])[1], "learning")
        # three days of time, not three dates: late on the 1st to just after midnight on the 4th
        late = knowledge.mastery([1.0, 1.0],
                                 ["2026-12-01T23:30:00+00:00", "2026-12-04T00:10:00+00:00"])
        self.assertEqual(late[1], "learning")
        self.assertEqual(level([1.0, 0.5], [1, 9])[1], "learning")
        self.assertEqual(level([0.5, 0.0])[1], "weak")
        # only the latest five count: early misses are forgotten
        self.assertEqual(level([0.0, 0.0, 1, 1, 1, 1, 1]), (1.0, "strong"))

    def test_concepts_weakest_first_and_case_merged(self):
        rows = [("cURL", "Web", "/a", "s.js", "2026-12-01", 1.0),
                ("curl", "Web", "/b", "t.js", "2026-12-05", 1.0),
                ("SQL", "DB", "/a", "db.py", "2026-12-03", 0.0),
                ("Hooks", "React", "/a", "x.js", "2026-12-04", 0.5)]
        items = knowledge.concepts(rows)
        self.assertEqual([(c.name, c.level) for c in items],
                         [("SQL", "weak"), ("Hooks", "learning"), ("curl", "strong")])
        self.assertEqual(list(items[2].files), [("/a", "s.js"), ("/b", "t.js")])
        self.assertEqual(items[2].last, "2026-12-05")


class KnowledgePageTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "test.db"
        self.db = Storage(self.path)

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def test_empty_state_points_to_questions(self):
        page = knowledge_page(self.db)
        self.assertIn("a map of topics will be here", page)
        self.assertIn("href='/quiz'", page)
        self.assertNotIn("class='map'", page)
        self.assertNotIn("/graph.js", page)
        self.assertNotIn(i18n.t("worth_repeating"), index_page(self.db))

    def test_russian_page_names_the_areas_in_russian(self):
        # the model names areas in English; a Russian page showed "Databases" and "Testing"
        answer(self.db, "/one", "db.py", "SQL JOIN", "Databases", "good", 1)
        answer(self.db, "/one", "t.py", "mocks", "Testing", "missed", 2)
        answer(self.db, "/one", "x.py", "regex", "Something new", "good", 3)
        with mock.patch.object(i18n, "LANG", "ru"):
            page = knowledge_page(self.db)
        self.assertIn("Базы данных", page)
        self.assertIn("Тестирование", page)
        self.assertNotIn(">Databases<", page)
        self.assertIn("Something new", page)  # an area the interface doesn't know stays as is
        self.assertNotIn("ты дал", page)

    def test_russian_page_names_the_project_concept_in_russian(self):
        answer(self.db, "/one", "app.py", "Project architecture", "Architecture", "good", 1)
        with mock.patch.object(i18n, "LANG", "ru"):
            page = knowledge_page(self.db)
        self.assertIn("Устройство проекта", page)
        self.assertNotIn("Project architecture", page)

    def test_map_and_table_from_two_projects(self):
        answer(self.db, "/one", "app.py", "bit masks", "Python", "missed", 1)
        self.db.save_repeat("2026-12-03T10:00:00", "/one", "bit masks?", False)
        answer(self.db, "/one", "app.py", "walrus operator", "Python", "good", 2)
        answer(self.db, "/two", "server.js", "cURL", "Web", "good", 4)
        self.db.save_repeat("2026-12-08T10:00:00", "/two", "cURL?", True)
        page = knowledge_page(self.db)

        self.assertIn("href='/knowledge' aria-current='page'", page)
        self.assertIn("<script src='/graph.js' type='module'></script>", page)
        # what the full-screen button is called while the map is open
        self.assertIn(f"data-small='{i18n.t('map_small')}'", page)
        # graph.js takes everything it draws from the rows of the table
        drawn = re.findall(r"data-level='(\w+)' data-area='(\w+)' data-area-name='\w+'"
                           r" data-first='([\d-]+)\S*' data-answers='(\d)'"
                           r" data-words='[^']*' data-after='([^']*)' data-near='([^']*)'", page)
        # One was asked after the other in one file: that ties nothing, there is no line.
        self.assertEqual(drawn, [("weak", "Python", "2026-12-01", "2", "", ""),
                                 ("learning", "Python", "2026-12-02", "1", "", ""),
                                 ("strong", "Web", "2026-12-04", "2", "", "")])
        for level in knowledge.LEVELS:
            self.assertRegex(page, f"data-only='{level}'.*?<b>1</b>")
        rows = re.findall(r"<tr id='(concept-\d)'[^>]*><td dir='auto'>([^<]+)</td>"
                          r"<td class='level'>.*?</svg>([^<]+)</td>"
                          r"<td class='number'>(\d+)</td>.*?<time>([^<]+)</time>", page)
        self.assertEqual(rows, [("concept-1", "bit masks", "Worth repeating", "2", "2026-12-03"),
                                ("concept-2", "walrus operator", "Learning", "1", "2026-12-02"),
                                ("concept-3", "cURL", "Known well", "2", "2026-12-08")])
        self.assertIn("server.js", page)

        progress = index_page(self.db)
        self.assertIn("href='/knowledge#concept-1'>bit masks</a>", progress)
        self.assertNotIn("cURL</a>", progress)

    @unittest.skipUnless(shutil.which("node"), "needs Node.js")
    def test_a_name_in_the_table_opens_its_card_on_the_map(self):
        script = Path(dashboard.__file__).with_name("graph.js").read_text(encoding="utf-8")
        table = script[script.index("const show = "):
                       script.index('const search = map')]
        page = """
const done = [], cell = { replaceChildren: (it) => { cell.button = it; } };
const nodes = [{ id: "concept-1", name: "CORS", row: { cells: [cell] } }];
let follow;
const window = { addEventListener: (_, act) => { follow = act; } }, location = { hash: "" };
const make = (tag, text) => ({ tag, text, addEventListener(_, press) { this.press = press; } });
const map = { scrollIntoView: () => done.push("map in sight") };
const card = { querySelector: () => ({ focus: () => done.push("focus in the card") }) };
const pick = (node, fly) => done.push(`${node.name} ${fly}`);
""" + table + """
cell.button.press();
follow(); // a link to no concept opens nothing
const pressed = done.splice(0).join(", ");
location.hash = "#concept-1"; // a link from the progress page
follow();
console.log(cell.button.tag, cell.button.text, pressed, done.join(", "));"""
        done = subprocess.run([shutil.which("node"), "--input-type=module", "-"], input=page,
                              capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(done.stdout.strip(),
                         "button CORS map in sight, CORS true, focus in the card "
                         "map in sight, CORS true", done.stderr)

    @unittest.skipUnless(shutil.which("node"), "needs Node.js")
    def test_many_concepts_of_one_file_stay_apart_on_the_map(self):
        # They all lead to the first one: from about 30 its place ran away to infinity, and the map
        # of a project of one file was empty.
        script = Path(dashboard.__file__).with_name("graph.js").read_text(encoding="utf-8")
        layout = script[:script.index("let grown")]
        page = """
const canvas0 = { getContext: () => ({}), clientWidth: 1000, clientHeight: 600 };
const map0 = { querySelector: () => canvas0 };
const rows = Array.from({ length: 60 }, (_, i) => ({ id: `c${i}`, cells: [{ textContent: `c${i}` }],
  dataset: { level: "weak", area: "Web", areaName: "Web", answers: "1", near: "",
    first: String(100 + i), after: i ? "c0" : "" } }));
globalThis.document = { querySelector: () => map0, querySelectorAll: () => rows };
globalThis.matchMedia = () => ({ matches: true });
"""
        end = """
const far =
  nodes.flatMap((a, i) => nodes.slice(i + 1).map((b) => Math.hypot(a.x - b.x, a.y - b.y)));
console.log(JSON.stringify([Math.min(...far), Math.max(...far)]));
"""
        ran = subprocess.run(["node", "-e", page + layout + end], capture_output=True, text=True,
                             timeout=60)
        self.assertEqual(ran.returncode, 0, ran.stderr)
        nearest, furthest = json.loads(ran.stdout)
        self.assertGreater(nearest, 5)
        self.assertLess(furthest, 3000)

    @unittest.skipUnless(shutil.which("node"), "needs Node.js")
    def test_related_areas_lie_side_by_side_on_the_map(self):
        # Their places went by size alone: the web lay across the map from databases.
        script = Path(dashboard.__file__).with_name("graph.js").read_text(encoding="utf-8")
        listed = script[script.index("const NEIGHBOURS"):script.index("const nodes")]
        named = {name for pair in re.findall(r'\["([^"]+)", "([^"]+)"', listed) for name in pair}
        self.assertLessEqual(named, {*exercises.AREAS, "Architecture",
                                     *(topic.area for topic in sources.topics().values())})
        sizes = {"Frontend": 40, "JavaScript": 30, "Databases": 25, "Security": 17, "Python": 28,
                 "System design": 28, "Web & HTTP": 12, "Testing": 3, "Git": 2}
        page = """
const sizes = %s, wide = %d;
const key = (area, i) => area.replace(/\\W/g, "") + i;
const canvas0 = { getContext: () => ({}), clientWidth: wide, clientHeight: 600 };
const map0 = { querySelector: () => canvas0 };
const rows = Object.entries(sizes).flatMap(([area, count]) =>
  Array.from({ length: count }, (_, i) => ({
  id: key(area, i), cells: [{ textContent: area + i }],
  dataset: { level: "new", area, areaName: area,
    answers: "0", near: "", first: "~", after: i ? key(area, Math.floor((i - 1) / 3)) : "" } })));
globalThis.document = { querySelector: () => map0, querySelectorAll: () => rows };
globalThis.matchMedia = () => ({ matches: true });
"""
        end = """
const gap = (a, b) => Math.min(...called.get(a).nodes.flatMap((p) =>
  called.get(b).nodes.map((q) => Math.hypot(p.x - q.x, p.y - q.y))));
console.log(JSON.stringify([gap("Frontend", "JavaScript"), gap("Web & HTTP", "JavaScript"),
  gap("Web & HTTP", "Python"), gap("Web & HTTP", "Databases")]));
"""
        for wide in (1000, 390):  # a computer and a phone
            ran = subprocess.run(["node", "-e", page % (json.dumps(sizes), wide)
                                  + script[:script.index("let grown")] + end],
                                 capture_output=True, text=True, timeout=60)
            self.assertEqual(ran.returncode, 0, ran.stderr)
            self.assertLess(max(json.loads(ran.stdout)), 200, (wide, ran.stdout))

    def test_the_map_script_reads_only_what_the_page_gives(self):
        # a renamed attribute would leave the map empty without any error on the server
        answer(self.db, "/p", "app.py", "CORS", "Web", "good", 1)
        page = knowledge_page(self.db)
        script = Path(dashboard.__file__).with_name("graph.js").read_text(encoding="utf-8")
        for name in set(re.findall(r"dataset\.(\w+)", script)) - {"theme"}:
            attribute = "data-" + re.sub("[A-Z]", lambda m: "-" + m[0].lower(), name)
            self.assertIn(f"{attribute}='", page, name)
        css = Path(dashboard.__file__).with_name("dashboard.css").read_text(encoding="utf-8")
        for name in re.findall(r'v\("(--[\w-]+)"\)', script):
            self.assertEqual(css.count(f"  {name}: "), 2, name)  # in the dark and the light theme

    def test_names_from_the_model_are_escaped(self):
        answer(self.db, "/p", "<b>.py", "<script>alert(1)</script>", "<i>x</i>' onmouseover='y",
               "missed", 1)
        page, progress = knowledge_page(self.db), index_page(self.db)
        for html in (page, progress):
            self.assertNotIn("<script>alert", html)
            self.assertNotIn("<i>x</i>", html)
            self.assertNotIn("' onmouseover", html)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", page)
        self.assertIn("&lt;b&gt;.py", page)

    def test_russian(self):
        answer(self.db, "/p", "a.py", "SQL", "", "missed", 1)
        with mock.patch.object(i18n, "LANG", "ru"):
            page = knowledge_page(self.db)
        self.assertIn(">Знания<", page)
        self.assertIn("Стоит повторить", page)
        self.assertIn("Другое", page)  # no area given

    def test_served(self):
        answer(self.db, "/p", "a.py", "SQL", "Databases", "good", 1)
        server = make_server(self.path, 0, sessions=lambda: [])
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        try:
            base = f"http://127.0.0.1:{server.server_address[1]}"
            page = urlopen(base + "/knowledge").read().decode()
            with urlopen(base + "/graph.js") as script:
                self.assertIn("javascript", script.headers["Content-Type"])
                self.assertIn(b"canvas", script.read())
        finally:
            server.shutdown()
            server.server_close()
            thread.join()
        self.assertIn("SQL", page)
        self.assertNotIn("<script>", page)  # only /app.js and /graph.js, by src


if __name__ == "__main__":
    unittest.main()


class SameNameTest(unittest.TestCase):
    def test_same_file_name_in_two_projects_shows_the_folder(self):
        from projectale.exercises import Exercise
        from projectale.storage import Storage
        with tempfile.TemporaryDirectory() as tmp, Storage(Path(tmp) / "k.db") as db:
            for project in ("/p/habits", "/p/habits-en"):
                db.save_concept(project, "q", "habits.py", "sets", "Python")
                db.save_exercise(Exercise("2026-12-06T10:00:00", project, "habits.py", "q", "a",
                                          "good", "f"))
            page = knowledge_page(db)
        self.assertIn("habits/habits.py", page)
        self.assertIn("habits-en/habits.py", page)


class ProgressTest(unittest.TestCase):
    def test_topics_of_a_technology_asked_about_and_known_well(self):
        total = len(sources.of("React"))
        rows = [("Props", "Frontend", "/p", "a.jsx", "2026-12-01T10:00:00", 1),
                ("Props", "Frontend", "/p", "a.jsx", "2026-12-05T10:00:00", 1),
                ("State", "Frontend", "/p", "a.jsx", "2026-12-05T10:00:00", 0),
                ("something of its own", "Frontend", "/p", "a.jsx", "2026-12-05T10:00:00", 1)]
        items = knowledge.concepts(rows)
        self.assertEqual(knowledge.progress(items, "React"), (1, 2, total))
        self.assertEqual(knowledge.progress([], "React"), (0, 0, total))
        self.assertIsNone(knowledge.progress(items, "D3"))  # no list of topics

    def test_the_same_word_in_another_language_is_no_topic(self):
        items = knowledge.concepts([
            ("Closures", "JavaScript", "/p", "a.js", "2026-12-01T10:00:00", 1),
            ("Closures", "Go", "/p", "a.go", "2026-12-02T10:00:00", 0),
            ("closures", "Go", "/p", "b.go", "2026-12-03T10:00:00", 0)])
        self.assertEqual([(c.name, c.area, c.scores) for c in items],
                         [("closures", "Go", [0, 0]), ("Closures", "JavaScript", [1])])
        self.assertEqual(knowledge.progress(items, "JavaScript")[1], 1)
        self.assertEqual(knowledge.progress(items[:1], "JavaScript")[1], 0)
        ids = dashboard.topic_ids(items, [])
        self.assertEqual(ids, {"Closures": dashboard.concept_id(1)})
        table = dashboard.concept_table(items, ids)
        self.assertEqual(table.count("target='_blank'"), 1)  # Read is only next to the topic

    def test_a_long_table_is_folded(self):
        def table(count: int) -> str:
            items = knowledge.concepts([(f"Topic {n}", "Go", "/p", "a.go", "2026-12-01T10:00:00", 1)
                                        for n in range(count)])
            return dashboard.concept_table(items, {})
        shown = dashboard.SHOWN_TOPICS
        self.assertNotIn("<details", table(shown + 1))  # one hidden row isn't worth a click
        first, rest = table(shown + 5).split("<details")
        self.assertEqual((first.count("data-level="), rest.count("data-level=")), (shown, 5))
        self.assertIn(i18n.t("show_rest", count=5), rest)
        self.assertEqual(rest.count("data-card="), 1)  # the card on the map reads its table's head

    def test_the_page_shows_it(self):
        entry = {"level": "easy", "knows": [], "gaps": []}
        with tempfile.TemporaryDirectory() as tmp, Storage(Path(tmp) / "k.db") as db:
            profile.save(Path(tmp), {"technologies": {"React": entry, "D3": entry}})
            items = knowledge.concepts([("Props", "Frontend", "/p", "a.jsx", at, 1) for at in
                                        ("2026-12-01T10:00:00", "2026-12-05T10:00:00")])
            page = dashboard.profile_form(db, items)
        self.assertIn(i18n.t("topics_done", asked=1, total=len(sources.of("React"))), page)
        self.assertIn(i18n.t("topics_known", known=1), page)
        self.assertEqual(page.count("class='topics'"), 1)  # D3 has no list, so no number

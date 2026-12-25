import math
import re
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock
from urllib.request import urlopen

from projectale import i18n, knowledge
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
        rows = [("CORS", "Web", "/a", "s.js", "2026-12-01", 1.0),
                ("cors", "Web", "/b", "t.js", "2026-12-05", 1.0),
                ("SQL", "DB", "/a", "db.py", "2026-12-03", 0.0),
                ("Hooks", "React", "/a", "x.js", "2026-12-04", 0.5)]
        items = knowledge.concepts(rows)
        self.assertEqual([(c.name, c.level) for c in items],
                         [("SQL", "weak"), ("Hooks", "learning"), ("cors", "strong")])
        self.assertEqual(list(items[2].files), [("/a", "s.js"), ("/b", "t.js")])
        self.assertEqual(items[2].last, "2026-12-05")

    def test_layout_is_fixed_and_apart(self):
        rows = [(f"c{n}", f"area{n % 3}", "/p", "f.py", "2026-12-01", 1.0) for n in range(9)]
        first, second = knowledge.concepts(rows), knowledge.concepts(rows)
        knowledge.layout(knowledge.areas(first))
        hubs = knowledge.layout(knowledge.areas(second))
        self.assertEqual([(c.x, c.y) for c in first], [(c.x, c.y) for c in second])
        self.assertEqual(len(hubs), 3)
        spots = ({(round(c.x), round(c.y)) for c in first}
                 | {(round(x), round(y)) for x, y in hubs.values()})
        self.assertEqual(len(spots), 12)

    def test_a_big_area_leaves_room_for_its_names(self):
        # neighbours were placed by the circles only, so their names ran into the big area's names
        rows = [(f"concept {n}", "Python", "/p", "f.py", "2026-12-01", 1.0) for n in range(20)]
        rows += [(f"thing {n}", f"area {n:02d}", "/p", "f.py", "2026-12-01", 1.0)
                 for n in range(14)]
        hubs = knowledge.layout(knowledge.areas(knowledge.concepts(rows)))
        names = list(hubs)
        big = names.index("Python")
        for other in (names[big - 1], names[(big + 1) % len(names)]):
            apart = math.dist(hubs["Python"], hubs[other])
            self.assertGreaterEqual(apart, knowledge.ring(20) + knowledge.LABEL + knowledge.ring(1))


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
        self.assertIn("Empty for now", page)
        self.assertIn("href='/quiz'", page)
        self.assertNotIn("class='chart graph'", page)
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

    def test_graph_and_table_from_two_projects(self):
        answer(self.db, "/one", "app.py", "async/await", "Python", "missed", 1)
        self.db.save_repeat("2026-12-03T10:00:00", "/one", "async/await?", False)
        answer(self.db, "/one", "app.py", "context managers", "Python", "good", 2)
        answer(self.db, "/two", "server.js", "CORS", "Web", "good", 4)
        self.db.save_repeat("2026-12-08T10:00:00", "/two", "CORS?", True)
        page = knowledge_page(self.db)

        self.assertIn("href='/knowledge' aria-current='page'", page)
        self.assertEqual(page.count("class='hub'"), 2)          # Python and Web
        self.assertEqual(page.count("class='to-area'"), 3)
        self.assertEqual(page.count("class='same-file'"), 1)     # both from app.py
        self.assertEqual(page.count("<a class='concept' href='#concept-"), 3)
        rows = re.findall(r"<tr id='(concept-\d)'><td dir='auto'>([^<]+)</td>"
                          r"<td class='level'>.*?</svg>([^<]+)</td>"
                          r"<td class='number'>(\d+)</td>.*?<time>([^<]+)</time>", page)
        self.assertEqual(rows, [("concept-1", "async/await", "Worth repeating", "2", "2026-12-03"),
                                ("concept-2", "context managers", "Learning", "1", "2026-12-02"),
                                ("concept-3", "CORS", "Known well", "2", "2026-12-08")])
        self.assertIn("server.js", page)
        self.assertIn("class='node weak'", page)

        progress = index_page(self.db)
        self.assertIn("href='/knowledge#concept-1'>async/await</a>", progress)
        self.assertNotIn("CORS</a>", progress)

    def test_same_file_links_stay_inside_an_area(self):
        # lines between areas ran across the whole graph and hid it
        answer(self.db, "/p", "server.py", "CORS", "Web", "good", 1)
        answer(self.db, "/p", "server.py", "cookies", "Web", "good", 2)
        answer(self.db, "/p", "server.py", "architecture", "Architecture", "good", 3)
        answer(self.db, "/p", "server.py", "SQL injection", "Security", "good", 4)
        page = knowledge_page(self.db)
        self.assertEqual(page.count("class='same-file'"), 1)  # CORS and cookies only

    def test_many_concepts_of_one_file_are_linked_in_a_chain(self):
        # every pair linked made 190 lines for 20 concepts: a gray disc
        for n in range(20):
            answer(self.db, "/p", "big.py", f"concept {n:02d}", "Python", "good", 1 + n)
        page = knowledge_page(self.db)
        self.assertEqual(page.count("class='same-file'"), 19)
        # names on a full circle point outward, so neighbours at its top and bottom do not overlap
        self.assertEqual(page.count("<text transform='rotate("), 20)

    def test_a_wide_graph_scrolls_instead_of_shrinking_its_text(self):
        # fifteen areas squeezed into the page made 14 px names about 5 px
        for n in range(15):
            answer(self.db, "/p", "a.py", f"concept {n}", f"area {n}", "good", 1 + n)
        page = knowledge_page(self.db)
        width = float(re.search(r"<svg viewBox='\S+ \S+ (\S+) \S+'",
                                page[page.index("chart graph"):])[1])
        self.assertIn(f"--min-width:{width * 0.65:.0f}px", page)
        css = Path(__file__).parent.parent.joinpath("projectale", "dashboard.css").read_text()
        wide = css.rsplit("@media (max-width: 36rem)", 1)[0]
        self.assertIn(".graph {\n  overflow-x: auto;", wide)

    def test_names_of_a_small_area_stay_level(self):
        for n in range(3):
            answer(self.db, "/p", "a.py", f"concept {n}", "Python", "good", 1 + n)
        self.assertNotIn("<text transform='rotate(", knowledge_page(self.db))

    def test_area_name_is_on_the_side_away_from_its_concepts(self):
        # under the hub it sat on the line to a concept below it
        answer(self.db, "/p", "a.py", "one", "A", "missed", 1)
        answer(self.db, "/p", "a.py", "two", "B", "missed", 2)
        page = knowledge_page(self.db)
        hubs = [float(y) for y in re.findall(r"class='hub' cx='[^']+' cy='([^']+)'", page)]
        labels = [float(y) for y in re.findall(r"class='hub-label' x='[^']+' y='([^']+)'", page)]
        concepts = [float(y)
                    for y in re.findall(r"class='node weak' cx='[^']+' cy='([^']+)' r='1", page)]
        for hub, label, concept in zip(hubs, labels, concepts):
            self.assertEqual(label < hub, concept > hub)

    def test_dots_of_a_full_circle_do_not_cover_the_area_name(self):
        for area in ("A very long name of an area", "Python"):
            for n in range(9):
                answer(self.db, "/p", "a.py", f"{area} {n}", area, "good", 1 + n)
        page = knowledge_page(self.db)
        dots = [(float(x), float(y)) for x, y in re.findall(
            r"class='node \w+' cx='([^']+)' cy='([^']+)' r='1", page)]
        names = re.findall(r"class='hub-label' x='([^']+)' y='([^']+)' text-anchor='middle'>"
                           r"([^<]+)<", page)
        self.assertEqual(len(names), 2)
        for x, y, name in names:
            half = len(name) * 8.5 / 2 + 10  # half of the name and a dot's radius
            for dot_x, dot_y in dots:
                self.assertFalse(abs(dot_x - float(x)) < half and -22 < dot_y - float(y) < 10, name)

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
            page = urlopen(f"http://127.0.0.1:{server.server_address[1]}/knowledge").read().decode()
        finally:
            server.shutdown()
            server.server_close()
            thread.join()
        self.assertIn("SQL", page)
        self.assertNotIn("<script>", page)  # only /app.js, by src


if __name__ == "__main__":
    unittest.main()


class ScriptTest(unittest.TestCase):
    def test_chart_tooltips_skip_the_knowledge_graph(self):
        # The graph is a .chart too, without the findings
        # chart's data: a bare ".chart" broke the page's script.
        script = (Path(__file__).parent.parent / "projectale" / "dashboard.js").read_text(
            encoding="utf-8")
        self.assertNotIn('querySelectorAll(".chart")', script)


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

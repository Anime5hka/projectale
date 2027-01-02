"""The list of topics, what it puts into a request, and where it shows up."""
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from projectale import exercises, i18n, knowledge, profile, sources, technologies
from projectale.dashboard import knowledge_page, topics_page
from projectale.storage import Storage
from tests.test_knowledge import answer

KNOWN = {*technologies.PYTHON.values(), *technologies.NPM.values(),
         *technologies.NPM_SCOPES.values(), *technologies.LANGUAGES.values(),
         *technologies.COMMANDS.values(), *technologies.AROUND, "Jupyter",
         *(name for found in technologies.OTHERS.values() for name in found.values())}


class ListTest(unittest.TestCase):
    """The file itself: a slip in it would show up as a missing topic or a dead link."""

    def test_every_topic_is_whole(self):
        data = json.loads(Path(sources.__file__).with_name("sources.json").read_text("utf-8"))
        listed = [t["name"] for entry in data["subjects"].values() for t in entry["topics"]]
        self.assertEqual(len({name.casefold() for name in listed}), len(listed))
        for topic in sources.topics().values():
            with self.subTest(topic.name):
                self.assertIn(topic.level, technologies.DIFFICULTIES)
                self.assertRegex(topic.ru, r"\w")
                self.assertLessEqual({*topic.after}, {*listed} - {topic.name})
                for link in topic.links:
                    self.assertRegex(link, r"^https://[^\s{}'\"<>]+$")
                self.assertIs(sources.find(topic.name, topic.area), topic)
        for entry in data["subjects"].values():
            self.assertLessEqual({*entry.get("for", ()), *entry.get("with", ())},
                                 KNOWN | {"Git"} | {*technologies.PROGRAMS})
        self.assertEqual({name for name, entry in data["subjects"].items() if "with" in entry}
                         | {"Git", *technologies.AROUND}, {*technologies.SUBJECTS})
        for name in (*technologies.SUBJECTS, *technologies.PROGRAMS):
            self.assertTrue(sources.of(name), name)

    def test_topics_that_meet_are_of_two_areas_and_do_not_change_what_is_asked(self):
        pairs = json.loads(Path(sources.__file__).with_name("sources.json")
                           .read_text("utf-8"))["near"]
        self.assertEqual(len({frozenset(pair) for pair in pairs}), len(pairs))
        for a, b in pairs:
            with self.subTest(f"{a}, {b}"):
                one, other = sources.topics()[a], sources.topics()[b]
                self.assertNotEqual(one.area, other.area)
                self.assertFalse({a, b} & {*one.after, *other.after})
        with patch.object(sources, "near", side_effect=AssertionError):
            self.assertTrue(sources.next_topics("React", "medium", set(), 30))

    def test_every_technology_is_in_a_direction(self):
        found = sources.directions()
        self.assertEqual({name for names in found.values() for name in names},
                         {*sources._data()["subjects"]})
        for name, names in found.items():
            with self.subTest(name):
                self.assertEqual(len({*names}), len(names))
                with patch.object(i18n, "LANG", "ru"):
                    self.assertRegex(sources.direction(name), r"\w")

    def test_no_technology_has_only_a_few_topics(self):
        # Four topics are over in a day, and then the model picks them itself.
        few = [name for name, entry in sources._data()["subjects"].items()
               if len(entry["topics"]) < 12]
        self.assertEqual(few, [])

    def test_no_topic_builds_on_itself_through_others(self):
        def below(name, way=()):
            self.assertNotIn(name, way)
            for earlier in sources.topics()[name].after:
                below(earlier, (*way, name))
        for name in sources.topics():
            below(name)


class ChoiceTest(unittest.TestCase):
    def test_other_names_lead_to_the_topic_and_the_area_tells_languages_apart(self):
        self.assertEqual(sources.find("useEffect", "Frontend").name, "Effects")
        self.assertEqual(sources.find("closures", "Python").name, "Closures in Python")
        self.assertEqual(sources.find("Closures", "JavaScript").name, "Closures")
        self.assertIsNone(sources.find("closures", "Software design"))
        self.assertIsNone(sources.find("arrow functions", "Python"))  # only JavaScript has them
        self.assertEqual(sources.find("async/await", "Python").name, "Coroutines")
        self.assertEqual(sources.find("async/await", "JavaScript").subject, "JavaScript")
        for area, subject in (("Python", "asyncio"), ("JavaScript", "Node.js")):
            self.assertEqual(sources.find("event loop blocking", area).subject, subject)
        self.assertIsNone(sources.find("made up"))

    def test_a_file_gets_the_topics_of_its_technology(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            for name, code, technology, topic in (
                    ("Shop.java", "import org.springframework.stereotype.Service;", "Spring",
                     "Spring beans"),
                    ("Shop.cs", "using Microsoft.AspNetCore.Mvc;", "ASP.NET Core",
                     "Routing in ASP.NET Core"),
                    ("Player.cs", "using UnityEngine;", "Unity", "Prefabs"),
                    ("shop.rb", "class Shop < ApplicationRecord\nend", "Rails", "Rails routes"),
                    ("run.sh", "echo hi", "Shell", "Exit codes"),
                    ("deploy.sh", "ansible-playbook site.yml", "Ansible", "Playbooks"),
                    ("shop.c", "int main(void) {}", "C", "C pointers")):
                with self.subTest(technology):
                    (root / name).write_text(code)
                    self.assertIn(technology, technologies.used_in(root / name, root))
                    first = sources.next_topics(technology, "easy", set(), 30)
                    self.assertIn(topic, [t.name for t in first])
        self.assertEqual(sources.find("pointers in C", "C").subject, "C")

    def test_a_server_brings_system_design(self):
        self.assertEqual(sources.with_subjects(["FastAPI", "Python"]),
                         ["FastAPI", "System design", "Web security", "Python"])
        self.assertEqual(sources.with_subjects(["pandas", "Python"]), ["pandas", "Python"])
        self.assertEqual(sources.with_subjects(["Shell"]), ["Linux", "Shell"])

    def test_workflows_of_github_are_seen_by_their_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            (root / "app.py").write_text("print(1)")
            self.assertNotIn("GitHub Actions", technologies.used_in(root / "app.py", root))
            (root / ".github" / "workflows").mkdir(parents=True)
            self.assertIn("GitHub Actions", technologies.used_in(root / "app.py", root))

    def test_the_next_topic_is_on_the_level_and_builds_on_known_ones(self):
        def names(level, touched=()):
            return [t.name for t in sources.next_topics("PostgreSQL", level, {*touched}, 99)]
        medium = names("medium")
        self.assertLess(medium.index("Transactions"), medium.index("Transaction isolation"))
        self.assertLess(medium.index("Transaction isolation"), medium.index("Primary key"))
        self.assertLess(medium.index("Primary key"), medium.index("MVCC"))
        self.assertNotIn("Joins", names("easy", ["Joins"]))
        self.assertEqual(names("easy")[:2], ["Selecting rows", "JSONB"])  # SQL, then its own

    def test_a_request_never_repeats_a_topic_and_leaves_room_for_a_gap(self):
        wanted = [("React", "easy"), ("React", "easy"), ("React", "medium"), ("D3", "easy")]
        plain = sources.assign(wanted, {}, {"Components"})
        self.assertEqual(len({t.name for t in plain[:3]}), 3)
        self.assertNotIn("Components", [t.name for t in plain[:3]])
        self.assertIsNone(plain[3])  # no list for it: the model chooses, as before
        gaps = sources.assign(wanted, {"React": ["props"]}, set())
        self.assertEqual([t is None for t in gaps], [True, False, False, True])

    def test_the_question_is_saved_under_its_topic(self):
        prompts = []

        def model(prompt, model):
            prompts.append(prompt)
            return json.dumps({"questions": [
                {"line": 1, "question": "q?", "options": ["a", "b", "c", "d"], "explanation": "e",
                 "concept": "useEffect stuff", "area": "Tools"}]})
        topic = sources.topics()["Effects"]
        with patch("projectale.exercises.pick_interview", lambda level: True):
            made = exercises.ask_batch([("React", "medium"), ("React", "medium")], "{}", "hi",
                                       ask=model, topics=[topic])[0]
        self.assertEqual((made.concept, made.area), ("Effects", "Frontend"))
        self.assertIn("1. React, medium, interview, about: Effects\n2. React, medium, interview\n",
                      prompts[0])
        self.assertEqual(sources.read(vars(made)),
                         {"name": "React docs", "url": topic.links[0]})


class PageTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name)
        self.db = Storage(self.data / "p.db")
        self.addCleanup(self.db.close)
        profile.save(self.data, {"technologies": {"React": {"level": "easy"}}})

    def test_old_names_of_one_topic_are_one_concept(self):
        answer(self.db, "/one", "a.jsx", "useState", "Frontend", "good", 1)
        answer(self.db, "/one", "b.jsx", "component state", "JavaScript", "missed", 2)
        found = knowledge.concepts(self.db.knowledge())
        self.assertEqual([(c.name, c.area, c.scores) for c in found],
                         [("State", "Frontend", [1.0, 0.0])])
        self.assertEqual(sources.touched(self.db.asked_concepts()), {"State"})

    def test_topics_ahead_stand_on_the_map_up_to_the_next_level(self):
        answer(self.db, "/one", "a.jsx", "useState", "Frontend", "good", 1)
        page = knowledge_page(self.db)
        rows = dict(re.findall(r"<tr id='([\w-]+)' data-level='new'.*?<td>([^<]+)</td>", page))
        names = {name: key for key, name in rows.items()}
        self.assertIn("Props", names)
        self.assertIn("Effects", names)        # medium: one level up
        self.assertNotIn("Suspense", names)    # hard: not yet
        self.assertNotIn("State", names)       # asked about already
        self.assertNotIn("Primary key", names)  # no database in this profile
        # The answered topic is tied to what it builds on, though nobody asked about that yet.
        self.assertRegex(page, f"id='concept-1'[^>]* data-after='{names['Props']}'")
        # All it builds on, not only the first one.
        self.assertRegex(page, f"id='{names['Controlled inputs']}'[^>]*"
                               f" data-after='concept-1 {names['Event handlers']}'")
        self.assertIn(f"<b>{len(names)}</b>", page)
        # It is a part of the list, and the page leads to the whole one.
        self.assertIn(f"The whole list has {len(sources.topics())}.", page)
        self.assertIn("href='/topics#devops'", page)
        # The search finds a topic by its technology and in both languages.
        self.assertRegex(page, r"id='concept-1'[^>]* data-words='React State Состояние[^']*'")
        with patch.object(i18n, "LANG", "ru"):
            russian = knowledge_page(self.db)
        self.assertIn("Состояние", russian)
        self.assertIn("https://ru.react.dev/learn/passing-props-to-a-component", russian)

    def test_the_whole_list_goes_from_a_direction_to_its_technologies_and_topics(self):
        answer(self.db, "/one", "a.jsx", "useState", "Frontend", "good", 1)
        page = topics_page(self.db, {})
        self.assertIn("<section id='devops'><h2>DevOps</h2>", page)
        devops = page.split("id='devops'")[1].split("</section>")[0]
        for name in ("Linux", "Docker", "Kubernetes", "GitHub%20Actions"):
            self.assertIn(f"href='/topics?direction=DevOps&amp;technology={name}'", devops)
        self.assertRegex(page, r">React</a> <span class='muted'>1 of \d+<")
        react = topics_page(self.db, {"technology": ["React"]})
        self.assertEqual(react.count("<li>"), len(sources.own("React")))
        self.assertRegex(react, r"<li><div>State <span class='level'>.*?Learning</span>")
        self.assertIn("Builds on: ", react)
        # Linux is in several directions: the page keeps the one the person came from.
        for asked, shown in (("Pentesting", "Burp Suite"), ("DevOps", "Terraform"), ("x", "nginx")):
            query = {"technology": ["Linux"], "direction": [asked]}
            self.assertIn(f">{shown}</a>", topics_page(self.db, query))
        self.assertIsNone(topics_page(self.db, {"technology": ["<b>"]}))
        with patch.object(i18n, "LANG", "ru"):
            self.assertIn("<h2>Пентест</h2>", topics_page(self.db, {}))
            self.assertIn("Пользователь root и sudo",
                          topics_page(self.db, {"technology": ["Linux"]}))

    def test_a_broken_profile_leaves_the_map_without_them(self):
        answer(self.db, "/one", "a.jsx", "useState", "Frontend", "good", 1)
        profile.path(self.data).write_text("{", encoding="utf-8")
        self.assertNotIn("data-level='new'", knowledge_page(self.db))

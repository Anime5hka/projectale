import json
import random
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from projectale import quiz, review, technologies
from projectale.exercises import ask_choice, is_safe_code, is_setup
from projectale.redact import read_text
from projectale.storage import Storage
from projectale.technologies import difficulties, pick, rested, used_in

REPLY = json.dumps({"question": "What is useState for?",
                    "options": ["state", "styles", "routes", "tests"],
                    "explanation": "It keeps a value.", "quote": "", "concept": "useState",
                    "area": "Frontend"})


class TechnologiesTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_python_imports(self):
        app = self.write("app.py", "import os, sqlite3 as db\nfrom fastapi import FastAPI\n"
                                   "import helpers\n    # import flask\n")
        self.assertEqual(used_in(app, self.root), ["SQLite", "FastAPI", "Python"])

    def test_a_listed_library_counts_under_its_own_name(self):
        app = self.write("app.py", "import loguru\nimport unknown_thing\n")
        self.assertEqual(used_in(app, self.root), ["Python"])
        self.write("pyproject.toml", '[project]\nname = "x"\ndependencies = ["loguru>=0.7"]\n')
        self.assertEqual(used_in(app, self.root), ["loguru", "Python"])

    def test_lists_written_on_windows(self):
        app = self.write("app.py", "import loguru\n")
        for encoding in ("utf-16", "utf-8-sig"):  # PowerShell's ">" and Notepad
            (self.root / "requirements.txt").write_bytes("loguru==0.7\r\n".encode(encoding))
            self.assertEqual(used_in(app, self.root), ["loguru", "Python"], encoding)

    def test_the_projects_own_module_is_not_a_library(self):
        self.write("redis.py", "x = 1\n")
        self.assertEqual(used_in(self.write("app.py", "import redis\n"), self.root), ["Python"])

    def test_a_page_with_everything_in_it(self):
        # It was only "HTML", so a game of 500 lines of JavaScript got questions about tags.
        page = self.write("game.html", '<style>\nbody { margin: 0 }</style>\n'
                          '<script src="https://cdnjs.cloudflare.com/x/three.min.js"></script>\n'
                          '<script>\nconst scene = new THREE.Scene()\n</script>')
        self.assertEqual(used_in(page, self.root), ["Three.js", "JavaScript", "CSS", "HTML"])
        page = self.write("map.html", '<script type="importmap">{"imports": {}}</script>'
                          '<script type="module">import * as T from "three"</script>')
        self.assertEqual(used_in(page, self.root), ["Three.js", "JavaScript", "HTML"])
        page = self.write("plain.html", '<script src="app.js"></script><style></style>'
                          '<script type="application/ld+json">{"a": 1}</script><p>Hi</p>')
        self.assertEqual(used_in(page, self.root), ["HTML"])

    def test_one_technology_has_one_name(self):
        self.write("package.json", json.dumps({"devDependencies": {"tailwindcss": "4",
                                                                   "typescript": "5"}}))
        config = self.write("tailwind.config.ts", 'import type { Config } from "tailwindcss"\n'
                            'import ts from "typescript"\n')
        self.assertEqual(used_in(config, self.root), ["Tailwind CSS", "TypeScript"])

    def test_react_and_next_without_an_import(self):
        # Such a component was only "JavaScript", so there was no question about React.
        card = "export default function Card({ t }) {\n  return (\n    <div>{t}</div>\n  )\n}\n"
        self.assertEqual(used_in(self.write("Card.jsx", card), self.root), ["JavaScript"])
        self.write("package.json", json.dumps({"dependencies": {"react": "19", "next": "16"}}))
        self.assertEqual(used_in(self.write("Card.jsx", card), self.root), ["React", "JavaScript"])
        self.assertEqual(used_in(self.write("src/app/page.tsx", card), self.root),
                         ["React", "Next.js", "TypeScript"])
        route = self.write("app/api/users/route.ts", "export async function GET() {}\n")
        self.assertEqual(used_in(route, self.root), ["Next.js", "TypeScript"])
        self.assertEqual(used_in(self.write("pages/about.jsx", card), self.root),
                         ["React", "Next.js", "JavaScript"])
        # a template string and a comparison are not tags
        plain = self.write("lib/page.tsx", "const a = (b < c) ? `<p></p>` : f<string>(1 / 2)\n")
        self.assertEqual(used_in(plain, self.root), ["TypeScript"])

    def test_a_strange_page_takes_no_time(self):
        for text in ("function setup() {" * 9000, "$(" * 99000, "<script " * 30000,
                     "<style>" * 30000,
                     "<script>" + " " * 200000, "$(" + "a" * 200000):
            page, start = self.write("a.html", text), time.perf_counter()
            used_in(page, self.root)
            self.assertLess(time.perf_counter() - start, 3, text[:20])

    def test_a_script_that_uses_a_library_from_the_page(self):
        app = self.write("app.js", 'new Chart(ctx, {})\n$("#go").on("click", go)\n')
        self.assertEqual(used_in(app, self.root), ["Chart.js", "jQuery", "JavaScript"])
        app = self.write("own.js", 'const $ = s => document.querySelector(s)\n'
                         '$("#go").addEventListener("click", go)\n$("#go").textContent = 1\n'
                         'new ChartBox()\nmyd3.x()\ncreateCanvas(1, 2)\n')
        self.assertEqual(used_in(app, self.root), ["JavaScript"])

    def test_scripts_with_a_package_json_above_them(self):
        self.write("web/package.json", json.dumps({"dependencies": {
            "react": "19", "dayjs": "1", "nanoid": "5", "tailwindcss": "4"}}))
        app = self.write("web/src/App.tsx", 'import { useState } from "react"\n'
                         "import fs from 'node:fs'\nimport { nanoid } from 'nanoid'\n"
                         "import dayjs from 'dayjs'\n"
                         'import Card from "./Card"\nconst a = <div className="p-2" />\n')
        self.assertEqual(used_in(app, self.root),
                         ["React", "Node.js", "dayjs", "Tailwind CSS", "TypeScript"])
        random.seed(1)
        picked = [pick(["React", "dayjs"]) for _ in range(400)]
        self.assertGreater(picked.count("React"), 2 * picked.count("dayjs"))  # maybe a tiny helper

    def test_tailwind_is_named_only_where_it_is_installed(self):
        self.write("web/package.json", json.dumps({"dependencies": {"react": "19"}}))
        app = self.write("web/App.jsx", 'import { useState } from "react"\n'
                         'const a = <div className="card" />\n')
        self.assertNotIn("Tailwind CSS", used_in(app, self.root))

    def test_a_broken_package_json_is_no_problem(self):
        self.write("package.json", "{oops")
        app = self.write("a.js", "const e = require('express')\n")
        self.assertEqual(used_in(app, self.root), ["Express", "JavaScript"])

    def test_other_languages(self):
        self.assertEqual(used_in(self.write("main.go", 'import "net/http"\n'), self.root),
                         ["net/http", "Go"])
        self.assertEqual(used_in(self.write("main.dart", "import 'package:flutter/a.dart';\n"),
                                 self.root), ["Flutter", "Dart"])

    def test_git_and_docker_come_from_the_project(self):
        app = self.write("api/main.py", "import flask\n")
        self.assertEqual(used_in(app, self.root), ["Flask", "Python"])
        (self.root / ".git").mkdir()
        self.write("api/Dockerfile", "FROM python\n")
        self.assertEqual(used_in(app, self.root), ["Flask", "Git", "Docker", "Python"])
        other = self.write("web/a.css", "a {}\n")
        self.assertEqual(used_in(other, self.root), ["Git", "CSS"])
        self.assertEqual(used_in(self.write("notes.txt", "x"), self.root), [])  # not code

    def test_what_the_project_is_started_with(self):
        page = self.write("web/src/App.ts", "export const a = 1\n")
        self.write("web/vite.config.ts", "export default {}\n")
        self.write("k8s/app.yaml", "kind: Deployment\n")
        self.write("other/CMakeLists.txt", "project(x)\n")  # not of this file
        self.assertEqual(used_in(page, self.root), ["Vite", "Kubernetes", "TypeScript"])

    def test_programs_a_script_runs(self):
        script = self.write("scan.sh", """#!/bin/bash
# sqlmap is not started here
echo "yara rules"
sudo nmap -sV "$1" | tee out.txt
if true; then /usr/bin/ffmpeg -i a.mp4 b.webm; fi
hosts=$(tshark -r a.pcap)
my-terraform plan && terraformer x
""")
        self.assertEqual(used_in(script, self.root), ["nmap", "FFmpeg", "Wireshark", "Shell"])

    def test_programs_started_from_other_languages(self):
        for name, text, found in (
                ("a.py", 'subprocess.run(["ffmpeg", "-i", name])', ["FFmpeg", "Python"]),
                ("a.go", 'exec.Command("nmap", "-sV", host)', ["nmap", "Go"]),
                ("a.js", "exec(`kubectl --context x get pods`)", ["Kubernetes", "JavaScript"]),
                ("b.py", 'print("ffmpeg is slow"); mysql = "mysql"', ["Python"])):
            with self.subTest(name):
                self.assertEqual(used_in(self.write(name, text), self.root), found)

    def test_technologies_named_by_the_code_itself(self):
        for name, text, found in (
                ("a.ino", "void setup() {}\nvoid loop() {}", ["Arduino", "C++"]),
                ("a.cpp", "#include <opencv2/core.hpp>\n", ["OpenCV", "C++"]),
                ("bg.js", "chrome.tabs.query({})", ["Chrome extensions", "JavaScript"]),
                ("s3.ts", 'import { S3Client } from "@aws-sdk/client-s3"', ["AWS", "TypeScript"]),
                ("main.rs", "tauri::Builder::default()", ["Tauri", "Rust"]),
                ("Token.sol", "contract Token {}", ["Solidity"])):
            with self.subTest(name):
                self.assertEqual(used_in(self.write(name, text), self.root), found)

    def test_a_terraform_file_counts_but_is_never_sent(self):
        net = self.write("infra/net.tf", 'variable "password" { default = "HIDDEN" }')
        self.assertEqual(used_in(net, self.root), ["Terraform"])
        self.assertFalse(is_safe_code(net, self.root))
        self.assertTrue(is_safe_code(net, self.root, is_setup))
        with Storage(self.root / "p.db") as db:
            code = quiz.next_material(db, quiz.Material(self.root, [net], {}, ""))[1]
        self.assertEqual(code, "")

    def test_many_subjects_do_not_crowd_out_the_code(self):
        names = [*technologies.SUBJECTS, "React", "TypeScript"]
        with patch("random.choices", return_value=["React"]) as choices:
            pick(names)
        weights = dict(zip(names, choices.call_args[0][1]))
        self.assertLessEqual(sum(weights[n] for n in technologies.SUBJECTS), 2.01)
        self.assertEqual((weights["React"], weights["TypeScript"]), (3, 1))

    def notebook(self, name, cells, language="python"):
        return self.write(name, json.dumps({
            "cells": cells, "metadata": {"language_info": {"name": language}}, "nbformat": 4}))

    def test_a_notebook_is_read_as_its_code_without_notes_and_results(self):
        book = self.notebook("study.ipynb", [
            {"cell_type": "markdown", "source": ["Patients of Dr. Brown"]},
            {"cell_type": "code", "source": ["import pandas as pd\n", "df = pd.read_csv('a.csv')"],
             "outputs": [{"text": ["Alice 1980"]}]},
            {"cell_type": "code", "source": "df.head()", "outputs": []}])
        self.assertEqual(read_text(book),
                         "import pandas as pd\ndf = pd.read_csv('a.csv')\n\ndf.head()")
        self.assertEqual(used_in(book, self.root), ["pandas", "Jupyter", "Python"])
        self.assertTrue(is_safe_code(book, self.root))
        for number, bad in enumerate(("", "{", "[]", '{"cells": 1, "metadata": {}}',
                                      '{"cells": [{"cell_type": "code"}], "metadata": {}}',
                                      '{"cells": [], "metadata": []}')):
            broken = self.write(f"{number}.ipynb", bad)
            self.assertEqual(read_text(broken), "", bad)
            self.assertFalse(is_safe_code(broken, self.root), bad)
        code = [{"cell_type": "code", "source": "library(dplyr)"}]
        self.assertFalse(is_safe_code(self.notebook("r.ipynb", code, "R"), self.root))
        self.assertTrue(is_safe_code(self.notebook("p.ipynb", code, "Python"), self.root))

    def test_a_project_of_containers_only_gets_questions_on_docker_and_its_files_are_not_sent(self):
        from projectale import __main__ as cli
        from projectale.models import Message, Session
        compose = self.write("compose.yaml", "services:\n  db:\n    image: postgres\n")
        edits = [Message("user", "text", "add a database"),
                 Message("assistant", "tool_use", str(compose), tool_name="Write")]
        session = Session(id="s", source="claude_code", project=str(self.root), messages=edits)
        with patch.object(cli, "read_sessions", return_value=[session]), \
                Storage(self.root / "db") as db, \
                patch("projectale.exercises.pick_architecture", return_value=True):
            material = cli.material_of(str(self.root))
            name, code, details = quiz.next_material(db, material)
            self.assertEqual((name, code, details["technology"]), ("compose.yaml", "", "Docker"))
            self.assertNotIn("postgres", str(details))
            sent = []

            def ask(prompt, *args, **kwargs):
                sent.append(prompt)
                return REPLY
            try:
                quiz.make_choice(db, material, "sonnet", ask)[1]()
            except Exception as error:  # the made-up reply is not a batch
                self.assertNotIsInstance(error, quiz.NoMaterial)
            self.assertTrue(sent)
            self.assertNotIn("postgres", str(sent))
            self.write("app.py", "import flask\n")
            edits.append(Message("assistant", "tool_use", str(self.root / "app.py"),
                                 tool_name="Write"))
            files = cli.material_of(str(self.root)).files
            self.assertEqual([f.name for f in files], ["app.py"])  # code goes first

    def test_a_header_is_of_the_language_it_is_written_in(self):
        for code, language in (
                ("#include <stdio.h>\nstruct user { int id; };\nint load(void);\n", "C"),
                ("/* one\n   class of values, using the public: api */\nint a;\n", "C"),
                ("#include <vector>\nint load();\n", "C++"),
                ("class Shop : public Base {\n};\n", "C++"),
                ("namespace shop {\nint load();\n}\n", "C++"),
                ("template <typename T>\nT most(T a, T b);\n", "C++")):
            with self.subTest(code):
                self.assertEqual(used_in(self.write("a.h", code), self.root), [language])

    def test_questions_do_not_run_out_with_nothing_but_docker(self):
        from projectale import review
        from tests.test_profile import Model
        compose = self.write("compose.yaml", "services:\n")
        model = Model()
        with Storage(self.root / "data" / "db") as db:
            material = quiz.Material(self.root, [compose], {}, "hi")
            for _ in range(5):  # resting Docker made an empty request at the third one
                card = quiz.make_choice(db, material, "m", model)[1]()
                self.assertEqual(card["technology"], "Docker")
                review.record(db, self.root, card, card["correct"], sure=True)
        self.assertLess(len(model.prompts), 5)

    def test_git_does_not_take_every_third_question(self):
        names = ["Git", "CSS"]
        self.assertEqual(rested(names, []), ["CSS"])  # the first one is about their own code
        self.assertEqual(rested(names, ["CSS"]), names)
        self.assertEqual(rested(names, ["Git", *["CSS"] * 5]), ["CSS"])
        self.assertEqual(rested(names, ["Git", *["CSS"] * 6]), names)

    def test_a_question_on_git_names_no_file(self):
        card = {"file": "a.css", "technology": "CSS"}
        self.assertEqual(quiz.place(card), "a.css")
        self.assertEqual(quiz.place({**card, "technology": "Git"}), "")
        self.assertEqual(quiz.place({"file": "a.css", "technology": ""}), "a.css")

    def test_the_question_on_the_screen_counts_as_asked(self):
        (self.root / ".git").mkdir()
        app = self.write("a.css", "a { color: red }\n" * 20)
        with Storage(self.root / "db" / "p.db") as db, \
                patch("projectale.technologies.pick", lambda names: names[0]):
            material = quiz.Material(self.root, [app], {}, "hi", given=["CSS"])
            self.assertEqual(quiz.next_material(db, material)[2]["technology"], "Git")
            material.given.append("Git")
            self.assertEqual(quiz.next_material(db, material)[2]["technology"], "CSS")

    def test_pick(self):
        self.assertEqual(pick([]), "")
        self.assertEqual(pick(["Go"]), "Go")

    def test_difficulty_moves_by_the_answers(self):
        def after(*verdicts):
            return difficulties([("React", v) for v in verdicts])["React"]

        # Nothing wrong yet: every right answer goes up.
        self.assertEqual(after("good"), "medium")
        self.assertEqual(after("good", "good"), "hard")
        # Then two in a row.
        self.assertEqual(after("guessed", "good"), "easy")
        self.assertEqual(after("guessed", "good", "good"), "medium")
        self.assertEqual(after("guessed", "good", "guessed", "good"), "easy")  # not in a row
        self.assertEqual(after(*["good"] * 9), "hard")
        self.assertEqual(after(*["good"] * 4, "missed"), "medium")
        self.assertEqual(after(*["good"] * 4, "partial"), "hard")
        self.assertEqual(after("missed", "missed", "good", "good"), "medium")

    def test_each_technology_has_its_own_difficulty(self):
        self.assertEqual(difficulties([("Python", "good"), ("React", "missed"),
                                       ("Python", "good")]), {"Python": "hard", "React": "easy"})

    def test_the_prompt_names_the_technology_and_the_difficulty(self):
        prompts = []

        def ask(prompt, model):
            prompts.append(prompt)
            return REPLY

        card = ask_choice("a.tsx", "x", "hi", ask=ask, architecture=False, technology="React",
                          difficulty="hard")
        self.assertIn("Pick ONE concept of React", prompts[0])
        self.assertIn("Difficulty: hard.", prompts[0])
        self.assertNotIn("{technology}", prompts[0])
        self.assertEqual((card.technology, card.difficulty), ("React", "hard"))
        card = ask_choice("a.tsx", "x", "hi", ask=ask, architecture=True, technology="React")
        self.assertNotIn("React", prompts[1])
        self.assertEqual((card.technology, card.difficulty), ("", ""))

    def test_right_answers_make_the_next_question_harder(self):
        self.write("App.tsx", 'import { useState } from "react"\n' + "// line\n" * 40)
        with Storage(self.root / "db" / "p.db") as db, \
                patch("projectale.technologies.pick", lambda names: names[0]):
            material = quiz.Material(self.root, [self.root / "App.tsx"], {}, "hi")
            for number, level in enumerate(("easy", "medium")):
                details = quiz.next_material(db, material)[2]
                self.assertEqual((details["technology"], details["difficulty"]), ("React", level))
                review.record(db, self.root, {
                    "file": "App.tsx", "question": f"q{number}", "options": ["a", "b", "c", "d"],
                    "correct": 0, "explanation": "e", "quote": "", "concept": "useState",
                    "area": "Frontend", "technology": "React", "difficulty": "easy"}, 0, sure=True)
            self.assertEqual(quiz.next_material(db, material)[2]["difficulty"], "hard")

    def test_a_missed_question_comes_back_with_its_label(self):
        self.write("App.tsx", "x\n")
        with Storage(self.root / "db" / "p.db") as db:
            card = {"file": "App.tsx", "question": "q", "options": ["a", "b", "c"], "correct": 0,
                    "explanation": "e", "quote": "", "concept": "useState", "area": "Frontend",
                    "technology": "React", "difficulty": "medium"}
            review.record(db, self.root, card, 1, sure=True)
            stored = json.loads(db.due_reviews(str(self.root), "9999")[0])
            self.assertEqual((stored["technology"], stored["difficulty"]), ("React", "medium"))


if __name__ == "__main__":
    unittest.main()

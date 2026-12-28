import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from projectale.dashboard import exercise_section
from projectale.exercises import (
    ARCHITECTURE,
    BATCH_PROMPT,
    INTERVIEW_RULE,
    MAX_CODE,
    OPTIONS_RULE,
    TASK_RULE,
    Exercise,
    ask_batch,
    ask_choice,
    ask_question,
    check_answer,
    check_question,
    choice_prompt,
    edited_files,
    find_links,
    find_quote,
    pick_architecture,
    pick_file,
    project_context,
    question_prompt,
    read_code,
)
from projectale.llm import LLMError
from projectale.models import Message, Session
from projectale.storage import Storage


class ExercisesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name).resolve()
        self.root = self.base / "project"
        self.root.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, path, text="x = 1"):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def session(self, *paths):
        return Session("s", "claude_code", str(self.root),
                       messages=[Message("assistant", "tool_use", str(p), tool_name="Write")
                                 for p in paths])

    def test_a_file_that_disappears_does_not_break_the_question(self):
        a = self.write(self.root / "a.py", "import b\n")
        gone = self.root / "b.py"
        links = find_links([a, gone])
        self.assertEqual(links[a], [gone])
        self.assertIn("a.py uses: b.py", project_context(a, links, self.root))

    def test_only_real_quotes_are_shown(self):
        code = "def f():\n    if x:\n        return 1\n"
        self.assertEqual(find_quote("if x:\nreturn 1", code), "if x:\n    return 1")
        for fake in ("return 2", "", "\n", None, ["x"]):
            self.assertEqual(find_quote(fake, code), "")

    def test_links_and_context(self):
        app = self.write(self.root / "app.py", "from pkg import store\nprint('config')")
        store = self.write(self.root / "store.py", "def save(x):\n    password = 'qwerty123456'")
        config = self.write(self.root / "config.py")
        page = self.write(self.root / "page.py", 'STYLE = Path(__file__).with_name("page.css")')
        style = self.write(self.root / "page.css", "a {}")
        links = find_links([app, store, config, page, style])
        self.assertEqual(links[app], [store])  # "config" in a string is not an import
        self.assertEqual(links[page], [style])
        context = project_context(app, links, self.root)
        self.assertIn("app.py uses: store.py", context)
        self.assertIn("def save(x):", context)
        self.assertNotIn("qwerty", context)
        # docs/privacy.md promises only declarations from connected files, never their code
        context = project_context(page, links, self.root)
        self.assertIn("page.py uses: page.css", context)
        self.assertNotIn("a {}", context)

    def test_only_safe_code_files_inside_the_project(self):
        good = self.write(self.root / "app.py")
        newer = self.write(self.root / "web.js")
        others = [self.write(self.base / "outside.py"), self.write(self.root / "secrets.py"),
                  self.write(self.root / ".env"), self.write(self.root / "notes.md"),
                  self.root / "deleted.py", self.root / ".." / "outside.py",
                  self.write(self.root / "config" / "secrets" / "prod.js")]
        files = edited_files([self.session(good, *others, newer, good)], str(self.root))
        self.assertEqual(files, [good, newer])

    def test_files_changed_by_a_shell_command_count_too(self):
        # The AI edited by a script in a shell command: no note in the log, only the file's time.
        import os
        import time
        noted, scripted = self.write(self.root / "app.py"), self.write(self.root / "streaks.py")
        mine = self.write(self.root / "mine.py")  # the person's own edit, between the AI's commands
        before = self.write(self.root / "old.py")
        others = [self.write(self.root / "node_modules" / "lib.js"),
                  self.write(self.root / ".venv" / "x.py"),
                  self.write(self.root / "secrets" / "keys.py"), self.write(self.root / "notes.md")]
        now = time.time()
        for path in [scripted, *others]:
            os.utime(path, (now - 300, now - 300))
        os.utime(noted, (now - 600, now - 600))
        os.utime(mine, (now - 450, now - 450))
        os.utime(before, (now - 7200, now - 7200))

        def stamp(ago):
            return time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(now - ago))
        session = self.session(noted)
        session.messages += [Message("assistant", "tool_use", "python3 - <<EOF", stamp(305),
                                     "Bash"),
                             Message("user", "tool_result", "ok", stamp(298))]
        session.started_at, session.ended_at = stamp(900), stamp(60)
        self.assertEqual(edited_files([session], str(self.root)), [noted, scripted])

    def test_shell_windows_are_merged_and_looked_up(self):
        from datetime import datetime, timedelta, timezone

        from projectale.exercises import _inside, _shell_windows
        t = datetime(2026, 12, 20, 10, tzinfo=timezone.utc)
        messages = []
        for minute in (0, 1, 100):
            messages += [Message("assistant", "tool_use", "x",
                                 (t + timedelta(minutes=minute)).isoformat(), "Bash"),
                         Message("user", "tool_result", "ok",
                                 (t + timedelta(minutes=minute, seconds=20)).isoformat())]
        windows = _shell_windows([Session("s", "claude_code", "/p", messages=messages)])
        self.assertEqual(len(windows), 2)  # the first two commands overlap
        for minute, inside in ((0, True), (1.5, True), (50, False), (100.5, True), (102, False),
                               (-1, False)):
            self.assertEqual(_inside(t + timedelta(minutes=minute), windows), inside, minute)
        # A long script: another tool ran alongside and
        # finished first; the window lasts to its own result.
        parallel = [Message("assistant", "tool_use", "python3 long.py", t.isoformat(), "Bash",
                            "b1"),
                    Message("assistant", "tool_use", "a.py", (t + timedelta(seconds=1)).isoformat(),
                            "Read", "r1"),
                    Message("user", "tool_result", "x", (t + timedelta(seconds=2)).isoformat(),
                            tool_id="r1"),
                    Message("user", "tool_result", "ok", (t + timedelta(minutes=5)).isoformat(),
                            tool_id="b1")]
        long_run = _shell_windows([Session("s", "claude_code", "/p", messages=parallel)])
        self.assertTrue(_inside(t + timedelta(minutes=4), long_run))
        # On Windows the shell tool is PowerShell.
        windows_run = [Message("assistant", "tool_use", "python edit.py", t.isoformat(),
                               "PowerShell", "p1"),
                       Message("user", "tool_result", "ok", (t + timedelta(seconds=20)).isoformat(),
                               tool_id="p1")]
        self.assertTrue(_inside(t + timedelta(seconds=10), _shell_windows(
            [Session("s", "claude_code", "/p", messages=windows_run)])))
        elsewhere = timezone(timedelta(hours=-8))
        self.assertTrue(_inside((t + timedelta(minutes=100, seconds=5)).astimezone(elsewhere),
                                windows))

    def test_odd_stamps_and_caps_on_the_walk(self):
        import os
        import time
        from datetime import datetime, timedelta, timezone

        from projectale import exercises
        from projectale.exercises import _inside, _shell_windows
        t = datetime(2026, 12, 20, 10, tzinfo=timezone.utc)
        messages = [Message("assistant", "tool_use", "x", "not a time", "Bash", "a"),  # skipped
                    Message("assistant", "tool_use", "x", t.isoformat(), "Bash", "b"),
                    Message("user", "tool_result", "ok", (t + timedelta(hours=5)).isoformat(),
                            tool_id="b")]
        windows = _shell_windows([Session("s", "claude_code", "/p", messages=messages)])
        # A result hours later is a stamp gone wrong: only the call's moment
        self.assertEqual(len(windows), 1)
        self.assertFalse(_inside(t + timedelta(hours=2), windows))
        now = time.time()
        for i in range(5):
            os.utime(self.write(self.root / f"m{i}.py"), (now, now))
        stamp = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(now))
        session = Session("s", "claude_code", str(self.root),
                          messages=[Message("assistant", "tool_use", "x", stamp, "Bash")])
        for cap in ("MAX_SCAN", "MAX_LISTED"):
            with mock.patch.object(exercises, cap, 2):
                self.assertLessEqual(len(edited_files([session], str(self.root))), 2, cap)

    def test_a_link_cannot_lead_to_secrets_or_out_of_the_project(self):
        import os
        import time
        outside = self.write(self.base / "elsewhere.py")
        secret = self.write(self.root / "secrets" / "prod.py")
        for target, name in ((outside, "link.py"), (secret, "settings.py")):
            (self.root / name).symlink_to(target)
        now = time.time()
        for path in (outside, secret):
            os.utime(path, (now - 300, now - 300))
        stamp = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(now - 300))
        session = Session("s", "claude_code", str(self.root),
                          messages=[Message("assistant", "tool_use", "sed -i x", stamp, "Bash")])
        self.assertEqual(edited_files([session], str(self.root)), [])

    def test_an_installed_library_is_not_the_code_of_the_project(self):
        own = self.write(self.root / "app.py")
        library = [self.write(self.root / folder / "lib.py")
                   for folder in ("node_modules/x", ".venv/lib/site-packages/x")]
        session = Session("s", "claude_code", str(self.root), messages=[
            Message("assistant", "tool_use", str(path), tool_name="Edit")
            for path in (own, *library)])
        self.assertEqual(edited_files([session], str(self.root)), [own])

    def test_a_flood_of_changed_files_is_cut_to_the_newest(self):
        # The AI cloned a repo into the project: thousands
        # of fresh files, and linking them is quadratic.
        from projectale.exercises import MAX_FILES
        paths = [self.write(self.root / "src" / f"m{i}.py") for i in range(MAX_FILES + 30)]
        files = edited_files([self.session(*paths)], str(self.root))
        self.assertEqual(files, list(reversed(paths))[:MAX_FILES])

    def test_a_failed_edit_with_an_impossible_name_does_not_stop_the_questions(self):
        good = self.write(self.root / "app.py")
        names = [self.root / ("a" * 300 + ".py"), "a\0b.py", good]
        self.assertEqual(edited_files([self.session(*names)], str(self.root)), [good])

    def test_a_huge_file_is_not_asked_about(self):
        from projectale.exercises import MAX_FILE_BYTES
        big = self.write(self.root / "bundle.js", "x" * (MAX_FILE_BYTES + 1))
        small = self.write(self.root / "app.js")
        self.assertEqual(edited_files([self.session(big, small)], str(self.root)), [small])

    def test_prefers_files_not_asked_yet(self):
        a, b = self.write(self.root / "a.py"), self.write(self.root / "b.py")
        self.assertEqual(pick_file([a, b], {"a.py"}, self.root), b)
        self.assertEqual(pick_file([a], {"a.py"}, self.root), a)

    def test_tests_are_asked_about_last(self):
        real, *tests = [self.write(self.root / name, "y = 2\n" * 50)
                        for name in ("a.py", "test_a.py", "b.test.ts", "c.spec.ts")]
        self.assertEqual({pick_file([*tests, real], set(), self.root) for _ in range(20)}, {real})
        for test in tests:
            self.assertEqual(pick_file([test, real], {"a.py"}, self.root), test)

    def test_the_context_shows_the_files_that_use_this_one_and_no_others(self):
        a, b, c = [self.write(self.root / f"{name}.py", f"def in_{name}(): pass\n")
                   for name in "abc"]
        shown = project_context(a, {a: [], b: [a], c: []}, self.root)
        self.assertIn("in_b", shown)
        self.assertNotIn("in_c", shown)

    def test_a_nearly_empty_file_is_asked_about_only_when_there_is_no_other(self):
        real = self.write(self.root / "a.py", "y = 2\n" * 50)
        empty = self.write(self.root / "__init__.py", "")
        self.assertEqual({pick_file([empty, real], {"a.py"}, self.root) for _ in range(20)}, {real})
        self.assertEqual(pick_file([empty], set(), self.root), empty)

    def test_a_batch_names_the_known_concepts_without_the_architecture(self):
        seen = []

        def fake(prompt, **rest):
            seen.append(prompt)
            return '{"questions": []}'
        with self.assertRaises(LLMError):  # no questions in the answer
            ask_batch([("Python", "easy")], {}, "hi", ask=fake, known=["closures", ARCHITECTURE])
        known = seen[0].split("<known_concepts>\n")[-1].split("\n</known_concepts>")[0]
        self.assertEqual(known, "closures")

    def test_code_is_redacted_and_limited(self):
        path = self.write(self.root / "a.py", "TOKEN = 'abcdef123456'\n" + "y = 2\n" * 10)
        self.assertNotIn("abcdef123456", read_code(path))
        self.write(path, "line\n" * 5000)
        self.assertEqual(len(read_code(path)), MAX_CODE)

    def test_a_long_file_is_read_around_the_quoted_lines(self):
        # A doubted question about the code was checked against a random part of the file.
        for count in (1200, 9000):  # redacted whole, and only the window
            path = self.write(self.root / "a.py", "".join(f"x{n} = {n}\n" for n in range(count)))
            for line in (0, count // 2, count - 2):
                quote = f"x{line} = {line}\nx{line + 1} = {line + 1}"
                code = read_code(path, quote)
                self.assertIn(quote, code)
                self.assertLessEqual(len(code), MAX_CODE)
                self.assertGreater(len(code), MAX_CODE - 100)
            self.assertEqual(len(read_code(path, "not there")), MAX_CODE)
        # A page break ends a line too, for Python but not for the window.
        self.write(path, "".join(f"x{n} = {n}\n" + "\x0c" * (n % 9 == 0) for n in range(3000)))
        self.assertIn("x2000 = 2000", read_code(path, "x2000 = 2000"))

    def test_a_secret_in_a_utf16_file_is_hidden(self):
        # PowerShell's "> app.py" writes UTF-16, with a mark at the start; some tools leave it out
        path, other = self.root / "a.py", self.write(self.root / "b.py", "import a")
        for encoding in ("utf-16", "utf-16-le"):
            path.write_bytes("def f(password='hunter22222'): pass\r\n".encode(encoding))
            shown = read_code(path) + project_context(other, {other: [path]}, self.root)
            self.assertIn("def f(", shown)
            self.assertNotIn("hunter22222", shown.replace("\0", ""))

    def test_a_big_file_shows_a_redacted_window(self):
        import random

        from projectale.redact import MARGIN
        path = self.write(self.root / "big.py",
                          "x = 1\npassword = 'hunter22222'\n" * (MAX_CODE + MARGIN))
        for seed in range(300):  # every start, the last ones too
            random.seed(seed)
            window = read_code(path)
            self.assertEqual(len(window), MAX_CODE)
            self.assertNotIn("hunter2222", window)
        key = ("-----BEGIN RSA PRIVATE KEY-----\n" + "QUJD\n" * 4000
               + "-----END RSA PRIVATE KEY-----\n")
        self.write(path, "x = 1\n" * 2000 + key + "y = 2\n" * 2000)
        for _ in range(20):
            # A window never starts inside the key unredacted
            self.assertNotIn("QUJD", read_code(path))

    def test_a_window_never_ends_or_starts_on_half_a_secret(self):
        import random
        # Many long keys shrink a lot when hidden: the cut must still be past a redacted margin.
        keys = "".join(f'K{i} = "sk-ant-' + "A" * 93 + f'{i:03d}"\n' for i in range(400))
        path = self.write(self.root / "keys.py", keys)
        for seed in range(200):
            random.seed(seed)
            self.assertNotIn("sk-ant-A", read_code(path), seed)
        # A key name on one line makes the next line a secret: a window starting there still knows.
        lines = []
        for i in range(1500):
            lines += [f"password{i}:", f'    "hunter2-very-secret-{i}"']
        self.write(path, "\n".join(lines))
        for seed in range(300):
            random.seed(seed)
            self.assertNotIn("hunter2-very", read_code(path), seed)

    def test_question_and_verdict_are_checked(self):
        def answers(reply):
            return lambda prompt, model: reply
        self.assertEqual(ask_question("a.py", "x", "hi", ask=answers('{"question": "Why?"}'),
                                      architecture=False),
                         ("Why?", "", ""))
        reply = json.dumps({"question": "Why?", "concept": " async/await ", "area": "Python"})
        self.assertEqual(ask_question("a.py", "x", "hi", ask=answers(reply), architecture=False),
                         ("Why?", "async/await", "Python"))
        reply = json.dumps({"verdict": "partial", "feedback": "Almost."})
        self.assertEqual(check_answer("q", "x", "a", ask=answers(reply)), ("partial", "Almost."))
        for bad in ("nope", '{"verdict": "great", "feedback": "f"}',
                    '{"verdict": "good", "feedback": ""}'):
            with self.assertRaises(LLMError):
                check_answer("q", "x", "a", ask=answers(bad))

    def test_choice_keeps_the_right_option_after_shuffling(self):
        def answers(options):
            reply = json.dumps({"question": "Q?", "options": options, "explanation": "Because."})
            return lambda prompt, model: reply
        for _ in range(10):
            choice = ask_choice("a.py", "x", "hi", ask=answers(["right", "no", "nope", "never"]))
            self.assertEqual(choice.options[choice.correct], "right")
        for bad in (["a", "b", "c"], ["a", "a", "b", "c"], "abcd", ["a", "b", "c", ""]):
            with self.assertRaises(LLMError):
                ask_choice("a.py", "x", "hi", ask=answers(bad))

    def test_concept_questions_by_default_architecture_now_and_then(self):
        prompts = []

        def ask(prompt, model):
            prompts.append(prompt)
            return json.dumps({"question": "Q?", "options": ["a", "b", "c", "d"],
                               "explanation": "E.",
                               "concept": "SQL JOIN", "area": "Databases"})
        choice = ask_choice("a.py", "x", "hi", ask=ask,
                            context="<project_map>\nmap\n</project_map>",
                            known=["CORS", "SQL JOIN"], architecture=False)
        self.assertEqual((choice.concept, choice.area), ("SQL JOIN", "Databases"))
        self.assertIn("general knowledge", prompts[-1])
        self.assertIn("<known_concepts>\nCORS\nSQL JOIN\n</known_concepts>", prompts[-1])
        self.assertNotIn("<project_map>", prompts[-1])  # a concept needs only the code
        self.assertIn('"options"', prompts[-1])
        ask_choice("a.py", "x", "hi", ask=ask, context="<project_map>\nmap\n</project_map>",
                   architecture=True)
        self.assertIn("<project_map>", prompts[-1])
        self.assertIn(ARCHITECTURE, prompts[-1])
        with mock.patch("projectale.exercises.random.random", return_value=0.1):
            self.assertTrue(pick_architecture())
        with mock.patch("projectale.exercises.random.random", return_value=0.5):
            self.assertFalse(pick_architecture())
        self.assertNotIn('"options"', question_prompt(False) + question_prompt(True))

    def test_russian_is_named_only_to_those_who_write_it(self):
        # Naming Russian to everyone made a question come
        # in Russian now and then in an English project.
        prompts = []

        def ask(prompt, model):
            prompts.append(prompt)
            return json.dumps({"question": "Q?", "options": ["a", "b", "c", "d"],
                               "explanation": "E.",
                               "verdict": "good", "feedback": "f"})
        for samples, russian in (("add an export command", False),
                                 ("добавь экспорт в habits.py", True)):
            ask_choice("a.py", "x", samples, ask=ask, architecture=False)
            ask_question("a.py", "x", samples, ask=ask, architecture=True)
            check_answer("Почему?" if russian else "Why?", "x", "answer", ask=ask)
            for prompt in prompts[-3:]:
                self.assertEqual("«ты»" in prompt, russian, prompt[-300:])
                self.assertEqual("Russian" in prompt, russian)
                # the person's gender is unknown: «ты написал» guessed it
                self.assertEqual("gender" in prompt, russian)

    def test_a_missing_concept_is_left_empty(self):
        for extra in ({}, {"concept": 5, "area": "Python"}, {"concept": " ", "area": "Python"}):
            reply = json.dumps({"question": "Q?", "options": ["a", "b", "c", "d"],
                                "explanation": "E.",
                                **extra})
            choice = ask_choice("a.py", "x", "hi", ask=lambda prompt, model: reply,
                                architecture=False)
            self.assertEqual((choice.concept, choice.area), ("", ""))
        choice = ask_choice("a.py", "x", "hi", ask=lambda prompt, model: reply, architecture=True)
        self.assertEqual((choice.concept, choice.area), (ARCHITECTURE, "Architecture"))

    def test_an_architecture_question_always_has_the_architecture_concept(self):
        # The prompt says "always"; a model that names
        # something else must not scatter them in the graph.
        for extra in ({"concept": "Data flow", "area": "Python"},
                      {"concept": "project architecture", "area": ""}):
            reply = json.dumps({"question": "Q?", "options": ["a", "b", "c", "d"],
                                "explanation": "E.",
                                **extra})
            choice = ask_choice("a.py", "x", "hi", ask=lambda prompt, model: reply,
                                architecture=True)
            self.assertEqual((choice.concept, choice.area), (ARCHITECTURE, "Architecture"))
            self.assertEqual(ask_question("a.py", "x", "hi", ask=lambda prompt, model: reply,
                                          architecture=True)[1:], (ARCHITECTURE, "Architecture"))

    def test_the_area_is_one_of_the_fixed_areas(self):
        # Another spelling, or a translated name in a Russian session, must not make a second hub.
        for area, expected in (("databases", "Databases"), (" Web & HTTP ", "Web & HTTP"),
                               ("Базы данных", ""), ("DevOps", "")):
            reply = json.dumps({"question": "Q?", "options": ["a", "b", "c", "d"],
                                "explanation": "E.",
                                "concept": "SQL JOIN", "area": area})
            choice = ask_choice("a.py", "x", "hi", ask=lambda prompt, model: reply,
                                architecture=False)
            self.assertEqual((choice.concept, choice.area), ("SQL JOIN", expected))

    def test_a_known_concept_keeps_its_spelling(self):
        for name, expected in (("sql  join ", "SQL JOIN"), ("CORS", "CORS"),
                               ("async /\tawait", "async / await")):
            reply = json.dumps({"question": "Q?", "options": ["a", "b", "c", "d"],
                                "explanation": "E.",
                                "concept": name, "area": "Databases"})
            choice = ask_choice("a.py", "x", "hi", ask=lambda prompt, model: reply,
                                known=["SQL JOIN", "CORS"], architecture=False)
            self.assertEqual(choice.concept, expected)
            self.assertEqual(ask_question("a.py", "x", "hi", ask=lambda prompt, model: reply,
                                          known=["SQL JOIN", "CORS"], architecture=False)[1],
                             expected)

    def test_saved_and_shown_escaped(self):
        db = Storage(self.base / "test.db")
        done = Exercise("now", "p", "a.py", "<script>q</script>", "my answer", "good", "yes")
        db.save_exercise(done)
        self.assertEqual(db.list_exercises(), [done])
        html = exercise_section(db)
        db.close()
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("Understood 1 of 1", html)


if __name__ == "__main__":
    unittest.main()


class PromptRulesTest(unittest.TestCase):
    def test_technology_questions_test_understanding_with_convincing_wrong_options(self):
        for prompt in (BATCH_PROMPT, choice_prompt(False),
                       choice_prompt(False, technology="React")):
            self.assertIn(TASK_RULE, prompt)
            self.assertIn(OPTIONS_RULE, prompt)

    def test_a_made_up_example_is_called_one_in_both_languages(self):
        for words in ('"your app"', "Imagine a shop's page", "somebody else's"):
            self.assertIn(words, BATCH_PROMPT)

    def test_a_person_who_writes_english_gets_no_russian_in_the_request_or_the_question(self):
        # One Russian word in the rules was enough for a smaller model to ask an English person
        # in Russian.
        sent = []

        def ask(prompt, model):
            sent.append(prompt)
            return json.dumps({"questions": [
                {"line": n, "question": text, "options": ["a", "b", "c", "d"], "explanation": "E."}
                for n, text in enumerate(("Представь магазин. Что вернёт запрос?",
                                          "Imagine a shop. What does the query return?"), 1)]})
        wanted = [("SQL", "easy"), ("SQL", "easy")]
        english = ask_batch(wanted, "{}", "make a table of orders", ask=ask)
        self.assertEqual([c.question[:7] for c in english], ["Imagine"])
        self.assertNotRegex(sent[0], "[А-Яа-яЁё]")
        russian = ask_batch(wanted, "{}", "сделай таблицу заказов", ask=ask)
        self.assertEqual([c.question[:9] for c in russian], ["Представь"])
        self.assertIn("«Представь»", sent[1])
        # Few Russian words between names of files: the model may well answer in Russian.
        mixed = ask_batch(wanted, "{}", "почини Button.tsx onClick handler", ask=ask)
        self.assertEqual(len(mixed), 2)

    def test_some_medium_and_hard_questions_are_in_interview_style(self):
        sent = []

        def ask(prompt, model):
            sent.append(prompt)
            return ('{"question": "q", "concept": "c", "area": "Tools", "questions": [{"line": 1, '
                    '"question": "q", "options": ["a", "b", "c", "d"], "explanation": "e"}]}')

        for roll, expected in ((0.0, True), (0.99, False)):
            with mock.patch("projectale.exercises.random.random", lambda roll=roll: roll):
                ask_batch([("Go", "easy"), ("Go", "medium"), ("Go", "hard")], "{}", "hi", ask=ask)
                lines = sent[-1].split("<wanted>\n")[1]
                self.assertIn("1. Go, easy\n", lines)
                self.assertEqual(lines.count("interview"), 2 * expected)
                for level in ("easy", "hard"):
                    ask_question("a.go", "code", "hi", ask=ask, architecture=False,
                                 technology="Go", difficulty=level)
                    self.assertEqual(INTERVIEW_RULE in sent[-1], expected and level == "hard")

    def test_the_hint_and_the_simpler_words_are_kept_but_a_hint_that_tells_the_answer_is_not(self):
        def card(**extra):
            return {"line": 1, "question": "q",
                    "options": ["In a file", "In memory", "Nowhere", "In a cache"],
                    "explanation": "e", "concept": "c", "area": "Python", **extra}

        for extra, kept in (
                ({"hint": "What survives a restart?", "simple": "Like a diary."},
                 ("What survives a restart?", "Like a diary.")),
                ({"hint": "Is it in a file?", "simple": "Like a diary."}, ("", "Like a diary.")),
                ({"hint": None, "simple": 5}, ("", "")), ({}, ("", ""))):
            choice = ask_choice("a.py", "x = 1", "hi", architecture=False,
                                          ask=lambda *_, **__: json.dumps(card(**extra)))
            batch = ask_batch(
                [("Python", "easy")], "{}", "hi",
                ask=lambda *_, **__: json.dumps({"questions": [card(**extra)]}))
            for found in (choice, *batch):
                self.assertEqual((found.hint, found.simple), kept)

    def test_an_explanation_of_the_architecture_keeps_to_the_code(self):
        # Measured on 48 questions: 6 explanations with a false "if you change this" before, 1 after
        self.assertIn("provable from that code", choice_prompt(True))
        self.assertNotIn("provable from that code", choice_prompt(False, technology="CSS"))

    def test_architecture_questions_keep_their_form(self):
        self.assertNotIn(TASK_RULE, choice_prompt(True))
        self.assertIn(OPTIONS_RULE, choice_prompt(True))


class SmallFixesTest(unittest.TestCase):
    def test_verdict_in_another_case_is_accepted(self):
        from projectale.exercises import check_answer
        answer = '{"verdict": "Good", "feedback": "ok"}'
        self.assertEqual(check_answer("q", "code", "reply", ask=lambda p, model: answer),
                         ("good", "ok"))

    def test_concept_prompt_does_not_offer_the_architecture_name(self):
        from projectale.exercises import ARCHITECTURE, ask_choice
        prompts = []

        def fake(prompt, model):
            prompts.append(prompt)
            return ('{"question": "q?", "options": ["a", "b", "c", "d"], "explanation": "e", '
                    '"quote": "", "concept": "CORS", "area": "Web & HTTP"}')
        ask_choice("a.py", "x = 1", "hi", ask=fake, known=[ARCHITECTURE, "CORS"],
                   architecture=False)
        block = prompts[0].rsplit("<known_concepts>", 1)[1].split("</known_concepts>")[0]
        self.assertNotIn(ARCHITECTURE, block)
        self.assertIn("CORS", block)


class DoubtTest(unittest.TestCase):
    CARD = {"question": "Where is data saved?", "options": ["file", "memory", "nowhere", "cache"],
            "correct": 1, "explanation": "It stays in memory.", "technology": "Python"}

    def check(self, code="", **answer):
        self.prompts = []

        def ask(prompt, model):
            self.prompts.append(prompt)
            return json.dumps(answer)
        return check_question(self.CARD, 0, code, ask=ask)

    def test_the_model_sees_the_whole_question_and_what_was_picked(self):
        self.assertEqual(self.check(right=[2], verdict="Good", why="So."), (False, "So."))
        for part in ("Where is data saved?", "4. cache", "<marked_as_right>\nmemory",
                     "<person_picked>\nfile", "It stays in memory.", "<technology>\nPython"):
            self.assertIn(part, self.prompts[0])
        self.assertNotIn("<code>", self.prompts[0])
        self.assertEqual(self.check("x = 1", right=[1, 2], verdict="bad", why="Both."),
                         (True, "Both."))
        self.assertIn("<code>\nx = 1", self.prompts[0])

    def test_an_answer_that_decides_nothing_is_refused(self):
        for answer in ({"right": [1], "verdict": "good", "why": "w"},  # another option is right
                       {"right": [1, 2], "verdict": "good", "why": "w"},
                       {"verdict": "good", "why": "w"},
                       {"right": [2], "verdict": "maybe", "why": "w"},
                       {"right": [2], "verdict": "good"}):
            with self.subTest(answer), self.assertRaises(LLMError):
                self.check(**answer)


class AreaTest(unittest.TestCase):
    def test_a_concept_question_never_lands_in_architecture(self):
        from projectale.exercises import _concept
        self.assertEqual(_concept({"concept": "atomic writes", "area": "Architecture"}, False),
                         ("atomic writes", "Software design"))
        self.assertEqual(_concept({"concept": "x", "area": "Python"}, True),
                         ("Project architecture", "Architecture"))

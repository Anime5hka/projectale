import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from projectale import assumptions, config, i18n
from projectale.assumptions import assumed, bucket, is_nothing, items, kinds, unsaid
from projectale.dashboard import index_page, plan_sessions, techniques_page
from projectale.models import Finding, Message, Report, Session
from projectale.sessions import folder_sessions
from projectale.storage import Storage
from projectale.techniques import load_techniques

# Plan blocks as Claude wrote them in real sessions (a demo habit tracker).
EN_INLINE = """**How I understood it:** you want a new command in your habit tracker that lists every habit with its longest streak ever.

**I will:**
- read the project to see how commands and streaks work now
- add the command next to the existing ones, reusing any streak logic already there

**I'm assuming:** the streak is the all-time best run, not the current one. It counts consecutive days unless the code already defines streaks differently. Habits with no check-ins show 0, and existing commands and the data format stay untouched.

**I'll check:** by running the existing tests and trying the command on sample data with gaps, duplicates and an empty habit, without touching your real data."""  # noqa: E501

EN_BULLETS = """**How I understood it:** you want a new command in your habits app that saves all your habits to a file you can keep or open elsewhere.

**I will:**
- add an `export` command in the same style, next to the existing ones

**I'm assuming:**
- the format is CSV, so it opens in any spreadsheet
- it exports every habit with its full check-in history, if the app stores one
- your stored data and the existing commands stay untouched, with no new dependencies

I haven't opened the code yet, so names may change to match what's there.

**I'll check:** by running the command on test data."""  # noqa: E501

RU_INLINE = """**Понял так:** при удалении привычки должны удаляться и все её отметки.
**Сделаю:** найду код удаления; поправлю удаление; добавлю тест, если в проекте они есть.
**Предполагаю:** формат файла не меняю; отметки других привычек не трогаю; привычка без отметок показывается с нулём.
**Проверю:** на временном файле данных создам две привычки с отметками и удалю одну."""  # noqa: E501

RU_BULLETS = """**Понял так:** нужна команда `python3 habits.py export <путь>`.

**Сделаю** (всё в `habits.py`):
1. Разбор `export` в `main()`.

**Предполагаю:**
- формат CSV, чтобы файл открывался в Excel и Google Таблицах;
- выгружаются все привычки вместе с историей отметок, если она хранится;
- существующий файл без предупреждения не перезаписывается.

**Проверю:** запущу команду на тестовых данных."""


def plan(assuming: str, lang: str = "en") -> str:
    if lang == "ru":
        return (f"**Понял так:** цель.\n**Сделаю:** шаги.\n**Предполагаю:** {assuming}\n"
                "**Проверю:** тесты.")
    return (f"**How I understood it:** the goal.\n**I will:** steps.\n"
            f"**I'm assuming:** {assuming}\n**I'll check:** tests.")


def session(sid: str, project: str, *answers: str) -> Session:
    messages = [Message("user", "text", "add a command to the app")]
    messages += [Message("assistant", "text", text) for text in answers]
    return Session(sid, "claude_code", project, "2026-12-01", "2026-12-01", "App", messages)


class NotSaidTest(unittest.TestCase):
    def test_gaps_claude_asked_about_are_counted_too(self):
        for text in ("**Понял так:** нужно ускорить сайт.\n\n**Не сказано:**\n- Что тормозит.\n"
                     "- Как проверить, что стало быстрее.\n\nМожешь дописать это.",
                     "**How I understood it:** you want a faster site.\n\n**Not said:**\n"
                     "- What is slow.\n- Which test shows it is faster.\n\nYou can add these."):
            self.assertEqual(len(items(assumed(text))), 2, text)
            self.assertIn("check", kinds(text))


class ParseTest(unittest.TestCase):
    def test_inline_line_ends_at_the_next_label(self):
        self.assertEqual(assumed(RU_INLINE),
                         "формат файла не меняю; отметки других привычек не трогаю; "
                         "привычка без отметок показывается с нулём.")
        self.assertTrue(assumed(EN_INLINE).startswith("the streak is the all-time best run"))
        self.assertNotIn("I'll check", assumed(EN_INLINE))

    def test_a_list_ends_at_a_blank_line(self):
        self.assertEqual(items(assumed(EN_BULLETS)), [
            "the format is CSV, so it opens in any spreadsheet",
            "it exports every habit with its full check-in history, if the app stores one",
            "your stored data and the existing commands stay untouched, with no new dependencies"])
        self.assertEqual(len(items(assumed(RU_BULLETS))), 3)

    def test_sentences_and_semicolons_are_separate_assumptions(self):
        self.assertEqual(items(assumed(RU_INLINE)), [
            "формат файла не меняю", "отметки других привычек не трогаю",
            "привычка без отметок показывается с нулём"])
        self.assertEqual(len(items(assumed(EN_INLINE))), 3)

    def test_no_block_no_answer(self):
        self.assertIsNone(assumed("Done. I'm assuming: you will run the tests yourself."))
        self.assertIsNone(assumed("**I'm assuming:** a label without the rest of the block"))
        self.assertIsNone(
            kinds("**How I understood it:** a block without the line.\n**I will:** this."))

    def test_label_variants(self):
        self.assertEqual(assumed(plan("x").replace("I'm", "I’m")), "x")  # a typographic apostrophe
        self.assertEqual(assumed(plan("x").replace("assuming:**", "assuming**:")), "x")
        text = "**Понял так:** цель.\n**Предполагаю:**\n\n- формат CSV\n\n**Проверю:** тест"
        self.assertEqual(assumed(text), "- формат CSV")

    def test_nothing_assumed(self):
        for text in ("nothing, it is all said", "Nothing, it's all said.", "nothing",
                     "**Nothing.**", "ничего, всё сказано", "«ничего, всё сказано»",
                     "Ничего — всё сказано."):
            self.assertTrue(is_nothing(text), text)
            self.assertEqual(kinds(plan(text)), set(), text)
        for text in ("nothing else changes", "ничего не удаляю без подтверждения"):
            self.assertFalse(is_nothing(text), text)


class BucketTest(unittest.TestCase):
    def test_kinds_of_real_blocks(self):
        self.assertEqual(kinds(RU_INLINE), {"scope", "edge"})
        self.assertEqual(kinds(RU_BULLETS), {"format", "size", "edge"})
        self.assertEqual(kinds(EN_BULLETS), {"format", "size", "scope"})
        self.assertEqual(kinds(EN_INLINE), {"size", "other", "edge"})

    def test_rules_in_both_languages(self):
        cases = {
            "scope": ("the rest of the file stays as it is", "остальные команды не меняются",
                      "other habits are not touched", "the data format will not be changed",
                      "старые отметки сам не чищу, только скажу",
                      "no new dependencies", "меню не трогаю"),
            "format": ("the file will be JSON by default", "вывод в виде таблицы",
                       "named `export.csv`"),
            "size": ("it exports every habit", "only the last 30 days", "выгружаются все привычки",
                     "только за последний месяц"),
            "check": ("a unit test covers it", "проверка вручную"),
            "edge": ("an empty habit shows 0", "a missing file raises an error",
                     "при ошибке записи код 1", "существующий файл не перезаписывается",
                     "пустая привычка"),
            "other": ("a streak counts consecutive days", "синхронизация двусторонняя"),
        }
        for kind, texts in cases.items():
            for text in texts:
                self.assertEqual(bucket(text), kind, text)

    def test_untouched_format_is_scope_not_format(self):
        self.assertEqual(bucket("формат файла не меняю"), "scope")
        self.assertEqual(bucket("the data format stays untouched"), "scope")

    def test_every_kind_points_to_a_practice_and_has_a_name(self):
        ids = {x.id for x in load_techniques()}
        for kind, (technique, _) in assumptions.BUCKETS.items():
            self.assertIn(technique, ids, kind)
            self.assertIn("unsaid_" + kind, i18n.STRINGS)

    def test_counts_tasks_not_lines(self):
        two_scope = plan("the menu stays. Other commands stay untouched.")
        sessions = [session("a", "/p", EN_INLINE, two_scope, plan("nothing, it is all said")),
                    session("b", "/p", "Just an answer.", RU_INLINE)]
        blocks, counts = unsaid(sessions)
        self.assertEqual(blocks, 4)
        self.assertEqual(counts["scope"], 2)  # RU_INLINE and the second block, once each
        self.assertEqual(counts["edge"], 2)
        user_only = [Session("c", "claude_code", "/p",
                             messages=[Message("user", "text", EN_INLINE)])]
        self.assertEqual(unsaid(user_only), (0, {}))


def block(html: str) -> str:
    found = re.search(r"<section class='panel unsaid'>.*?</section>", html, re.S)
    return found.group(0) if found else ""


class ProgressBlockTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Storage(Path(self.tmp.name) / "test.db")

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def test_block_shows_counts_and_links_to_practices(self):
        logs = {"/app": [session("a", "/app", EN_INLINE, EN_BULLETS, RU_INLINE, RU_BULLETS)]}
        html = block(index_page(self.db, start="/app", read=lambda p: logs.get(p, [])))
        self.assertIn(i18n.t("unsaid_title"), html)
        self.assertIn("Plans read: 4.", html)
        first = f"<li><b class='number'>3</b> {i18n.t('unsaid_edge')}"
        self.assertEqual(html.find(first), html.index("<li>"))  # the most frequent first
        # "other" comes last
        self.assertLess(html.index(i18n.t("unsaid_format")), html.index(i18n.t("unsaid_other")))
        self.assertIn("href='/techniques#technique-limit-the-scope'", html)
        self.assertEqual(html.count("<li>"), 5)
        self.assertIn("id='technique-limit-the-scope'", techniques_page(self.db))

    def test_without_plan_mode_one_dim_line(self):
        html = index_page(self.db, start="/app", read=lambda p: [session("a", p, "No plan here.")])
        self.assertEqual(block(html), "")
        self.assertIn(f"<p class='muted unsaid-off'>{i18n.t('unsaid_off')}</p>", html)

    def test_only_nothing_assumed(self):
        html = block(index_page(self.db, start="/app",
                                read=lambda p: [session("a", p, plan("nothing, it is all said"))]))
        self.assertIn("Plans read: 1.", html)
        self.assertNotIn("<li>", html)

    def test_russian_block(self):
        with mock.patch.object(i18n, "LANG", "ru"):
            html = block(index_page(self.db, start="/app",
                                    read=lambda p: [session("a", p, RU_BULLETS)]))
        self.assertIn("Что ты обычно не проговариваешь", html)
        self.assertIn("Формат результата", html)
        self.assertIn("Планов: 1.", html)

    def test_projects_read_follow_the_page(self):
        self.db.save_session(
            Session("r", "claude_code", "/reviewed", "2026-12-01", "2026-12-01", "Old"))
        self.db.save_report(
            Report("r", "now", "m", [Finding("verification", 0, "p", "give-a-check", "a")]))
        self.db.allow("/allowed", "now")
        read = []
        every = [(s, self.db.get_latest_report(s.id)) for s in self.db.list_sessions()]
        plan_sessions(self.db, every, None, "/start", lambda p: read.append(p) or [])
        allowed = str(Path("/allowed"))  # with a backslash on Windows
        self.assertEqual(sorted(read), sorted([allowed, "/reviewed", "/start"]))
        read.clear()
        plan_sessions(self.db, every, "/reviewed", "/start", lambda p: read.append(p) or [])
        self.assertEqual(read, ["/reviewed"])

    def test_folder_sessions_reads_only_that_folders_logs(self):
        logs = Path(self.tmp.name) / "logs"
        for folder, cwd in (("-app", "/app"), ("-other", "/other")):
            (logs / folder).mkdir(parents=True)
            reply = {"content": [{"type": "text", "text": RU_INLINE}]}
            records = [{"type": "user", "cwd": cwd, "timestamp": "t",
                        "message": {"content": "add a command"}},
                       {"type": "assistant", "timestamp": "t", "message": reply}]
            (logs / folder / "s.jsonl").write_text("\n".join(map(json.dumps, records)),
                                                   encoding="utf-8")
        with mock.patch.object(config, "CLAUDE_LOGS_DIR", logs):
            found = folder_sessions("/app")
            self.assertEqual(folder_sessions("/missing"), [])  # never every log instead
        self.assertEqual([s.project for s in found], ["/app"])
        self.assertEqual(unsaid(found)[0], 1)


if __name__ == "__main__":
    unittest.main()

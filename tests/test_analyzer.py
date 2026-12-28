import json
import tempfile
import threading
import unittest
from html import escape
from pathlib import Path
from urllib.request import urlopen

from projectale import profile
from projectale.__main__ import pick_sessions
from projectale.analyzer import MAX_TRANSCRIPT, _plain, analyze, build_transcript
from projectale.dashboard import (
    index_page,
    knowledge_page,
    make_server,
    session_page,
    skill_name,
    technique_status,
    techniques_page,
)
from projectale.exercises import Exercise
from projectale.i18n import t
from projectale.llm import LLMError
from projectale.models import Finding, Message, Report, Session
from projectale.redact import redact
from projectale.storage import Storage
from projectale.techniques import load_techniques


def make_session(**extra):
    return Session(id="s1", source="claude_code", project="C:/demo", title="<b>Demo</b>",
                   messages=[Message("user", "text", "make it work"),
                             Message("assistant", "text", "done"),
                             Message("assistant", "tool_use", "app.py", tool_name="Edit")], **extra)


def finding(index=0, technique="give-a-check"):
    return {"message_index": index, "technique_id": technique, "problem": "p", "advice": "a"}


class AnalyzerTest(unittest.TestCase):
    def run_with(self, answer):
        return analyze(make_session(), ask=lambda prompt, model, system: answer)

    def test_valid_finding_gets_skill_from_base(self):
        report = self.run_with("```json\n" + json.dumps({"findings": [finding()]}) + "\n```")
        self.assertEqual([(f.skill, f.message_index) for f in report.findings],
                         [("verification", 0)])

    def test_a_question_about_a_question_is_no_task_to_judge(self):
        for text in ("Вопрос Projectale: где?\nПочему: так", "fix it\n\nProjectale question: q?"):
            session = Session("s", "claude_code", "/x", messages=[Message("user", "text", text)])
            answer = json.dumps({"findings": [finding()]})
            self.assertEqual(
                analyze(session, ask=lambda prompt, model, system: answer).findings, [])

    def test_the_second_version_is_kept(self):
        answer = json.dumps({"findings": [{**finding(), "alternative": "b"}]})
        self.assertEqual(self.run_with(answer).findings[0].alternative, "b")

    def test_the_language_is_the_one_the_person_writes_in(self):
        # Not the AI's, and not that of files and commands
        def rules(person, ai):
            seen = []
            analyze(Session("s", "claude_code", "/x", messages=[
                Message("user", "text", person), Message("assistant", "text", ai),
                Message("user", "tool_result", ai)]),
                ask=lambda prompt, model, system: seen.append(system) or '{"findings": []}')
            return seen[0]
        self.assertNotIn("in Russian", rules("make the page", "Готово, страница сделана " * 5))
        self.assertIn("in Russian", rules("сделай страницу", "The page is done " * 5))

    def test_invented_findings_are_dropped(self):
        bad = [finding(index=99), finding(index=1), finding(technique="made-up"),
               finding(index="0"), "text"]
        self.assertEqual(self.run_with(json.dumps({"findings": bad})).findings, [])

    def test_what_was_done_well_is_said_only_without_findings(self):
        for found, good, shown in (([], " Named the file [0]. ", "Named the file ."),
                                   ([finding()], "Named the file", ""), ([], ["x"], ""),
                                   ([], None, "")):
            report = self.run_with(json.dumps({"findings": found, "good": good}))
            self.assertEqual(report.good, shown)

    def test_review_prompt_judges_short_messages_in_context_and_skips_gender(self):
        prompts = []

        def ask(prompt, model, system):
            prompts.append(system)
            return json.dumps({"findings": []})
        analyze(make_session(), ask=ask)
        russian = make_session()
        russian.messages[0] = Message("user", "text", "почини, чтобы работало")
        analyze(russian, ask=ask)
        english, ru = prompts
        # an early short message is fine when the session already holds what it leaves out
        self.assertIn("Judge a short message in its place in the session", english)
        # the person's gender is unknown: «ты написал» guessed it
        self.assertIn("gender", ru)
        self.assertNotIn("gender", english)

    def test_message_numbers_are_taken_out_of_the_texts(self):
        # the model wrote "в [254] ты повторяешь"; the reader never sees those numbers
        found = {**finding(), "problem": "а потом в [254] ты повторяешь, and in [303] again",
                 "advice": "use habits[0] and data[1][2] here [7]"}
        report = self.run_with(json.dumps({"findings": [found]}))
        self.assertEqual(report.findings[0].problem, "а потом ты повторяешь, and again")
        self.assertEqual(report.findings[0].advice, "use habits[0] and data[1][2] here")

    def test_the_same_prompt_and_practice_twice_is_kept_once(self):
        report = self.run_with(json.dumps({"findings": [finding(),
                                                        {**finding(), "advice": "other"}]})
                               + "\nHope this helps {smile}.")
        self.assertEqual(len(report.findings), 1)

    def test_unreadable_answer_raises(self):
        for answer in ("sorry, I cannot", '{"other": 1}', '{"findings": 5}'):
            with self.assertRaises(LLMError):
                self.run_with(answer)

    def test_tips_are_optional_validated_and_stored(self):
        tip = {"message_index": 0, "framework_id": "pre-mortem", "why": "w", "example": "e"}
        bad = [{**tip, "framework_id": "made-up"}, {**tip, "message_index": 1}]
        self.assertEqual(self.run_with('{"findings": []}').tips, [])
        report = self.run_with(json.dumps({"findings": [], "tips": bad + [tip] * 3}))
        self.assertEqual(len(report.tips), 2)
        with tempfile.TemporaryDirectory() as tmp:
            db = Storage(Path(tmp) / "test.db")
            db.save_session(make_session())
            db.save_report(report)
            self.assertEqual(db.get_latest_report("s1").tips, report.tips)
            self.assertIn("Pre-mortem", session_page(db, "s1"))
            db.close()

    def test_long_session_fits_the_limit(self):
        session = make_session()
        session.messages = [Message("user", "text", "x" * 3000)] * 500
        self.assertLessEqual(len(build_transcript(session)), MAX_TRANSCRIPT + 100)

    def test_a_long_session_loses_details_before_it_loses_messages_of_the_person(self):
        session = make_session()
        session.messages = []
        for i in range(60):
            session.messages += [Message("user", "text", f"task {i} " + "y" * 200)] + [
                Message("assistant", "text", "z" * 900),
                Message("assistant", "tool_use", f"f{i}.py", tool_name="Edit")] * 20
        text = build_transcript(session)
        self.assertLessEqual(len(text), MAX_TRANSCRIPT)
        for i in range(60):
            self.assertIn(f"USER: task {i} ", text)

    def test_transcript_keeps_what_the_person_answered_and_shortens_the_steps(self):
        session = make_session()
        edit = Message("assistant", "tool_use", "C:/demo/app.py", tool_name="Edit")
        run = Message("assistant", "tool_use", "pytest -q", tool_name="Bash")
        session.messages = [Message("user", "text", "fix it"),
                            Message("assistant", "text", "step " + "s" * 400), edit, edit, run,
                            Message("user", "tool_result", "ERROR: 1 failed"), edit,
                            Message("assistant", "text", "last " + "w" * 400),
                            Message("user", "text", "thanks")]
        lines = build_transcript(session).split("\n")
        self.assertEqual([line[:30] for line in lines], [
            "[0] USER: fix it", "AI: step " + "s" * 21, "AI used Edit: app.py; Bash: py",
            "tool: ERROR: 1 failed", "AI used Edit: app.py", "AI: last " + "w" * 21,
            "[8] USER: thanks"])
        self.assertLess(len(lines[1]), 200)      # said on the way
        self.assertGreater(len(lines[5]), 400)   # what "thanks" answers

    def test_every_review_starts_with_the_same_cached_rules(self):
        asked = []

        def ask(prompt, model, system):
            asked.append((system, prompt))
            return '{"findings": []}'
        analyze(make_session(), ask=ask)
        other = make_session()
        other.messages[0] = Message("user", "text", "add a login page")
        analyze(other, ask=ask)
        (rules, first), (same, second) = asked
        self.assertEqual(rules, same)  # else the next review would pay for the base again
        self.assertNotIn("make it work", rules)
        self.assertIn("make it work", first)
        self.assertIn("add a login page", second)
        for technique in load_techniques():
            self.assertIn(f"\n{technique.id}: {technique.signs}", rules)
            self.assertIn(technique.not_a_problem_when, rules)

    def test_secrets_are_hidden(self):
        secrets = ["sk-ant-abcdefghij1234567890", "ghp_abcdefghijklmnopqrstuvwxyz123456",
                   "DB_PASSWORD=hunter2hunter", "postgres://bob:s3cretpass@host/db",
                   "someone@example.com"]
        cleaned = redact(" ".join(secrets))
        for value in ("abcdefghij1234567890", "ghp_abc", "hunter2", "s3cretpass", "someone@"):
            self.assertNotIn(value, cleaned)
        self.assertEqual(redact("fix the login bug in app.py"), "fix the login bug in app.py")

    def test_more_secret_forms_are_hidden_and_ordinary_text_is_not(self):
        hidden = {"export DB_PASS=Hunter2Secret99": "Hunter2",
                  'Stripe("sk_live_51Hc8abcdefghijklmnop")': "51Hc8",
                  "KGAT_" + "0a" * 16: "0a0a", "hf_" + "a" * 34: "aaaa",
                  "npm_" + "b" * 36: "bbbb", "glpat-" + "c" * 20: "cccc",
                  "Authorization: Basic YWRtaW46cGFzc3dvcmQ=": "YWRt",
                  "curl -u admin:S3cr3tPassw0rd x": "S3cr3t",
                  "mysql -u root -pS3cr3tPw db": "S3cr3t",
                  "define('DB_PASSWORD', 'S3cr3tPw')": "S3cr3t",
                  "FROM node\nENV API_TOKEN abcdefGHIJ": "abcdefGHIJ",
                  "setx DB_PASSWORD hunter22": "hunter22",
                  "set -x API_TOKEN abcdefGHIJ": "abcdefGHIJ",
                  '  storePassword "S3cr3tPw"': "S3cr3t",
                  "'password' => 'S3cr3tPw',": "S3cr3t", "my password is S3cr3tPw": "S3cr3t",
                  'password: "correct horse battery staple"': "battery",
                  "пароль: S3cr3tPw": "S3cr3t",
                  "-----BEGIN PGP PRIVATE KEY BLOCK-----\nlQOYBGZ\n"
                  "-----END PGP PRIVATE KEY BLOCK-----": "lQOYBGZ"}
        for text, secret in hidden.items():
            self.assertNotIn(secret, redact(text), text)
        for text in ("add password validation to the form", "passed = run_tests()",
                     "bypass = enabled_flag", "ls -p /tmp", "mysql -u root -p db",
                     'git commit -m "pass tests"', "the token, which expires"):
            self.assertEqual(redact(text), text)

    def test_code_that_only_names_a_secret_is_left_as_it_is(self):
        # The model saw "secret = [HIDDEN]" and could take it for a key written in the code.
        for text in ("secret = os.environ['SECRET_KEY']", "apiKey: process.env.API_KEY,",
                     "const token = await getToken(user)", "password = input('Password: ')",
                     "const [password, setPassword] = useState('')", "token = secrets.token_hex()",
                     "password: string;", "token?: string | null", "password: String,",
                     "token = os.getenv('AUTH0_KEY')", "pwd = os.getcwd()",
                     "if not token:\n    return None", "case 'token':\n      continue;",
                     '["api_key",\n "base_url"]', '{"type": "secret",\n "severity": "low"}',
                     "connect(password=self.password, api_key=api_key)",
                     "if not token:\n    logged_in = False", "if (!token)\n  logout()",
                     "if not token:\n    logout()", "if not token:\n    raise Forbidden(401)",
                     "{ type: 'password', placeholder: 'Your name' }"):
            self.assertEqual(redact(text), text)
        for text, secret in {
                "PASSWORD=qwerty(uiop": "qwerty", "password: string1234": "string1234",
                "password = Qwerty12(3": "Qwerty12", "secret = correcthorse": "correct",
                "SECRET = process.env.SECRET || 'S3cr3tPw'": "S3cr3tPw",
                "key = os.environ.get('API_KEY', 'S3cr3tPw')": "S3cr3tPw",
                "password: string = 'S3cr3tPw'": "S3cr3tPw",
                "const token =\n  'S3cr3tPw'": "S3cr3tPw", "password:\n  S3cr3tPw": "S3cr3tPw",
                "PASSWORD=return1234": "return1234", "PASSWORD=api_key_77": "api_key_77",
                "define('DB_PASS', 'S3cr3tPw')": "S3cr3tPw",
                "token = create('S3cr3tPw')": "S3cr3tPw"}.items():
            self.assertNotIn(secret, redact(text), text)

    def test_phone_numbers_are_hidden_and_other_numbers_are_not(self):
        for phone in ("+7 (700) 123-45-67", "+77001234567", "8 (700) 123-45-67",
                      "8 700 123 45 67", "+1 415-555-2671", "+44 20 7946 0958"):
            self.assertNotIn(phone[-5:], redact(f"call {phone}, please"), phone)
        for text in ("1766900000", "2026-12-28 10:20:30", "[8 100 200 300]", "8-12-2026",
                     "8 16 32 64 128", "8 128 128 2048", "a+12345678901", "x = y +123456",
                     "192.168.100.200", "UTC+5", "+1 -1 +2"):
            self.assertEqual(redact(text), text)

    def test_passwords_in_the_ways_code_sets_them_are_hidden(self):
        for text in ('password := "S3cr3tPw"', 'password: str = "S3cr3tPw"',
                     'const password: string = "S3cr3tPw"', "os.environ['TOKEN'] = 'S3cr3tPw'",
                     'config["password"] = "S3cr3tPw"', "<password>S3cr3tPw</password>",
                     '<Token type="x">S3cr3tPw</Token>', "токен бота S3cr3tPw", "passwd S3cr3tPw",
                     "const secret = process.env.JWT || 'S3cr3tPw'",
                     "SECRET_KEY = os.environ.get('K', 'S3cr3tPw')",
                     "token = os.getenv('A') or 'S3cr3tPw'"):
            self.assertNotIn("S3cr3t", redact(text), text)
        for text in ("def f(password: str, name: str):", "<Token type='x'>{person.name}</Token>",
                     "токен бота лежит в настройках", "if (password === '') return"):
            self.assertEqual(redact(text), text)

    def test_keys_of_popular_services_are_hidden(self):
        # Joined here, so that secret scanners do not take these made-up keys for real ones.
        body, hexes = "aB3dE5fG7hJ9kL2mN4pQ6rS8tU1vW3xY5z", "0a1b2c3d4e5f6071" * 4
        starts = ("KGAT_", "gsk_", "r8_", "vcp_", "sbp_", "sb_secret_", "ntn_", "lin_api_",
                  "figd_", "shpat_", "whsec_", "GOCSPX-", "dckr_pat_", "pscale_tkn_", "dop_v1_",
                  "xai-", "pplx-", "tvly-dev-", "pypi-AgEI", "ya29.", "1//0", "xapp-1-A0",
                  "https://hooks.slack.com/services/T0/B0/", "authtoken ",
                  "https://discord.com/api/webhooks/123456/")
        keys = [start + body for start in starts]
        keys += [f"SG.{body}.{body}", "dapi" + hexes[:32], f"pat{body[:14]}.{hexes}",
                 "AGE-SECRET-KEY-1" + "Q2" * 29, "ASIA" + "AB12" * 4]
        for key in keys:
            cleaned = redact(f"вот {key} ок")
            self.assertNotIn(key[-12:], cleaned, key[:12])
            self.assertTrue(cleaned.startswith("вот ") and cleaned.endswith(" ок"), key[:12])
        for text in ("pypi-publish-action-for-github", "see http://a.b/1//0/page", "gsk_test",
                     "https://discord.com/api/webhooks/ID/TOKEN", "patch.object(x)",
                     "the xai-sdk-python-examples-folder", "run ngrok authtoken TOKEN"):
            self.assertEqual(redact(text), text)

    def test_keys_that_used_to_slip_through_are_hidden(self):
        body, hexes = "aB3dE5fG7hJ9kL2mN4pQ6rS8tU1vW3xY5z", "0a1b2c3d4e5f6071" * 4
        starts = ("gldt-", "glrt-", "sntrys_", "ATATT3xFf", "dp.pt.", "HRKU-", "hvs.", "NRAK-",
                  "PMAK-", "fm2_", "re_aB3dE5fG_", "lsv2_pt_", "AQVN", "y0_Ag", "vk1.a.",
                  "Authorization: token ", "Cookie: session=", "psql --password ", "ACCESS_KEY=",
                  "ENCRYPTION_KEY=", "DB_PWD=", "Uid=sa;Pwd=", "sshpass -p ",
                  "docker login -u me -p ", "password: |\n  ", "мой пароль ", "пароль от базы: ")
        for text in [start + body for start in starts] + [
                f"https://{body}@github.com/a/b", f"redis://:{body}@host:6379", "SK" + hexes[:32],
                f"mongodb://user:p@{body}@host/db", f"aws secret {body}/+Ab12"]:
            self.assertNotIn(body[-12:], redact(text), text)
            self.assertNotIn(hexes[20:32], redact(text), text)
        for text in ("max_tokens=16384000", '"max_tokens": 200000,', "max_tokens = 200_000",
                     "PWD=/home/me/app ls", "http://localhost:8000/@me", "npm i vue@3.4.1",
                     "пароль - минимум восемь знаков", "пароль длиной 8 символов",
                     "git checkout " + hexes[:40], "docker run -p 8080:80 x", "x --token-file a",
                     "aws s3 cp build s3://my-bucket/some/long/path/with/assets/and/more"):
            self.assertEqual(redact(text), text)

    def test_the_indents_of_an_example_stay(self):
        self.assertEqual(_plain("Check  this:\n- a\n    - b [12]"), "Check this:\n- a\n    - b")

    def test_transcript_is_redacted(self):
        session = make_session()
        session.messages[0].text = "my token=abcdef123456"
        self.assertNotIn("abcdef123456", build_transcript(session))


class CommandTest(unittest.TestCase):
    def test_only_sessions_of_the_chosen_project(self):
        command_only = make_session()
        command_only.messages = [Message("user", "text", "/effort high")]
        other = make_session()
        other.project = "C:/other"
        mine = make_session()
        self.assertEqual(pick_sessions([command_only, other, mine], "C:/demo", 5), [mine])


class DashboardTest(unittest.TestCase):
    def test_technique_status(self):
        def report(*ids):
            return Report("s", "", "m", [Finding("verification", 0, "p", i, "a") for i in ids])
        pairs = [(None, report("old", "new")), (None, report()), (None, report()),
                 (None, report("new"))]
        self.assertEqual(technique_status(pairs), {"old": (1, 3), "new": (2, 0)})

    def test_the_numbers_on_the_pages(self):
        with tempfile.TemporaryDirectory() as tmp, Storage(Path(tmp) / "test.db") as db:
            for day, skills in enumerate((["verification"], ["verification", "task_setting"]), 1):
                at = f"2026-12-0{day}"
                db.save_session(Session(f"s{day}", "claude_code", "/p", at, at, f"T{day}",
                                        [Message("user", "text", "x")]))
                db.save_report(Report(f"s{day}", "now", "m", [
                    Finding(skill, 0, "p", "give-a-check", "a") for skill in skills]))
            for number, verdict in enumerate(("good", "good", "missed")):
                db.save_exercise(Exercise(f"2026-12-0{number + 1}", "/p", "a.py", f"q{number}",
                                          "a", verdict, "f"))
                db.save_technology("/p", f"q{number}", "SQL", "easy")
                db.save_concept("/p", f"q{number}", "a.py", "JOIN", "SQL")
            profile.save(Path(tmp), {"technologies": {
                "SQL": {"level": "hard", "knows": ["JOIN"], "gaps": ["index"]}}})
            page, levels = index_page(db), knowledge_page(db)
        self.assertIn(f"{skill_name('verification')} <b>2</b>", page)
        self.assertIn(f"{skill_name('task_setting')} <b>1</b>", page)
        self.assertIn(t("ex_score", good=2, count=3), page)
        self.assertIn("<option value='hard' selected>", levels)
        self.assertEqual(levels.count(" selected>"), 1)
        self.assertIn("<td class='number'>3</td><td dir='auto'>JOIN</td>"
                      "<td dir='auto'>index</td>", levels)

    def test_ratings_replace_and_show(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Storage(Path(tmp) / "test.db")
            found = Finding("verification", 0, "p", "give-a-check", "a")
            db.save_session(make_session())
            db.save_report(Report("s1", "now", "m", [found]))
            db.save_rating("s1", found, False)
            db.save_rating("s1", found, True)
            self.assertEqual(db.get_ratings(), {("s1", 0, "give-a-check"): True})
            self.assertIn("1/1", index_page(db))
            db.close()

    def test_technique_library_lists_the_base(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Storage(Path(tmp) / "test.db")
            html = techniques_page(db)
            db.close()
        for technique in load_techniques():
            self.assertIn(escape(technique.name), html)

    def test_pages_escape_session_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.db"
            db = Storage(path)
            db.save_session(make_session())
            db.save_report(Report("s1", "now", "m",
                                  [Finding("verification", 0, "<script>x</script>", "give-a-check",
                                           "a")]))
            db.close()
            server = make_server(path, 0)
            thread = threading.Thread(target=server.serve_forever)
            thread.start()
            try:
                base = f"http://127.0.0.1:{server.server_address[1]}"
                page = urlopen(base)
                # no other site may show it in a frame and click for the person
                self.assertIn("frame-ancestors 'none'", page.headers["Content-Security-Policy"])
                self.assertEqual(page.headers["X-Frame-Options"], "DENY")
                index = page.read().decode()
                detail = urlopen(base + "/session?id=s1").read().decode()
                script = urlopen(base + "/app.js")
                self.assertIn("script-src 'self'", script.headers["Content-Security-Policy"])
            finally:
                server.shutdown()
                server.server_close()
                thread.join()
            self.assertIn("&lt;b&gt;Demo&lt;/b&gt;", index)
            self.assertIn("&lt;script&gt;", detail)
            self.assertNotIn("<script>", detail)


if __name__ == "__main__":
    unittest.main()

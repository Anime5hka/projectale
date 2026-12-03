"""Command line entry point. Run `python -m projectale` for the menu."""
import argparse
import json
import os
import sys
import threading
import webbrowser
from datetime import datetime, timezone
from pathlib import Path

from projectale import config, exercises, feedback, hook, review, ui
from projectale.adapters import claude_code
from projectale.analyzer import analyze
from projectale.dashboard import make_server
from projectale.i18n import LANG, count, t
from projectale.llm import LLMError
from projectale.models import SKILLS, Report, Session
from projectale.storage import Storage
from projectale.techniques import load_frameworks, load_techniques


def read_sessions() -> list[Session]:
    """All Claude Code sessions, newest first."""
    logs = claude_code.find_logs(config.CLAUDE_LOGS_DIR)
    sessions = filter(None, (claude_code.parse_session(path) for path in logs))
    return sorted(sessions, key=lambda s: s.ended_at, reverse=True)


def same_folder(a: str, b: str) -> bool:
    return os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b))


def has_real_prompts(session: Session) -> bool:
    """False for sessions that contain only slash commands."""
    return any(m.role == "user" and m.kind == "text" and not m.text.startswith("/")
               for m in session.messages)


def pick_sessions(sessions: list[Session], project: str, last: int) -> list[Session]:
    found = [s for s in sessions
             if s.project and same_folder(s.project, project) and has_real_prompts(s)]
    return found[:last]


def is_new(db: Storage, session: Session) -> bool:
    """Never analyzed, or the session went on after its analysis."""
    until = db.analyzed_until(session.id)
    return until is None or until < session.ended_at


def project_list(sessions: list[Session]) -> dict[str, int]:
    """Folder -> number of sessions, the most recently used folder first."""
    counts = {}
    for s in sessions:
        if s.project and has_real_prompts(s):
            counts[s.project] = counts.get(s.project, 0) + 1
    return counts


def cmd_projects(args):
    print(ui.bullet(t("pick_folder")))
    for project, number in project_list(read_sessions()).items():
        print(f"  {number:4}  {project}")


def print_report(session: Session, report: Report):
    techniques = {x.id: x for x in load_techniques(lang=LANG)}
    frameworks = {x.id: x for x in load_frameworks(lang=LANG)}
    if not report.findings:
        print(ui.success(t("nothing_to_improve")))
    for finding in report.findings:
        technique = techniques.get(finding.technique_id)
        print(ui.bullet(technique.name if technique else finding.technique_id,
                        t("skill_" + finding.skill) if finding.skill in SKILLS else finding.skill,
                        ui.YELLOW))
        print(ui.under(t("you_wrote") + ui.short(session.messages[finding.message_index].text, 160), ui.DIM))
        print("\n" + ui.wrap(finding.problem, "    "))
        print("\n" + ui.color("    " + t("next_time_v1" if finding.alternative else "next_time"), ui.ACCENT))
        print(ui.quote(finding.advice))
        if finding.alternative:
            print("\n" + ui.color("    " + t("or_v2"), ui.ACCENT))
            print(ui.quote(finding.alternative))
            print(ui.under(t("say_which"), ui.DIM))
    for tip in report.tips:
        framework = frameworks.get(tip.framework_id)
        print(ui.bullet(t("idea") + (framework.name if framework else tip.framework_id)))
        print(ui.under(tip.why, ui.DIM))
        print("\n" + ui.quote(tip.example))


def cmd_analyze(args):
    sessions = pick_sessions(read_sessions(), args.project, args.last)
    if not sessions:
        sys.exit(t("no_sessions_for", project=args.project))
    db = Storage(config.DB_PATH)
    try:
        # A session already analyzed and unchanged costs nothing to show again.
        todo = sessions if args.again else [s for s in sessions if is_new(db, s)]
        if not todo:
            session = db.get_session(sessions[0].id)
            print("\n" + ui.box([(ui.short(session.title or session.id[:8], 70), ui.BOLD),
                                 (session.started_at[:10], ui.DIM)]))
            print(ui.under(t("already_analyzed"), ui.DIM))
            print_report(session, db.get_latest_report(session.id))
        for number, session in enumerate(todo, 1):
            lines = [(ui.short(session.title or session.id[:8], 70), ui.BOLD), (session.started_at[:10], ui.DIM)]
            if len(todo) > 1:
                lines.insert(0, (t("session_of", number=number, count=len(todo)), ui.ACCENT))
            print("\n" + ui.box(lines))
            with ui.spinner(t("reading_session")):
                report = analyze(session, model=args.model)
            db.save_session(session)
            db.save_report(report)
            print_report(session, report)
    except LLMError as error:
        sys.exit(str(error))
    finally:
        db.close()
    print("\n" + ui.color("  " + t("after_analyze"), ui.DIM))


def show_choice(name: str, card: dict) -> tuple | None:
    """Show a 3-option question. Returns (picked or None for "don't know",), or None to stop."""
    print("\n" + ui.box([(card["question"], ui.BOLD)]) + "\n")
    for number, option in enumerate(card["options"], 1):
        # Wrap first, then color the number, so color codes do not count as width.
        line = ui.wrap(option, "     ", f"  {number}. ")
        print(line.replace(f"{number}.", ui.color(f"{number}.", ui.ACCENT), 1))
    reply = ""
    hint = t("choice_hint")
    while reply not in ("1", "2", "3", "?", "q"):
        reply = ui.ask(hint).lower()
        hint = t("choice_retry")
    if reply == "q":
        return None
    picked = None if reply == "?" else int(reply) - 1
    right = picked == card["correct"]
    print("\n" + (ui.success(t("right")) if right else ui.color(
        "  " + t("not_quite", number=card["correct"] + 1), ui.YELLOW)))
    print(ui.under(card["explanation"]))
    if not right:
        if card["quote"]:
            print("\n" + ui.color("    " + t("from_file", file=name), ui.DIM))
            print(ui.code(card["quote"]))
        print(ui.under(t("see_again"), ui.DIM))
    return (picked,)


def run_open(question: str, code: str, model: str) -> tuple | None:
    """A question answered in your own words (practice for explaining your code)."""
    print("\n" + ui.box([(question, ui.BOLD)]))
    reply = ui.ask(t("your_answer"))
    if not reply:
        return None
    with ui.spinner(t("checking")):
        verdict, feedback = exercises.check_answer(question, code, reply, model=model)
    print("\n" + (ui.success(t("understood")) if verdict == "good"
                  else ui.color("  " + t("almost" if verdict == "partial" else "not_yet"), ui.YELLOW)))
    print(ui.under(feedback))
    return question, reply, verdict, feedback


def prepare_quiz(project: str):
    """What a question is made from: (project folder, edited files, their links, the person's words)."""
    sessions = pick_sessions(read_sessions(), project, 5)
    files = exercises.edited_files(sessions, project)
    if not files:
        sys.exit(t("no_ai_code"))
    root = Path(project).resolve()
    # A few of the person's own messages, so the question comes in their language.
    samples = "\n".join([m.text[:150] for m in sessions[0].messages
                         if m.role == "user" and m.kind == "text" and not m.text.startswith(("/", "<"))][-4:])
    return root, files, exercises.find_links(files), samples


def next_material(db: Storage, root: Path, files: list, links: dict, used=(), asked=()):
    """The file to ask about: (its name, its code, its connections, earlier questions).

    used and asked: this run's files and questions, which may not be saved yet.
    """
    done = [e for e in db.list_exercises() if e.project == str(root)]  # newest first
    path = exercises.pick_file(files, {e.file for e in done} | set(used), root, links)
    earlier = list(dict.fromkeys([*reversed(asked), *(e.question for e in done)]))
    return (path.relative_to(root).as_posix(), exercises.read_code(path),
            exercises.project_context(path, links, root), earlier)


class Background:
    """Work that runs while the person reads, such as making the next question."""

    def __init__(self, name: str, work):
        self.name, self.result, self.error = name, None, None
        self.done = threading.Event()
        # A daemon thread: quitting does not wait for an answer nobody will read.
        threading.Thread(target=self._run, args=(work,), daemon=True).start()

    def _run(self, work):
        try:
            self.result = work()
        except BaseException as error:
            self.error = error
        finally:
            self.done.set()

    def wait(self, text: str):
        if not self.done.is_set():
            with ui.spinner(text):
                while not self.done.wait(0.2):
                    pass
        if self.error:
            raise self.error
        return self.result


def cmd_ask(args):
    """For the Claude Code mod: print one question as JSON, or with --save store the answer from stdin."""
    sys.stdout.reconfigure(encoding="utf-8")
    db = Storage(config.DB_PATH)
    try:
        if args.save:
            data = json.loads(sys.stdin.buffer.read().decode("utf-8"))
            review.record(db, Path(args.project).resolve(), data, data["picked"])
            return
        again = review.next_due(db, Path(args.project).resolve())
        if again:  # no model call needed
            print(json.dumps(again, ensure_ascii=False))
            return
        root, files, links, samples = prepare_quiz(args.project)
        name, code, context, asked = next_material(db, root, files, links)
        choice = exercises.ask_choice(name, code, samples, model=args.model, context=context, asked=asked)
        print(json.dumps({"file": name, **vars(choice)}, ensure_ascii=False))
    except LLMError as error:
        sys.exit(str(error))
    finally:
        db.close()


def cmd_quiz(args):
    root, files, links, samples = prepare_quiz(args.project)
    db = Storage(config.DB_PATH)
    right = answered = 0
    used, asked = [], []  # this run's files and questions
    ahead = None  # the next question, made while the person answers this one

    def start() -> Background:
        name, code, context, earlier = next_material(db, root, files, links, used, asked)
        used.append(name)
        if args.open:
            return Background(name, lambda: (code + "\n\n" + context, exercises.ask_question(
                name, code, samples, model=args.model, context=context, asked=earlier)))
        return Background(name, lambda: {"file": name, **vars(exercises.ask_choice(
            name, code, samples, model=args.model, context=context, asked=earlier))})

    def due_count() -> int:
        return 0 if args.open else len(db.due_reviews(str(root), datetime.now(timezone.utc).isoformat(timespec="seconds")))

    try:
        for number in range(1, args.count + 1):
            # Missed questions come back first (not in --open mode: they have options).
            card = None if args.open else review.next_due(db, root)
            job = None
            if card is None:
                job, ahead = ahead or start(), None
            print(ui.bullet(t("question_of", number=number, count=args.count),
                            t("asked_again", file=card["file"]) if card else job.name), flush=True)
            if job:
                result = job.wait(t("making_question"))
                if args.open:
                    code, question = result
                else:
                    card, question = result, result["question"]
                asked.append(question)
            # Make the next one now, unless it will be a missed question asked again (no model needed).
            if number < args.count and ahead is None and due_count() <= (1 if card and card.get("review") else 0):
                ahead = start()
            if args.open:
                result = run_open(question, code, args.model)
                if result is None:
                    break
                good = result[2] == "good"
                db.save_exercise(exercises.Exercise(
                    datetime.now(timezone.utc).isoformat(timespec="seconds"), str(root), job.name, *result))
            else:
                result = show_choice(card["file"], card)
                if result is None:
                    break
                good = result[0] == card["correct"]
                review.record(db, root, card, result[0])
            answered += 1
            right += good
    except LLMError as error:
        sys.exit(str(error))
    except (KeyboardInterrupt, EOFError):
        print()
    finally:
        db.close()
        if answered:
            print("\n" + ui.box([(t("right_score", right=right, count=answered), ui.BOLD)]))


def cmd_rate(args):
    """Mark findings as right or wrong. This measures how accurate the analysis is."""
    db = Storage(config.DB_PATH)
    try:
        rated = db.get_ratings()
        todo = []
        for summary in db.list_sessions():
            report = db.get_latest_report(summary.id)
            todo += [(summary.id, f) for f in report.findings
                     if (summary.id, f.message_index, f.technique_id) not in rated] if report else []
        if rated and not todo:
            print(ui.success(t("nothing_to_rate")))
        names = {x.id: x.name for x in load_techniques(lang=LANG)}
        for number, (session_id, finding) in enumerate(todo, 1):
            session = db.get_session(session_id)
            print(ui.bullet(t("finding_of", number=number, count=len(todo)),
                            ui.short(session.title or session.id[:8], 45)))
            print(ui.under(t("you_wrote") + ui.short(session.messages[finding.message_index].text, 200), ui.DIM))
            print("\n" + ui.box([(names.get(finding.technique_id, finding.technique_id), ui.BOLD),
                                 (finding.problem, "")], ui.YELLOW))
            versions = [finding.advice, finding.alternative] if finding.alternative else [finding.advice]
            for version, advice in enumerate(versions, 1):
                print("\n" + ui.color("    " + (t("version", number=version) if finding.alternative
                                                else t("next_time")), ui.ACCENT))
                print(ui.quote(advice))
            # One key answers both questions: is it right, and which version is better.
            keys = ("1", "2", "y", "n", "s", "q") if finding.alternative else ("y", "n", "s", "q")
            reply, hint = "", t("rate_hint_two" if finding.alternative else "rate_hint")
            while reply not in keys:
                reply = ui.ask(hint).lower()
                hint = t("rate_retry", keys=", ".join(keys))
            if reply == "q":
                return
            if reply == "s":
                continue
            db.save_rating(session.id, finding, reply != "n")
            choice = int(reply) if reply in ("1", "2") else 0
            comment = ui.ask(t("what_wrong")) if reply == "n" else ""
            if comment or choice:
                db.save_note(session.id, finding, comment, choice)
    except (KeyboardInterrupt, EOFError):
        print()
    finally:
        rated = db.get_ratings()
        db.close()
        if rated:
            print("\n  " + t("rated_score", right=sum(rated.values()), count=len(rated)))
        else:
            print("\n  " + t("nothing_rated"))


def cmd_hook(args):
    """Version 0.2 opened questions through a hook. Kept so that an installed one stays harmless."""
    if args.action == "run":
        return  # must succeed silently: a failing hook would block the person's prompt
    try:
        hook.remove(args.project)
    except ValueError:
        sys.exit(f"{hook.settings_path(args.project)} is not valid JSON. Fix it first; nothing was changed.")
    print(ui.success("The old hook is removed from this project."))


def cmd_feedback(args):
    """Send comments and ratings to the authors, only if the person decides to."""
    db = Storage(config.DB_PATH)
    try:
        comment = ui.ask(t("fb_comment"))
        texts = bool(db.get_ratings()) and ui.ask(t("fb_texts")).lower() == "y"
        report = feedback.build(db, comment, texts)
    except (KeyboardInterrupt, EOFError):
        return print()
    finally:
        db.close()
    path = config.DATA_DIR / "feedback.md"
    path.write_text(report, encoding="utf-8")
    print(ui.bullet(t("fb_everything"), str(path)) + "\n\n" + report)
    print(ui.under(t("fb_public"), ui.YELLOW))
    try:
        send = ui.ask(t("fb_open")).lower() == "y"
    except (KeyboardInterrupt, EOFError):
        send = False
    if not send:
        return print(ui.success(t("fb_not_sent")))
    url, filled = feedback.issue_url(report)
    webbrowser.open(url)
    print(ui.success(t("fb_check")))
    if not filled:
        print(ui.under(t("fb_too_long", path=path)))


def cmd_dashboard(args):
    server = make_server(config.DB_PATH, args.port)
    url = f"http://127.0.0.1:{server.server_address[1]}"
    print("\n" + ui.box([(t("dash_running"), ui.BOLD), (url, ui.ACCENT), (t("dash_stop"), ui.DIM)]),
          flush=True)
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()
    finally:
        server.server_close()


# (command, label key, takes --project)
MENU = [("analyze", "menu_analyze", True),
        ("quiz", "menu_quiz", True),
        ("dashboard", "menu_dashboard", False),
        ("rate", "menu_rate", False),
        ("feedback", "menu_feedback", False),
        ("folder", "menu_folder", False)]
MAX_NEW = 5  # sessions reviewed in one go from the menu: each one uses the person's limits


def choose_project(sessions: list[Session]) -> str | None:
    projects = [(p, n) for p, n in project_list(sessions).items() if Path(p).is_dir()][:9]
    if not projects:
        print(ui.failure(t("no_projects")))
        return None
    print(ui.bullet(t("pick_folder")))
    for number, (project, sessions_count) in enumerate(projects, 1):
        print("  " + ui.color(str(number), ui.ACCENT) + f"  {ui.short(Path(project).name or project, 30):32}"
              + ui.color(f"{count(sessions_count, 'session'):11} {ui.short(project, 40)}", ui.DIM))
    while True:
        try:
            reply = ui.ask(t("pick_folder_hint"))
        except (KeyboardInterrupt, EOFError):
            return None
        if not reply:
            return None
        if reply.isdigit() and 1 <= int(reply) <= len(projects):
            return projects[int(reply) - 1][0]


def suggestion(db: Storage, sessions: list[Session], project: str) -> tuple[str, list[str]] | None:
    """The one thing worth doing now in this project: (label, command line)."""
    mine = pick_sessions(sessions, project, MAX_NEW)
    new = [number for number, s in enumerate(mine, 1) if is_new(db, s)]
    if new:
        return (t("todo_new", count=count(len(new), "new_session")),
                ["analyze", "--project", project, "--last", str(new[-1])])
    due = len(db.due_reviews(str(Path(project).resolve()), datetime.now(timezone.utc).isoformat(timespec="seconds")))
    if due:
        return t("todo_due", count=due), ["quiz", "--project", project, "--count", str(min(due, 5))]
    if mine:
        return t("todo_quiz"), ["quiz", "--project", project]
    return None


def cmd_menu(parser: argparse.ArgumentParser):
    """Shown when the program is started without a command."""
    sessions = read_sessions()
    project = os.getcwd()
    if not pick_sessions(sessions, project, 1):
        print("\n" + ui.box([(f"{ui.sym('dot')} Projectale", ui.BOLD), (t("tagline"), "")]))
        print(ui.under(t("no_sessions_here"), ui.DIM))
        project = choose_project(sessions)
        if project is None:
            return
    shown = None  # the folder named in the last header
    while True:
        db = Storage(config.DB_PATH)
        try:
            todo = suggestion(db, sessions, project)
        finally:
            db.close()
        if project != shown:
            print("\n" + ui.box([(f"{ui.sym('dot')} Projectale", ui.BOLD), (t("tagline"), ""),
                                 (t("folder", name=ui.short(project, 70)), ui.DIM)]))
            shown = project
        print()
        if todo:
            print("  " + ui.color(ui.sym("enter"), ui.ACCENT) + "  "
                  + ui.color(todo[0], ui.BOLD))
        for number, (name, label, _) in enumerate(MENU, 1):
            print("  " + ui.color(f"{number}", ui.ACCENT) + f"  {name:11}" + ui.color(t(label), ui.DIM))
        try:
            reply = ui.ask(t("menu_hint_enter" if todo else "menu_hint")).lower()
        except (KeyboardInterrupt, EOFError):
            return print()
        if reply == "q":
            return
        if reply == "" and todo:
            argv = todo[1]
        elif reply.isdigit() and 1 <= int(reply) <= len(MENU):
            name, _, takes_project = MENU[int(reply) - 1]
            if name == "folder":
                project = choose_project(sessions) or project
                continue
            argv = [name] + (["--project", project] if takes_project else [])
        else:
            print(ui.failure(t("menu_wrong", count=len(MENU))))
            continue
        args = parser.parse_args(argv)
        try:
            args.run(args)
        except SystemExit as error:  # a command's error message must not close the menu
            if error.code not in (None, 0):
                print(error)
        except KeyboardInterrupt:
            print()
        sessions = read_sessions()  # Claude Code may have written more meanwhile


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="projectale", description="AI coach for vibe coding.")
    commands = parser.add_subparsers(metavar="command")

    p = commands.add_parser("projects", help="list folders that have Claude Code sessions")
    p.set_defaults(run=cmd_projects)

    p = commands.add_parser("analyze", help="analyze recent sessions of one project")
    p.add_argument("--project", default=os.getcwd(), help="project folder (default: current)")
    p.add_argument("--last", type=int, default=1, help="how many sessions (default: 1)")
    p.add_argument("--again", action="store_true", help="analyze again sessions that were already analyzed")
    p.add_argument("--model", default="sonnet", help="Claude model (default: sonnet)")
    p.set_defaults(run=cmd_analyze)

    p = commands.add_parser("quiz", help="answer short questions about the code the AI wrote")
    p.add_argument("--project", default=os.getcwd(), help="project folder (default: current)")
    p.add_argument("--count", type=int, default=3, help="how many questions (default: 3)")
    p.add_argument("--model", default="sonnet", help="Claude model (default: sonnet)")
    p.add_argument("--open", action="store_true", help="answer in your own words instead of 1/2/3")
    p.set_defaults(run=cmd_quiz)

    p = commands.add_parser("ask")  # used by the Claude Code mod, not listed in the help
    p.add_argument("--project", default=os.getcwd())
    p.add_argument("--model", default="sonnet")
    p.add_argument("--save", action="store_true")
    p.set_defaults(run=cmd_ask)

    p = commands.add_parser("hook")  # only to switch off what version 0.2 installed
    p.add_argument("action", choices=("off", "run"))
    p.add_argument("--project", default=os.getcwd(), help="project folder (default: current)")
    p.set_defaults(run=cmd_hook)

    p = commands.add_parser("rate", help="mark findings as right or wrong (measures accuracy)")
    p.set_defaults(run=cmd_rate)

    p = commands.add_parser("feedback", help="send your comment and ratings to the authors, if you want")
    p.set_defaults(run=cmd_feedback)

    p = commands.add_parser("dashboard", help="open the local website with reports")
    p.add_argument("--port", type=int, default=8765)
    p.set_defaults(run=cmd_dashboard)
    return parser


def main():
    # Consoles with a legacy encoding must not crash on unusual characters.
    for stream in (sys.stdout, sys.stderr):
        # Redirected output (an AI agent, a file) is written as UTF-8, or non-Latin text is lost.
        stream.reconfigure(errors="replace", **({} if stream.isatty() else {"encoding": "utf-8"}))
    parser = build_parser()
    args = parser.parse_args()
    if hasattr(args, "run"):
        args.run(args)
    else:
        cmd_menu(parser)


if __name__ == "__main__":
    main()

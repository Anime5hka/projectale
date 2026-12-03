"""Command line entry point. Run `python -m projectale` for the menu."""
import argparse
import json
import os
import sys
import webbrowser
from datetime import datetime, timezone
from pathlib import Path

from projectale import config, exercises, feedback, hook, review, ui
from projectale.adapters import claude_code
from projectale.analyzer import analyze
from projectale.dashboard import make_server
from projectale.llm import LLMError
from projectale.models import Report, Session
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


def cmd_projects(args):
    counts = {}
    for s in read_sessions():
        counts[s.project] = counts.get(s.project, 0) + 1
    print(ui.bullet("Folders with Claude Code sessions"))
    for project, count in counts.items():
        print(f"  {count:4}  {project}")


def print_report(session: Session, report: Report):
    techniques = {t.id: t for t in load_techniques()}
    frameworks = {f.id: f for f in load_frameworks()}
    if not report.findings:
        print(ui.success("Nothing to improve found in this session."))
    for finding in report.findings:
        technique = techniques.get(finding.technique_id)
        print(ui.bullet(technique.name if technique else finding.technique_id,
                        finding.skill.replace("_", " "), ui.YELLOW))
        print(ui.under("You wrote: " + ui.short(session.messages[finding.message_index].text, 160), ui.DIM))
        print("\n" + ui.wrap(finding.problem, "    "))
        print("\n" + ui.color("    Next time" + (", version 1" if finding.alternative else ""), ui.ACCENT))
        print(ui.quote(finding.advice))
        if finding.alternative:
            print("\n" + ui.color("    Or version 2", ui.ACCENT))
            print(ui.quote(finding.alternative))
            print(ui.under("Say which is better: python -m projectale rate", ui.DIM))
    for tip in report.tips:
        framework = frameworks.get(tip.framework_id)
        print(ui.bullet("Idea: " + (framework.name if framework else tip.framework_id)))
        print(ui.under(tip.why, ui.DIM))
        print("\n" + ui.quote(tip.example))


def cmd_analyze(args):
    sessions = pick_sessions(read_sessions(), args.project, args.last)
    if not sessions:
        sys.exit(f"No Claude Code sessions for {args.project}\n"
                 "See your folders with: projectale projects\n"
                 "Then run: projectale analyze --project <folder>")
    db = Storage(config.DB_PATH)
    try:
        for session in sessions:
            print("\n" + ui.box([(ui.short(session.title or session.id[:8], 70), ui.BOLD),
                                 (session.started_at[:10], ui.DIM)]))
            with ui.spinner("Reading the session"):
                report = analyze(session, model=args.model)
            db.save_session(session)
            db.save_report(report)
            print_report(session, report)
    except LLMError as error:
        sys.exit(str(error))
    finally:
        db.close()
    print("\n" + ui.color("  Progress and full reports: python -m projectale dashboard", ui.DIM))


def show_choice(name: str, card: dict) -> tuple | None:
    """Show a 3-option question. Returns (picked or None for "don't know",), or None to stop."""
    print("\n" + ui.box([(card["question"], ui.BOLD)]) + "\n")
    for number, option in enumerate(card["options"], 1):
        # Wrap first, then color the number, so color codes do not count as width.
        line = ui.wrap(option, "     ", f"  {number}. ")
        print(line.replace(f"{number}.", ui.color(f"{number}.", ui.ACCENT), 1))
    reply = ""
    hint = "1, 2 or 3   (? = don't know, q = quit)"
    while reply not in ("1", "2", "3", "?", "q"):
        reply = ui.ask(hint).lower()
        hint = "Type 1, 2, 3, ? or q"
    if reply == "q":
        return None
    picked = None if reply == "?" else int(reply) - 1
    right = picked == card["correct"]
    print("\n" + (ui.success("Right") if right else ui.color(
        f"  Not quite, and that is fine. It is {card['correct'] + 1}.", ui.YELLOW)))
    print(ui.under(card["explanation"]))
    if not right:
        if card["quote"]:
            print("\n" + ui.color(f"    From {name}", ui.DIM))
            print(ui.code(card["quote"]))
        print(ui.under("You will see this one again in a couple of days.", ui.DIM))
    return (picked,)


def run_open(name: str, code: str, samples: str, model: str, context: str, asked: list) -> tuple | None:
    """A question answered in your own words (practice for explaining your code)."""
    with ui.spinner("Making a question"):
        question = exercises.ask_question(name, code, samples, model=model, context=context, asked=asked)
    print("\n" + ui.box([(question, ui.BOLD)]))
    reply = ui.ask("Your answer (empty to stop)")
    if not reply:
        return None
    with ui.spinner("Checking"):
        verdict, feedback = exercises.check_answer(question, f"{code}\n\n{context}", reply, model=model)
    print("\n" + (ui.success("Understood") if verdict == "good"
                  else ui.color("  Almost there" if verdict == "partial" else "  Not yet, here is how it works", ui.YELLOW)))
    print(ui.under(feedback))
    return question, reply, verdict, feedback


def prepare_quiz(project: str):
    """What a question is made from: (project folder, edited files, their links, the person's words)."""
    sessions = pick_sessions(read_sessions(), project, 5)
    files = exercises.edited_files(sessions, project)
    if not files:
        sys.exit("No code written by the AI was found in this folder's Claude Code sessions.\n"
                 "Run this in a project folder, or pass --project <folder>.")
    root = Path(project).resolve()
    # A few of the person's own messages, so the question comes in their language.
    samples = "\n".join([m.text[:150] for m in sessions[0].messages
                         if m.role == "user" and m.kind == "text" and not m.text.startswith(("/", "<"))][-4:])
    return root, files, exercises.find_links(files), samples


def next_material(db: Storage, root: Path, files: list, links: dict):
    """The file to ask about: (its name, its code, its connections, earlier questions)."""
    done = [e for e in db.list_exercises() if e.project == str(root)]  # newest first
    path = exercises.pick_file(files, {e.file for e in done}, root, links)
    return (path.relative_to(root).as_posix(), exercises.read_code(path),
            exercises.project_context(path, links, root), [e.question for e in done])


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
    try:
        for number in range(1, args.count + 1):
            # Missed questions come back first (not in --open mode: they have options).
            card = None if args.open else review.next_due(db, root)
            if card is None:
                name, code, context, asked = next_material(db, root, files, links)
            print(ui.bullet(f"Question {number} of {args.count}",
                            f"{card['file']}, asked again" if card else name), flush=True)
            if args.open:
                result = run_open(name, code, samples, args.model, context, asked)
                if result is None:
                    break
                good = result[2] == "good"
                db.save_exercise(exercises.Exercise(
                    datetime.now(timezone.utc).isoformat(timespec="seconds"), str(root), name, *result))
            else:
                if card is None:
                    with ui.spinner("Making a question"):
                        choice = exercises.ask_choice(name, code, samples, model=args.model,
                                                      context=context, asked=asked)
                    card = {"file": name, **vars(choice)}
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
            print("\n" + ui.box([(f"Right: {right} of {answered}", ui.BOLD)]))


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
        names = {t.id: t.name for t in load_techniques()}
        for number, (session_id, finding) in enumerate(todo, 1):
            session = db.get_session(session_id)
            print(ui.bullet(f"Finding {number} of {len(todo)}",
                            ui.short(session.title or session.id[:8], 45)))
            print(ui.under("You wrote: " + ui.short(session.messages[finding.message_index].text, 200), ui.DIM))
            print("\n" + ui.box([(names.get(finding.technique_id, finding.technique_id), ui.BOLD),
                                 (finding.problem, "")], ui.YELLOW))
            versions = [finding.advice, finding.alternative] if finding.alternative else [finding.advice]
            for version, advice in enumerate(versions, 1):
                print("\n" + ui.color(f"    Version {version}" if finding.alternative else "    Next time", ui.ACCENT))
                print(ui.quote(advice))
            reply = ""
            hint = "Is it right?   y = yes, n = no, s = skip, q = quit"
            while reply not in ("y", "n", "s", "q"):
                reply = ui.ask(hint).lower()
                hint = "Type y, n, s or q"
            if reply == "q":
                return
            if reply == "s":
                continue
            db.save_rating(session.id, finding, reply == "y")
            choice = ""
            if finding.alternative:
                choice = ui.ask("Which version is better?   1, 2, or Enter = neither")
            comment = ui.ask("Comment (Enter to skip)")
            if comment or choice in ("1", "2"):
                db.save_note(session.id, finding, comment, int(choice) if choice in ("1", "2") else 0)
    except (KeyboardInterrupt, EOFError):
        print()
    finally:
        rated = db.get_ratings()
        db.close()
        if rated:
            print(f"\n  Right: {sum(rated.values())} of {len(rated)} rated findings.")
        else:
            print("\n  Nothing rated yet. If there are no findings, run analyze first.")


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
        comment = ui.ask("Your comment about Projectale (Enter to skip)")
        texts = bool(db.get_ratings()) and ui.ask(
            "Also include the texts of rated findings? They can quote your prompts. y/N").lower() == "y"
        report = feedback.build(db, comment, texts)
    except (KeyboardInterrupt, EOFError):
        return print()
    finally:
        db.close()
    path = config.DATA_DIR / "feedback.md"
    path.write_text(report, encoding="utf-8")
    print(ui.bullet("This is everything that would be sent", str(path)) + "\n\n" + report)
    print(ui.under("It is sent as a GitHub issue: PUBLIC, under your GitHub account. "
                   "Read it for anything private first.", ui.YELLOW))
    try:
        send = ui.ask("Open GitHub with this text? y/N").lower() == "y"
    except (KeyboardInterrupt, EOFError):
        send = False
    if not send:
        return print(ui.success("Nothing was sent. The file stays on your computer."))
    url, filled = feedback.issue_url(report)
    webbrowser.open(url)
    print(ui.success("Check the text on GitHub and press Submit. Until then nothing is published."))
    if not filled:
        print(ui.under(f"The text is too long to fill in. Paste it from {path}"))


def cmd_dashboard(args):
    server = make_server(config.DB_PATH, args.port)
    url = f"http://127.0.0.1:{server.server_address[1]}"
    print("\n" + ui.box([("Dashboard is running", ui.BOLD), (url, ui.ACCENT), ("Ctrl+C to stop", ui.DIM)]),
          flush=True)
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()
    finally:
        server.server_close()


MENU = [("analyze", "Review the latest session", ["analyze"]),
        ("quiz", "Questions about your code", ["quiz"]),
        ("dashboard", "Progress in the browser", ["dashboard"]),
        ("rate", "Say if findings were right", ["rate"]),
        ("feedback", "Comment or send ratings to the authors", ["feedback"]),
        ("projects", "Folders with sessions", ["projects"])]


def cmd_menu(parser: argparse.ArgumentParser):
    """Shown when the program is started without a command."""
    print("\n" + ui.box([(f"{ui.sym('dot')} Projectale", ui.BOLD), ("Your coach for vibe coding", ""),
                         (ui.short(os.getcwd(), 70), ui.DIM)]))
    while True:
        print()
        for number, (name, label, _) in enumerate(MENU, 1):
            print("  " + ui.color(f"{number}", ui.ACCENT) + f"  {name:11}" + ui.color(label, ui.DIM))
        try:
            reply = ui.ask("Choose a number (q = quit)").lower()
        except (KeyboardInterrupt, EOFError):
            return print()
        if reply == "q":
            return
        if reply.isdigit() and 1 <= int(reply) <= len(MENU):
            args = parser.parse_args(MENU[int(reply) - 1][2])
            try:
                args.run(args)
            except SystemExit as error:  # a command's error message must not close the menu
                print(error)
        else:
            print(ui.failure(f"Type a number from 1 to {len(MENU)}, or q."))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="projectale", description="AI coach for vibe coding.")
    commands = parser.add_subparsers(metavar="command")

    p = commands.add_parser("projects", help="list folders that have Claude Code sessions")
    p.set_defaults(run=cmd_projects)

    p = commands.add_parser("analyze", help="analyze recent sessions of one project")
    p.add_argument("--project", default=os.getcwd(), help="project folder (default: current)")
    p.add_argument("--last", type=int, default=1, help="how many sessions (default: 1)")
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

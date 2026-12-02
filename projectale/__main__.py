"""Command line entry point. Run `projectale --help`."""
import argparse
import os
import sys
import webbrowser
from datetime import datetime, timezone
from pathlib import Path

from projectale import config, exercises, ui
from projectale.adapters import claude_code
from projectale.analyzer import analyze
from projectale.dashboard import make_server
from projectale.llm import LLMError
from projectale.models import Session
from projectale.storage import Storage
from projectale.techniques import load_techniques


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
    for project, count in counts.items():
        print(f"{count:4}  {project}")


def cmd_analyze(args):
    sessions = pick_sessions(read_sessions(), args.project, args.last)
    if not sessions:
        sys.exit(f"No Claude Code sessions for {args.project}\n"
                 "See your folders with: projectale projects\n"
                 "Then run: projectale analyze --project <folder>")
    db = Storage(config.DB_PATH)
    try:
        for session in sessions:
            print(f"Analyzing: {session.title or session.id[:8]} ({session.started_at[:10]})…", flush=True)
            report = analyze(session, model=args.model)
            db.save_session(session)
            db.save_report(report)
            print(f"  findings: {len(report.findings)}, ideas: {len(report.tips)}")
    except LLMError as error:
        sys.exit(str(error))
    finally:
        db.close()
    print("Open the reports with: projectale dashboard")


def run_choice(name: str, code: str, samples: str, model: str) -> tuple | None:
    """Show a 3-option question. Returns (question, answer, verdict, feedback), or None to stop."""
    choice = exercises.ask_choice(name, code, samples, model=model)
    print("\n" + ui.wrap(choice.question) + "\n")
    for number, option in enumerate(choice.options, 1):
        print(ui.wrap(f"{number}) {option}", "    "))
    reply = ""
    while reply not in ("1", "2", "3", "?", "q"):
        reply = input("\n  1, 2, 3  (? = don't know, q = quit): ").strip().lower()
    if reply == "q":
        return None
    right = reply == str(choice.correct + 1)
    if right:
        print("\n  " + ui.color("✓ Right", ui.GREEN))
    else:
        print("\n  " + ui.color(f"✗ Right answer: {choice.correct + 1}", ui.RED))
    print(ui.wrap(choice.explanation))
    answer = "don't know" if reply == "?" else choice.options[int(reply) - 1]
    return choice.question, answer, "good" if right else "missed", choice.explanation


def run_open(name: str, code: str, samples: str, model: str) -> tuple | None:
    """A question answered in your own words (practice for explaining your code)."""
    question = exercises.ask_question(name, code, samples, model=model)
    print("\n" + ui.wrap(question))
    reply = input("\n  Your answer (empty to stop): ").strip()
    if not reply:
        return None
    verdict, feedback = exercises.check_answer(question, code, reply, model=model)
    mark = ui.color("✓", ui.GREEN) if verdict == "good" else ui.color(verdict, ui.CYAN)
    print(f"\n  {mark}\n{ui.wrap(feedback)}")
    return question, reply, verdict, feedback


def cmd_quiz(args):
    sessions = pick_sessions(read_sessions(), args.project, 5)
    files = exercises.edited_files(sessions, args.project)
    if not files:
        sys.exit("No code written by the AI was found in this folder's Claude Code sessions.\n"
                 "Run this in a project folder, or pass --project <folder>.")
    root = Path(args.project).resolve()
    # A few of the person's own messages, so the question comes in their language.
    samples = "\n".join([m.text[:150] for m in sessions[0].messages
                         if m.role == "user" and m.kind == "text" and not m.text.startswith(("/", "<"))][-4:])
    run = run_open if args.open else run_choice
    db = Storage(config.DB_PATH)
    try:
        for number in range(1, args.count + 1):
            used = {e.file for e in db.list_exercises() if e.project == str(root)}
            path = exercises.pick_file(files, used, root)
            name = path.relative_to(root).as_posix()
            print(ui.header(f"Question {number}/{args.count}", name), flush=True)
            result = run(name, exercises.read_code(path), samples, args.model)
            if result is None:
                break
            db.save_exercise(exercises.Exercise(
                datetime.now(timezone.utc).isoformat(timespec="seconds"), str(root), name, *result))
    except LLMError as error:
        sys.exit(str(error))
    except (KeyboardInterrupt, EOFError):
        print()
    finally:
        db.close()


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
            print(ui.header(f"Finding {number}/{len(todo)}",
                            ui.short(session.title or session.id[:8], 45)))
            print("\n  " + ui.color("You wrote", ui.DIM))
            print(ui.wrap(ui.short(session.messages[finding.message_index].text, 200)))
            print("\n  " + ui.color(names.get(finding.technique_id, finding.technique_id), ui.CYAN))
            print(ui.wrap(finding.problem))
            reply = ""
            while reply not in ("y", "n", "s", "q"):
                reply = input("\n  Is it right?  y = yes, n = no, s = skip, q = quit: ").strip().lower()
            if reply == "q":
                return
            if reply != "s":
                db.save_rating(session.id, finding, reply == "y")
    except (KeyboardInterrupt, EOFError):
        print()
    finally:
        rated = db.get_ratings()
        db.close()
        if rated:
            print(f"\nRight: {sum(rated.values())} of {len(rated)} rated findings.")
        else:
            print("Nothing rated yet. If there are no findings, run `python -m projectale analyze`.")


def cmd_dashboard(args):
    server = make_server(config.DB_PATH, args.port)
    url = f"http://127.0.0.1:{server.server_address[1]}"
    print(f"Dashboard: {url}  (Ctrl+C to stop)", flush=True)
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


def main():
    parser = argparse.ArgumentParser(prog="projectale", description="AI coach for vibe coding.")
    commands = parser.add_subparsers(required=True, metavar="command")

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

    p = commands.add_parser("rate", help="mark findings as right or wrong (measures accuracy)")
    p.set_defaults(run=cmd_rate)

    p = commands.add_parser("dashboard", help="open the local website with reports")
    p.add_argument("--port", type=int, default=8765)
    p.set_defaults(run=cmd_dashboard)

    # Consoles with a legacy encoding must not crash on unusual characters.
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")
    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()

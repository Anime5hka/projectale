"""Command line entry point. Run `projectale --help`."""
import argparse
import os
import sys
import webbrowser

from projectale import config
from projectale.adapters import claude_code
from projectale.analyzer import analyze
from projectale.dashboard import make_server
from projectale.llm import LLMError
from projectale.models import Session
from projectale.storage import Storage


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

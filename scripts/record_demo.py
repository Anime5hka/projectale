"""Record the model's answers for the offline demo (uses your Claude limits).

    PROJECTALE_LANG=ru python scripts/record_demo.py [questions]

Reviews every demo session and makes multiple-choice questions about the demo project,
saving each answer to projectale/demo_data/<lang>/answers.json. Run make_demo.py first.
"""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from projectale import config, demo, exercises, quiz  # noqa: E402
from projectale.analyzer import analyze  # noqa: E402
from projectale.sessions import read_sessions  # noqa: E402
from projectale.storage import Storage  # noqa: E402


def main(questions: int):
    demo.answers_file().unlink(missing_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        project = demo.start(Path(folder) / "demo", record=True)
        sessions = read_sessions()
        for session in sorted(sessions, key=lambda s: s.started_at):
            report = analyze(session)
            print(f"{session.title}: {len(report.findings)} findings, {len(report.tips)} tips")
        material = quiz.prepare(sessions, str(project))
        with Storage(config.DB_PATH) as db:
            for _ in range(questions):
                material.used.clear()  # the demo project has one file: ask about it again
                name, code, context, earlier, known = quiz.next_material(db, material)
                choice = exercises.ask_choice(name, code, material.samples, context=context, asked=earlier,
                                              known=known)
                material.asked.append(choice.question)
                print(f"  {name}: {choice.question}")
    print("Saved to", demo.answers_file())


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 8)

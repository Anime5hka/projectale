"""Reviewing new sessions from the dashboard. One review at a time: each session uses the person's limits."""
import secrets
import threading
from pathlib import Path

from projectale.analyzer import analyze
from projectale.llm import ask_claude, friendly
from projectale.models import Session
from projectale.storage import Storage


class BrowserAnalysis:
    def __init__(self, db_path: Path, model: str = "sonnet", ask=ask_claude):
        self.db_path, self.model, self.ask = db_path, model, ask
        self.lock = threading.Lock()
        self.state: dict | None = None  # the latest review, running or finished

    def start(self, project: str, todo: list[Session]) -> dict:
        with self.lock:
            if self.state and not self.state["finished"]:
                if self.state["project"] == project:
                    return {"job": self.state["id"]}
                return {"status": "busy"}
            self.state = {"id": secrets.token_urlsafe(12), "project": project, "total": len(todo),
                          "done": 0, "current": "", "error": "", "finished": False}
            threading.Thread(target=self._run, args=(self.state, todo), daemon=True).start()
            return {"job": self.state["id"]}

    def _run(self, state: dict, todo: list[Session]):
        try:
            with Storage(self.db_path) as db:
                for session in todo:
                    with self.lock:
                        state["current"] = session.title or session.id[:8]
                    report = analyze(session, model=self.model, ask=self.ask)
                    db.save_session(session)
                    db.save_report(report)
                    with self.lock:
                        state["done"] += 1
        except Exception as error:  # a report already saved stays saved
            with self.lock:
                state["error"] = friendly(error)
        finally:
            with self.lock:
                state["finished"] = True

    def poll(self, job_id: str) -> dict | None:
        with self.lock:
            state = self.state
            if not state or not secrets.compare_digest(state["id"], job_id):
                return None
            status = "error" if state["error"] else "done" if state["finished"] else "working"
            return {"status": status, "total": state["total"], "done": state["done"],
                    "current": state["current"], "message": state["error"]}

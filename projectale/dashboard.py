"""A local website with reports and progress. Listens on this computer only."""
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlparse

from projectale.models import SKILLS, Report, Session
from projectale.storage import Storage
from projectale.techniques import load_frameworks, load_techniques

# A technique counts as improved when it was flagged before,
# but not in this many of the latest analyzed sessions.
CLEAN_STREAK = 3

SKILL_NAMES = {"task_setting": "Task setting", "decomposition": "Decomposition",
               "verification": "Verification", "architecture": "Architecture"}
COLORS = {"task_setting": "#2a78d6", "decomposition": "#1baf7a",
          "verification": "#eda100", "architecture": "#8a5cd1"}

STYLE = """
body{font:16px/1.5 system-ui,sans-serif;max-width:820px;margin:32px auto;padding:0 16px;color:#1c1c1c}
a{color:#2a78d6} table{border-collapse:collapse;width:100%} td,th{text-align:left;padding:6px 8px;border-bottom:1px solid #ddd}
.bar{display:flex;height:16px;min-width:2px} .card{border:1px solid #ddd;border-radius:8px;padding:12px 16px;margin:12px 0}
.quote{white-space:pre-wrap;background:#f5f5f5;padding:8px;border-radius:6px} .key{display:inline-block;width:10px;height:10px;margin:0 4px 0 12px}
@media (prefers-color-scheme:dark){body{background:#161616;color:#e8e8e8}.quote{background:#242424}td,th,.card{border-color:#333}}
"""


def page(title: str, body: str) -> str:
    return (f"<!doctype html><meta charset='utf-8'><title>{escape(title)}</title>"
            f"<style>{STYLE}</style><h1>{escape(title)}</h1>{body}")


def analyzed_sessions(db: Storage) -> list[tuple[Session, Report]]:
    """Sessions that have a report, oldest first."""
    pairs = [(s, db.get_latest_report(s.id)) for s in db.list_sessions()]
    return [(s, r) for s, r in reversed(pairs) if r]


def technique_status(pairs: list[tuple[Session, Report]]) -> dict[str, tuple[int, str]]:
    """technique id -> (times flagged, "improved" or "practice")."""
    status = {}
    recent = {f.technique_id for _, r in pairs[-CLEAN_STREAK:] for f in r.findings}
    for _, report in pairs:
        for finding in report.findings:
            count = status.get(finding.technique_id, (0, ""))[0] + 1
            state = "practice" if finding.technique_id in recent else "improved"
            status[finding.technique_id] = (count, state)
    return status


def index_page(db: Storage) -> str:
    pairs = analyzed_sessions(db)
    if not pairs:
        return page("Projectale", "<p>No reports yet. Run <code>projectale analyze</code> "
                                  "in your project folder.</p>")
    techniques = {t.id: t for t in load_techniques()}
    biggest = max((len(r.findings) for _, r in pairs), default=0) or 1

    legend = "".join(f"<span class='key' style='background:{COLORS[s]}'></span>{SKILL_NAMES[s]}"
                     for s in SKILLS)
    rows = []
    for session, report in pairs:
        parts = "".join(
            f"<div title='{SKILL_NAMES.get(f.skill, '')}' style='width:{100 / biggest}%;"
            f"background:{COLORS.get(f.skill, '#999')};border-right:2px solid transparent;"
            f"background-clip:padding-box'></div>"
            for f in sorted(report.findings, key=lambda f: f.skill))
        rows.append(
            f"<tr><td>{escape(session.started_at[:10])}</td>"
            f"<td><a href='/session?id={quote(session.id)}'>{escape(session.title or session.id[:8])}</a></td>"
            f"<td style='width:40%'><div class='bar'>{parts}</div></td><td>{len(report.findings)}</td></tr>")

    progress = "".join(
        f"<tr><td>{escape(techniques[i].name if i in techniques else i)}</td><td>{count}</td>"
        f"<td>{'✅ improved' if state == 'improved' else '🔁 keep practicing'}</td></tr>"
        for i, (count, state) in technique_status(pairs).items())

    body = (f"<h2>Findings per session</h2><p>{legend}</p>"
            f"<table><tr><th>Date</th><th>Session</th><th>Findings by skill</th><th></th></tr>"
            f"{''.join(rows)}</table>"
            f"<h2>Techniques</h2><p>“Improved” means not flagged in the last {CLEAN_STREAK} "
            f"analyzed sessions.</p>"
            f"<table><tr><th>Technique</th><th>Times flagged</th><th>Status</th></tr>{progress}</table>")
    return page("Projectale", body)


def session_page(db: Storage, session_id: str) -> str | None:
    session = db.get_session(session_id)
    report = db.get_latest_report(session_id) if session else None
    if not report:
        return None
    techniques = {t.id: t for t in load_techniques()}
    cards = []
    for f in report.findings:
        t = techniques.get(f.technique_id)
        said = session.messages[f.message_index].text if f.message_index < len(session.messages) else ""
        link = (f"<a href='{escape(t.source)}' target='_blank' rel='noreferrer'>{escape(t.name)}</a>"
                if t else escape(f.technique_id))
        cards.append(
            f"<div class='card'><b>{SKILL_NAMES.get(f.skill, escape(f.skill))}</b> · {link}"
            f"<p>You wrote:</p><div class='quote'>{escape(said[:600])}</div>"
            f"<p>{escape(f.problem)}</p><p><b>Next time:</b></p>"
            f"<div class='quote'>{escape(f.advice)}</div></div>")
    frameworks = {f.id: f for f in load_frameworks()}
    ideas = []
    for tip in report.tips:
        framework = frameworks.get(tip.framework_id)
        said = session.messages[tip.message_index].text if tip.message_index < len(session.messages) else ""
        ideas.append(
            f"<div class='card'><b>{escape(framework.name if framework else tip.framework_id)}</b>"
            f"<p>{escape(framework.how if framework else '')}</p>"
            f"<p>You wrote:</p><div class='quote'>{escape(said[:600])}</div>"
            f"<p>{escape(tip.why)}</p><p><b>You could try:</b></p>"
            f"<div class='quote'>{escape(tip.example)}</div></div>")
    body = ("<p><a href='/'>← All sessions</a></p>"
            + ("".join(cards) or "<p>No problems found in this session.</p>")
            + ("<h2>💡 Ideas for next time</h2>" + "".join(ideas) if ideas else ""))
    return page(session.title or "Session report", body)


def make_server(db_path, port: int) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            # Refuse requests addressed to other host names (DNS rebinding).
            if self.headers.get("Host", "").split(":")[0] not in ("127.0.0.1", "localhost"):
                return self.send_error(403)
            url = urlparse(self.path)
            db = Storage(db_path)
            try:
                if url.path == "/":
                    html = index_page(db)
                elif url.path == "/session":
                    html = session_page(db, parse_qs(url.query).get("id", [""])[0])
                else:
                    html = None
            finally:
                db.close()
            if html is None:
                return self.send_error(404)
            data = html.encode("utf-8", errors="replace")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass  # keep the terminal quiet

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)

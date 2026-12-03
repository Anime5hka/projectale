"""A local website with reports and progress. Listens on this computer only."""
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

from projectale.models import SKILLS, Report, Session
from projectale.storage import Storage
from projectale.techniques import load_frameworks, load_techniques

SKILL_NAMES = {"task_setting": "Task setting", "decomposition": "Decomposition",
               "verification": "Verification", "architecture": "Architecture"}

STYLE_PATH = Path(__file__).with_name("dashboard.css")
SCRIPT_PATH = Path(__file__).with_name("dashboard.js")
# Only our own script may run, and nothing may be loaded from other sites.
CSP = "default-src 'none'; style-src 'unsafe-inline'; script-src 'self'"


NAV = (("/", "Progress"), ("/techniques", "Techniques"))


def page(title: str, body: str, current: str = "", subtitle: str = "") -> str:
    style = STYLE_PATH.read_text(encoding="utf-8")
    return ("<!doctype html><html lang='en'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width, initial-scale=1'>"
            f"<title>{escape(title)}</title><style>{style}</style>"
            "<script src='/app.js' defer></script></head><body>"
            "<header><div class='top'><a class='brand' href='/'>projectale<span aria-hidden='true'></span></a>"
            f"<nav>{''.join(nav_link(url, name, current) for url, name in NAV)}</nav></div></header>"
            f"<main><h1 dir='auto'>{escape(title)}</h1>"
            + (f"<p class='subtitle'>{escape(subtitle)}</p>" if subtitle else "")
            + f"{body}</main></body></html>")


def nav_link(url: str, name: str, current: str) -> str:
    mark = " aria-current='page'" if url == current else ""
    return f"<a href='{url}'{mark}>{name}</a>"


def analyzed_sessions(db: Storage) -> list[tuple[Session, Report]]:
    """Sessions that have a report, oldest first."""
    pairs = [(s, db.get_latest_report(s.id)) for s in db.list_sessions()]
    return [(s, r) for s, r in reversed(pairs) if r]


def technique_status(pairs: list[tuple[Session, Report]]) -> dict[str, tuple[int, int]]:
    """technique id -> (times flagged, analyzed sessions since the last time).

    Silence is not proof of learning (there may have been no occasion), so no "improved" verdict.
    """
    status = {}
    for number, (_, report) in enumerate(pairs):
        for finding in report.findings:
            count = status.get(finding.technique_id, (0, 0))[0] + 1
            status[finding.technique_id] = (count, len(pairs) - 1 - number)
    return status


def session_name(session: Session) -> str:
    return session.title or session.id[:8]


def session_link(session: Session) -> str:
    return f"/session?id={quote(session.id)}"


def skill_key(skill: str) -> str:
    return f"<span class='swatch' style='--key:var(--{escape(skill)})'></span>"


def next_step(pairs: list[tuple[Session, Report]]) -> str:
    """The one thing to try now: the first finding of the newest session that has any."""
    for session, report in reversed(pairs):
        if report.findings:
            finding = report.findings[0]
            t = {t.id: t for t in load_techniques()}.get(finding.technique_id)
            return (f"<section class='panel focus'><h2>Try this next</h2>"
                    f"<h3>{escape(t.name if t else finding.technique_id)}</h3>"
                    f"<p>{escape(t.summary if t else '')}</p>"
                    f"{quoted('Next time', finding.advice, 'better')}"
                    f"<p class='from'>From <a dir='auto' href='{session_link(session)}'>"
                    f"{escape(session_name(session))}</a></p></section>")
    return ""


def session_list(pairs: list[tuple[Session, Report]]) -> str:
    """Newest first. One mark per finding, colored by skill, so sessions can be compared."""
    totals = {s: sum(f.skill == s for _, r in pairs for f in r.findings) for s in SKILLS}
    legend = "".join(f"<li>{skill_key(s)}{SKILL_NAMES[s]} <b>{totals[s]}</b></li>" for s in SKILLS)
    rows = []
    for session, report in reversed(pairs):
        marks = "".join(f"<i style='--key:var(--{escape(f.skill)})' title='{escape(SKILL_NAMES.get(f.skill, f.skill))}'></i>"
                        for f in sorted(report.findings, key=lambda f: f.skill))
        count = len(report.findings)
        rows.append(
            f"<li><a href='{session_link(session)}'><span class='name' dir='auto'>{escape(session_name(session))}</span>"
            f"<time>{escape(session.started_at[:10])}</time>"
            f"<span class='marks' aria-hidden='true'>{marks}</span>"
            f"<span class='count'>{count} {'finding' if count == 1 else 'findings'}</span></a></li>")
    return f"<ul class='legend'>{legend}</ul><ul class='sessions panel'>{''.join(rows)}</ul>"


def since_text(sessions: int) -> str:
    if sessions == 0:
        return "Latest session"
    return f"{sessions} {'session' if sessions == 1 else 'sessions'} ago"


def technique_table(pairs: list[tuple[Session, Report]]) -> str:
    status = technique_status(pairs)
    if not status:
        return "<p class='muted'>No technique has been flagged yet.</p>"
    techniques = {t.id: t for t in load_techniques()}
    rows = "".join(
        f"<tr><td>{escape(techniques[i].name if i in techniques else i)}</td>"
        f"<td class='number'>{count}</td><td class='number'>{since_text(since)}</td></tr>"
        # Most recent first, then most frequent.
        for i, (count, since) in sorted(status.items(), key=lambda item: (item[1][1], -item[1][0])))
    return (f"<section class='panel'><div class='scroll'><table><tr><th scope='col'>Technique</th>"
            f"<th class='number' scope='col'>Times flagged</th>"
            f"<th class='number' scope='col'>Last flagged</th></tr>{rows}</table></div></section>")


VERDICT_NAMES = {"good": "Understood", "partial": "Partly", "missed": "Not yet"}


def exercise_section(db: Storage) -> str:
    done = db.list_exercises()
    if not done:
        return ("<h2>Exercises</h2><p class='muted'>Run <code>python -m projectale quiz</code> "
                "while the AI is working.</p>")
    good = sum(e.verdict == "good" for e in done)
    cards = "".join(
        f"<details><summary>{VERDICT_NAMES.get(e.verdict, escape(e.verdict))} · {escape(e.file)} · "
        f"<span dir='auto'>{escape(e.question)}</span></summary>"
        f"{quoted('Your answer', e.answer)}<p dir='auto'>{escape(e.feedback)}</p></details>"
        for e in done[:20])
    again_right, again = db.repeat_score()
    score = f"Understood {good} of {len(done)} on the first try."
    if again:
        score += f" Missed ones asked again later: {again_right} of {again}."
    return (f"<h2>Exercises</h2><section class='panel'>"
            f"<p class='label' style='margin-top:0'>{score}</p>{cards}</section>")


def techniques_page(db: Storage) -> str:
    """The whole technique base, grouped by skill."""
    status = technique_status(analyzed_sessions(db))
    techniques = load_techniques()
    sections = []
    for skill in SKILLS:
        items = []
        for t in (t for t in techniques if t.skill == skill):
            count = status.get(t.id, (0, 0))[0]
            flagged = f"<span class='chip'>flagged {count}×</span>" if count else ""
            items.append(
                f"<details><summary>{escape(t.name)} {flagged}</summary><p>{escape(t.summary)}</p>"
                f"<p class='label'>{escape(t.details)}</p>{quoted('Example', t.example)}"
                f"<p><a href='{escape(t.source)}' target='_blank' rel='noreferrer'>Read the source</a></p></details>")
        sections.append(f"<div data-skill='{skill}' data-name='{SKILL_NAMES[skill]}'>"
                        f"<h2><span class='swatch' style='--key:var(--{skill})'></span>{SKILL_NAMES[skill]}</h2>"
                        f"<section class='panel library'>{''.join(items)}</section></div>")
    return page("Techniques", "".join(sections), "/techniques",
                f"{len(techniques)} practices from Anthropic's documentation.")


def index_page(db: Storage) -> str:
    pairs = analyzed_sessions(db)
    if not pairs:
        return page("No reports yet", "<p>Run <code>python -m projectale analyze</code> "
                                      "in your project folder, then reload this page.</p>"
                                      + exercise_section(db), "/")
    totals = {"Sessions analyzed": len(pairs),
              "Findings": sum(len(r.findings) for _, r in pairs),
              "Ideas": sum(len(r.tips) for _, r in pairs)}
    ratings = db.get_ratings()
    if ratings:
        totals["Findings you confirmed"] = f"{sum(ratings.values())}/{len(ratings)}"
    stats = "".join(f"<div><dt>{name}</dt><dd>{value}</dd></div>" for name, value in totals.items())
    body = (f"<dl class='totals'>{stats}</dl>"
            f"{next_step(pairs)}"
            f"<h2>Sessions</h2>{session_list(pairs)}"
            f"<h2>Techniques</h2>{technique_table(pairs)}"
            f"{exercise_section(db)}")
    return page("Your progress", body, "/")


def quoted(label: str, text: str, kind: str = "") -> str:
    return f"<p class='label'>{label}</p><div class='quote {kind}' dir='auto'>{escape(text)}</div>"


def prompt_at(session: Session, index: int) -> str:
    text = session.messages[index].text if index < len(session.messages) else ""
    return text[:600] + ("…" if len(text) > 600 else "")


def finding_card(session: Session, finding, techniques: dict) -> str:
    t = techniques.get(finding.technique_id)
    title = escape(t.name if t else finding.technique_id)
    source = (f" · <a href='{escape(t.source)}' target='_blank' rel='noreferrer'>source</a>" if t else "")
    skill = SKILL_NAMES.get(finding.skill, escape(finding.skill))
    return (f"<article class='panel'><h3>{title}</h3>"
            f"<p class='meta'>{skill_key(finding.skill)}{skill}{source}</p>"
            f"{quoted('You wrote', prompt_at(session, finding.message_index))}"
            f"<p dir='auto'>{escape(finding.problem)}</p>"
            f"{quoted('Next time, version 1' if finding.alternative else 'Next time', finding.advice, 'better')}"
            + (quoted('Or version 2', finding.alternative, 'better') if finding.alternative else "")
            + "</article>")


def tip_card(session: Session, tip, frameworks: dict) -> str:
    f = frameworks.get(tip.framework_id)
    return (f"<article class='panel'><h3>{escape(f.name if f else tip.framework_id)}</h3>"
            f"<p class='meta'>{escape(f.how if f else '')}</p>"
            f"{quoted('You wrote', prompt_at(session, tip.message_index))}"
            f"<p dir='auto'>{escape(tip.why)}</p>"
            f"{quoted('You could try', tip.example, 'better')}</article>")


def session_page(db: Storage, session_id: str) -> str | None:
    session = db.get_session(session_id)
    report = db.get_latest_report(session_id) if session else None
    if not report:
        return None
    techniques = {t.id: t for t in load_techniques()}
    frameworks = {f.id: f for f in load_frameworks()}
    findings = "".join(finding_card(session, f, techniques) for f in report.findings)
    body = ("<h2>What could have gone better</h2>"
            + (findings or "<p>No problems found in this session.</p>"))
    if report.tips:
        body += "<h2>Ideas for next time</h2>" + "".join(tip_card(session, t, frameworks) for t in report.tips)
    return page(session_name(session), body, subtitle=session.started_at[:10])


def make_server(db_path, port: int) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            # Refuse requests addressed to other host names (DNS rebinding).
            if self.headers.get("Host", "").split(":")[0] not in ("127.0.0.1", "localhost"):
                return self.send_error(403)
            url = urlparse(self.path)
            if url.path == "/app.js":
                return self.reply(SCRIPT_PATH.read_bytes(), "text/javascript")
            db = Storage(db_path)
            try:
                if url.path == "/":
                    html = index_page(db)
                elif url.path == "/techniques":
                    html = techniques_page(db)
                elif url.path == "/session":
                    html = session_page(db, parse_qs(url.query).get("id", [""])[0])
                else:
                    html = None
            finally:
                db.close()
            if html is None:
                return self.send_error(404)
            self.reply(html.encode("utf-8", errors="replace"), "text/html")

        def reply(self, data: bytes, kind: str):
            self.send_response(200)
            self.send_header("Content-Type", f"{kind}; charset=utf-8")
            self.send_header("Content-Security-Policy", CSP)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass  # keep the terminal quiet

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)

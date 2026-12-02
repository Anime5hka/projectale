"""A local website with reports and progress. Listens on this computer only."""
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

from projectale.models import SKILLS, Report, Session
from projectale.storage import Storage
from projectale.techniques import load_frameworks, load_techniques

# A technique counts as improved when it was flagged before,
# but not in this many of the latest analyzed sessions.
CLEAN_STREAK = 3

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
            "<header><div class='top'><a class='brand' href='/'><span aria-hidden='true'></span>Projectale</a>"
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


def session_name(session: Session) -> str:
    return session.title or session.id[:8]


def chart(pairs: list[tuple[Session, Report]]) -> str:
    """One stacked bar per session, newest first. Bar length is the number of findings."""
    biggest = max(len(report.findings) for _, report in pairs) or 1
    legend = "".join(f"<li style='--key:var(--{s})'>{SKILL_NAMES[s]}</li>" for s in SKILLS)
    rows, table = [], []
    for session, report in reversed(pairs):
        counts = {s: sum(f.skill == s for f in report.findings) for s in SKILLS}
        bar = "".join(
            f"<span style='--key:var(--{s});width:{100 * n / biggest:.1f}%' "
            f"title='{SKILL_NAMES[s]}: {n}'></span>"
            for s, n in counts.items() if n)
        name = escape(session_name(session))
        date = escape(session.started_at[:10])
        rows.append(
            f"<li><div><a dir='auto' style='display:block' href='/session?id={quote(session.id)}'>{name}</a>"
            f"<time>{date}</time></div><div class='bar' aria-hidden='true'>{bar}</div>"
            f"<span class='count'>{len(report.findings)}</span></li>")
        table.append(f"<tr><td dir='auto'>{name}</td>"
                     + "".join(f"<td class='number'>{counts[s]}</td>" for s in SKILLS) + "</tr>")
    headers = "".join(f"<th class='number' scope='col'>{SKILL_NAMES[s]}</th>" for s in SKILLS)
    return (f"<section class='panel'><ul class='legend'>{legend}</ul><ul class='chart'>{''.join(rows)}</ul>"
            f"<details><summary>Show as table</summary><div class='scroll'><table>"
            f"<tr><th scope='col'>Session</th>{headers}</tr>{''.join(table)}</table></div></details></section>")


def technique_table(pairs: list[tuple[Session, Report]]) -> str:
    status = technique_status(pairs)
    if not status:
        return "<p class='muted'>No technique has been flagged yet.</p>"
    techniques = {t.id: t for t in load_techniques()}
    rows = "".join(
        f"<tr><td>{escape(techniques[i].name if i in techniques else i)}</td>"
        f"<td class='number'>{count}</td>"
        f"<td>{'Improved' if state == 'improved' else 'Keep practicing'}</td></tr>"
        # Most frequent first.
        for i, (count, state) in sorted(status.items(), key=lambda item: -item[1][0]))
    return (f"<section class='panel'><div class='scroll'><table><tr><th scope='col'>Technique</th>"
            f"<th class='number' scope='col'>Times flagged</th><th scope='col'>Status</th></tr>{rows}</table></div>"
            f"<p class='label'>Improved: not flagged in the last {CLEAN_STREAK} analyzed sessions.</p></section>")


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
    return (f"<h2>Exercises</h2><section class='panel'>"
            f"<p class='label' style='margin-top:0'>Understood {good} of {len(done)} answered.</p>{cards}</section>")


def skill_summary(pairs: list[tuple[Session, Report]]) -> str:
    """How many findings each skill has, as one bar per skill."""
    counts = {s: sum(f.skill == s for _, r in pairs for f in r.findings) for s in SKILLS}
    biggest = max(counts.values()) or 1
    rows = "".join(
        f"<li style='--key:var(--{s})'><span>{SKILL_NAMES[s]}</span>"
        f"<span class='track' aria-hidden='true'><span style='width:{100 * n / biggest:.1f}%'></span></span>"
        f"<span class='count'>{n}</span></li>"
        for s, n in counts.items())
    return f"<section class='panel'><ul class='skills'>{rows}</ul></section>"


def techniques_page(db: Storage) -> str:
    """The whole technique base, grouped by skill."""
    status = technique_status(analyzed_sessions(db))
    techniques = load_techniques()
    sections = []
    for skill in SKILLS:
        items = []
        for t in (t for t in techniques if t.skill == skill):
            count = status.get(t.id, (0, ""))[0]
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
            f"<h2>By skill</h2>{skill_summary(pairs)}"
            f"<h2>Findings per session</h2>{chart(pairs)}"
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
            f"<p class='meta'><span class='swatch' style='--key:var(--{escape(finding.skill)})'></span>{skill}{source}</p>"
            f"{quoted('You wrote', prompt_at(session, finding.message_index))}"
            f"<p dir='auto'>{escape(finding.problem)}</p>"
            f"{quoted('Next time', finding.advice, 'better')}</article>")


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

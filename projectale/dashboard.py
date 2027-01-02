"""A local website with reports and progress. Listens on this computer only."""
import json
import os
import re
import secrets
import sqlite3
import sys
from collections import Counter
from datetime import datetime, timezone
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

from projectale import (
    assumptions,
    consent,
    feedback,
    i18n,
    knowledge,
    profile,
    review,
    sources,
    technologies,
)
from projectale.browser_analysis import BrowserAnalysis
from projectale.i18n import count, t, word
from projectale.llm import ask_claude
from projectale.models import SKILLS, Report, Session, folder_key, local_day, repository
from projectale.quiz import BrowserQuiz, NoMaterial, meet
from projectale.sessions import (
    folder_sessions,
    new_sessions,
    project_list,
    read_sessions,
    same_folder,
)
from projectale.storage import Storage
from projectale.techniques import load_frameworks, load_techniques

STYLE_PATH = Path(__file__).with_name("dashboard.css")
SCRIPTS = {"/app.js": Path(__file__).with_name("dashboard.js"),
           "/graph.js": Path(__file__).with_name("graph.js")}
LOGO = Path(__file__).with_name("logo.svg").read_text(encoding="utf-8")
FONTS = {f"/fonts/{p.name}": p for p in Path(__file__).with_name("fonts").glob("*.woff2")}
# The text fonts load with the page, so the words don't jump when they arrive.
PRELOAD = {lang: "".join(f"<link rel='preload' as='font' type='font/woff2' crossorigin"
                         f" href='/fonts/geologica-{part}.woff2'>" for part in parts)
           for lang, parts in (("en", ("latin",)), ("ru", ("latin", "cyrillic")))}
# Only our own script may run, it may talk only to this server, and nothing is loaded from
# other sites. No other page may show it in a frame: an invisible one would let a site click
# "Allow" for the person.
CSP = ("default-src 'none'; style-src 'unsafe-inline'; script-src 'self'; connect-src 'self'; "
       "font-src 'self'; frame-ancestors 'none'")
# Replaced by the server with a secret per run, so other sites cannot send ratings.
TOKEN_SLOT = "%projectale-token%"
MAX_BODY = 2048
MAX_PROFILE = 65536  # the levels of every technology at once


class Server(ThreadingHTTPServer):
    # On Windows this option lets a second dashboard take the port of the first one, and either may
    # answer. Elsewhere it only allows a restart right after a stop.
    allow_reuse_address = os.name != "nt"

    def handle_error(self, request, client_address):
        # A page closed before its answer came is no error to show in the terminal.
        if not isinstance(sys.exc_info()[1], ConnectionError):
            super().handle_error(request, client_address)


def skill_name(skill: str) -> str:
    return t("skill_" + skill) if skill in SKILLS else escape(skill)


def techniques_by_id() -> dict:
    return {x.id: x for x in load_techniques(lang=i18n.LANG)}


def page(title: str, body: str, current: str = "", subtitle: str = "") -> str:
    style = STYLE_PATH.read_text(encoding="utf-8")
    nav = (("/", t("nav_progress")), ("/quiz", t("nav_quiz")), ("/knowledge", t("nav_knowledge")),
           ("/techniques", t("nav_techniques")))
    return (f"<!doctype html><html lang='{i18n.LANG}'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width, initial-scale=1'>"
            f"<meta name='projectale-token' content='{TOKEN_SLOT}'>"
            f"<title>{escape(title)}</title>{PRELOAD[i18n.LANG]}<style>{style}</style>"
            "<script src='/app.js' defer></script>"
            + ("<script src='/graph.js' type='module'></script>" if "class='map'" in body else "")
            + "</head><body>"
            "<header><div class='top'>"
            f"<a class='brand' href='/'>{LOGO}</a>"
            f"<nav>{''.join(nav_link(url, name, current) for url, name in nav)}</nav>"
            "</div></header>"
            + f"<main><h1 dir='auto'>{escape(title)}</h1>"
            + (f"<p class='subtitle'>{escape(subtitle)}</p>" if subtitle else "")
            + f"{body}</main>"
              f"<footer><a href='/feedback'>{t('nav_feedback')}</a></footer></body></html>")


def feedback_page(db: Storage, query: dict) -> str:
    """Write a comment, see everything that would be sent, then open GitHub. Nothing is sent from
    here: the person submits the issue themselves."""
    comment = query.get("comment", [""])[0][:4000]
    texts = query.get("texts", [""])[0] == "1" and bool(db.get_ratings())
    box = (f"<label class='label' for='comment'>{t('fb_comment_label')}</label>"
           "<textarea id='comment' name='comment' rows='5' dir='auto' maxlength='4000'>"
           f"{escape(comment)}</textarea>")
    if db.get_ratings():
        box += ("<label class='check'>"
                f"<input type='checkbox' name='texts' value='1'{' checked' if texts else ''}>"
                f" {t('fb_texts_label')}</label>")
    form = (f"<form class='panel feedback' method='get' action='/feedback'>{box}"
            f"<input type='hidden' name='preview' value='1'>"
            f"<button class='primary' type='submit'>{t('fb_preview')}</button></form>")
    if "preview" not in query:
        return page(t("nav_feedback"), form, "/feedback", t("fb_subtitle"))
    report = feedback.build(db, comment, texts)
    url, filled = feedback.issue_url(report)
    shown = (f"<section class='panel'><h2>{t('fb_everything')}</h2>"
             f"<pre class='quote report' dir='auto'>{escape(report)}</pre>"
             f"<p class='warning'>{t('fb_public')}</p>"
             + ("" if filled else f"<p>{t('fb_too_long_page')}</p>")
             + f"<a class='primary button' href='{escape(url)}' target='_blank'"
             " rel='noopener noreferrer'>"
             f"{t('fb_open_page')}</a><p class='muted'>{t('fb_check')}</p></section>")
    return page(t("nav_feedback"), shown + form, "/feedback", t("fb_subtitle"))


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
            times = status.get(finding.technique_id, (0, 0))[0] + 1
            status[finding.technique_id] = (times, len(pairs) - 1 - number)
    return status


def session_name(session: Session) -> str:
    return session.title or session.id[:8]


def session_link(session: Session) -> str:
    return f"/session?id={quote(session.id)}"


SHOWN = 5  # rows of a list on the progress page; the rest is one click away
SHOWN_TOPICS = 30  # rows of the table on the knowledge page, the weak ones first


def rows(items: list[str]) -> str:
    """A list of rows, the first ones open. One hidden row isn't worth a click, so it is shown."""
    shown = len(items) if len(items) <= SHOWN + 1 else SHOWN
    first, rest = ("".join(f"<li>{x}</li>" for x in part)
                   for part in (items[:shown], items[shown:]))
    return f"<ul class='rows'>{first}</ul>" + (
        f"<details class='rest'><summary>{t('show_rest', count=len(items) - shown)}</summary>"
        f"<ul class='rows'>{rest}</ul></details>" if rest else "")


def next_step(pairs: list[tuple[Session, Report]]) -> str:
    """The one thing to try now: the first finding of the newest session that has any."""
    for session, report in reversed(pairs):
        if report.findings:
            finding = report.findings[0]
            x = techniques_by_id().get(finding.technique_id)
            return (f"<section class='focus'><h2>{t('try_next')}</h2>"
                    f"<h3>{escape(x.name if x else finding.technique_id)}</h3>"
                    f"<p>{escape(x.summary if x else '')}</p>"
                    f"<div class='quote better' dir='auto'>{escape(finding.advice)}</div>"
                    f"<p class='from'>{t('from')} <a dir='auto' href='{session_link(session)}'>"
                    f"{escape(session_name(session))}</a></p></section>")
    return ""


def legend(totals: dict[str, int], chart: str) -> str:
    # The squares are the key to the columns, so without them they would mean nothing.
    return "".join((f"<li><span class='swatch {s}'></span>" if chart else "<li>")
                   + f"{skill_name(s)} <b>{totals[s]}</b></li>" for s in SKILLS)


def session_list(pairs: list[tuple[Session, Report]], chart: str = "") -> str:
    """Newest first."""
    totals = {s: sum(f.skill == s for _, r in pairs for f in r.findings) for s in SKILLS}
    key = ""
    if any(totals.values()):  # four zeros and an empty chart say nothing
        key = f"<ul class='legend'>{legend(totals, chart)}</ul>{chart}"
        if chart and len(pairs) > CHART_SESSIONS:
            key += f"<p class='muted'>{t('chart_latest', count=CHART_SESSIONS)}</p>"
    return key + rows([
        f"<a class='row' href='{session_link(session)}'>"
        f"<span class='name' dir='auto'>{escape(session_name(session))}</span>"
        f"<time>{escape(local_day(session.started_at))}</time>"
        f"<span class='count'>{found(report)}</span></a>"
        for session, report in reversed(pairs)])


def found(report: Report) -> str:
    """'3 findings, 1 idea': an idea is there also when nothing was wrong."""
    parts = [count(len(items), key) for items, key in
             ((report.findings, "finding"), (report.tips, "idea")) if items]
    return ", ".join(parts) or t("no_findings")


CHART_SESSIONS = 20  # the latest ones: more would make the columns too thin to read
CHART_HEIGHT, BAR, GAP, LEFT, TOP, BOTTOM, PLOT = 140, 20, 2, 28, 8, 26, 760


def findings_chart(pairs: list[tuple[Session, Report]]) -> str:
    """Findings per session, oldest to newest, stacked by skill. The session list below is its
    table."""
    pairs = pairs[-CHART_SESSIONS:]
    if len(pairs) < 3:
        return ""
    counts = [[sum(f.skill == skill for f in r.findings) for skill in SKILLS] for _, r in pairs]
    top = max(max(sum(c) for c in counts), 1)
    step = max(1, -(-top // 4))  # about four clean ticks
    top = -(-top // step) * step
    unit = CHART_HEIGHT / top
    slot = max(BAR + 8, min(72, PLOT / len(pairs)))  # the columns spread over the page width
    width = LEFT + slot * len(pairs)
    base = TOP + CHART_HEIGHT
    parts = []
    for value in range(0, top + 1, step):
        y = base - value * unit
        parts.append(f"<line class='grid' x1='{LEFT}' x2='{width}' y1='{y:.1f}' y2='{y:.1f}'/>"
                     f"<text class='tick' x='{LEFT - 6}' y='{y + 4:.1f}' text-anchor='end'>"
                     f"{value}</text>")
    for number, ((session, report), column) in enumerate(zip(pairs, counts)):
        x = LEFT + number * slot + (slot - BAR) / 2
        y = base
        segments = []
        for skill, n in zip(SKILLS, column):
            if n:
                height = n * unit - (GAP if segments else 0)  # the gap sits between segments
                y -= n * unit
                segments.append(f"<rect class='seg {skill}' x='{x:.1f}' y='{y:.1f}'"
                                f" width='{BAR}' height='{height:.1f}'/>")
        # Read out in full: the colors say nothing to a screen reader.
        label = (f"{session_name(session)}, {local_day(session.started_at)}: "
                 + (", ".join(f"{skill_name(s)} {n}" for s, n in zip(SKILLS, column) if n)
                    or count(0, "finding")))
        parts.append(
            f"<a class='bar' href='{session_link(session)}'"
            f" data-title='{escape(session_name(session))}'"
            f" data-date='{escape(local_day(session.started_at))}'"
            f" data-counts='{','.join(map(str, column))}'"
            f" aria-label='{escape(label)}'><title>{escape(label)}</title>"
            f"<rect class='hit' x='{LEFT + number * slot:.1f}' y='{TOP}' width='{slot:.1f}'"
            f" height='{CHART_HEIGHT}'/>"
            + "".join(segments) + "</a>")
    first, last = local_day(pairs[0][0].started_at), local_day(pairs[-1][0].started_at)
    parts.append(f"<text class='tick' x='{LEFT}' y='{base + 20}'>{escape(first)}</text>")
    if last != first:  # sessions of one day: one date is enough
        parts.append(f"<text class='tick' x='{width}' y='{base + 20}' text-anchor='end'>"
                     f"{escape(last)}</text>")
    names = "|".join(skill_name(s) for s in SKILLS)
    return (f"<figure class='chart' data-skills='{names}' data-skill-keys='{'|'.join(SKILLS)}'>"
            f"<svg viewBox='0 0 {width} {base + BOTTOM}' style='max-width:{width:.0f}px'"
            f" role='group' aria-label='{t('chart_label')}'>{''.join(parts)}</svg></figure>")


def since_text(sessions: int) -> str:
    if sessions == 0:
        return t("latest_session")
    return t("sessions_ago", count=count(sessions, "session_ago"))


def technique_list(pairs: list[tuple[Session, Report]]) -> str:
    status = technique_status(pairs)
    if not status:
        return f"<p class='muted'>{t('none_flagged')}</p>"
    techniques = techniques_by_id()
    return rows([
        f"<a class='row' href='/techniques#{technique_anchor(i)}'>"
        f"<span class='name'>{escape(techniques[i].name if i in techniques else i)}</span>"
        f"<span class='when'>{since_text(since)}</span>"
        f"<span class='count'>{t('flagged_times', count=times)}</span></a>"
        # Most recent first, then most frequent.
        for i, (times, since) in sorted(status.items(),
                                        key=lambda item: (item[1][1], -item[1][0]))])


def with_code(text: str) -> str:
    """Escaped, with `code` as code, like withCode() in dashboard.js."""
    return re.sub(r"`([^`\n]+)`", r"<code>\1</code>", escape(text))


def question_file(file: str, question: str, subjects: set[str]) -> str:
    """No file next to a question about Git or Docker: it is not about the code of that file."""
    return f"<span class='file'>{'' if question in subjects else escape(file)}</span>"


def exercise_section(db: Storage, project: str | None = None) -> str:
    project = project and repository(project)
    done = [e for e in db.list_exercises() if not project or same_folder(e.project, project)]
    if not done:
        return (f"<h2>{t('exercises')}</h2><p class='muted'>"
                + t("exercises_empty", link=f"<a href='/quiz'>{t('nav_quiz')}</a>") + "</p>")
    good = sum(e.verdict == "good" for e in done)
    subjects = db.questions_about(technologies.NO_FILE)
    later = {name: review.later(db, name) for name in {e.project for e in done[:20]}}
    now = datetime.now(timezone.utc)

    def then(e) -> str:
        right = later[e.project][1].get(e.question)
        if right is None or right == (e.verdict == "good"):  # nothing new
            return ""
        return t("then_right" if right else "then_missed")

    def comes(e) -> str:
        due = later[e.project][0].get(e.question)
        if not due:
            return ""
        due = datetime.fromisoformat(due)
        when = t("comes_next") if due <= now else t("comes_on", date=due.astimezone().date())
        return f"<p class='muted'>{when}</p>"

    cards = rows([
        "<details><summary class='row'>"
        f"<span class='name' dir='auto'>{with_code(e.question)}</span>"
        f"{question_file(e.file, e.question, subjects)}<span class='count'>"
        + (t('verdict_' + e.verdict) if e.verdict in ('good', 'partial', 'guessed', 'missed')
           else escape(e.verdict)) + then(e)
        + f"</span></summary>{quoted(t('your_answer_label'), e.answer.replace('`', ''))}"
          f"<p dir='auto'>{with_code(e.feedback)}</p>{comes(e)}</details>"
        for e in done[:20]])
    again_right, again = db.repeat_score(project)
    score = t("ex_score", good=good, count=len(done))
    if again:
        score += t("ex_repeat", right=again_right, count=again)
    return f"<h2>{t('exercises')}</h2><p class='muted'>{score}</p>{cards}"


def technique_anchor(technique_id: str) -> str:
    return "technique-" + quote(technique_id)


def techniques_page(db: Storage) -> str:
    """The whole technique base, grouped by skill."""
    status = technique_status(analyzed_sessions(db))
    techniques = load_techniques(lang=i18n.LANG)
    sections = []
    for skill in SKILLS:
        items = []
        for x in (x for x in techniques if x.skill == skill):
            times = status.get(x.id, (0, 0))[0]
            flagged = (f"<span class='count'>{t('flagged_times', count=times)}</span>"
                       if times else "")
            items.append(
                f"<details id='{technique_anchor(x.id)}'>"
                f"<summary class='row'><span class='name'>{escape(x.name)}</span>"
                f"{flagged}</summary>"
                f"<p>{escape(x.summary)}</p>"
                f"<p class='label'>{escape(x.details)}</p>{quoted(t('example'), x.example)}"
                f"<p><a href='{escape(x.source)}' target='_blank' rel='noreferrer'>"
                f"{t('read_source')}</a></p></details>")
        sections.append(f"<div data-skill='{skill}' data-name='{skill_name(skill)}'>"
                        f"<h2>{skill_name(skill)}</h2>"
                        f"<section class='panel library'>{''.join(items)}</section></div>")
    return page(t("nav_techniques"), "".join(sections), "/techniques",
                t("practices_count", count=count(len(techniques), "practice")))


CURRENT = " aria-current='page'"


def project_filter(pairs: list[tuple[Session, Report]], chosen: str | None) -> str:
    """Links to one project's progress, shown when there is more than one."""
    # One link per folder, however its path was written (C:\x and c:/x)
    newest = {}
    for session, _ in reversed(pairs):
        project = repository(session.project)  # all its worktrees are one project
        newest.setdefault(folder_key(project), project)
    projects = list(newest.values())
    if len(projects) < 2:
        return ""
    names = [Path(p).name or p for p in projects]
    # Two folders of one name are told apart by the folder above them.
    links = [("/", t("all_projects"), not chosen)] + [
        (f"/?project={quote(p)}", "/".join(Path(p).parts[-2:]) if names.count(name) > 1 else name,
         bool(chosen) and same_folder(p, chosen)) for p, name in zip(projects, names)]
    return ("<nav class='filters projects' aria-label='" + t("all_projects") + "'>"
            + "".join(f"<a class='filter' href='{escape(url)}'{CURRENT if on else ''}"
                      f" dir='auto'>{escape(name)}</a>" for url, name, on in links) + "</nav>")


UNSAID_SHOWN = 5


def plan_sessions(db: Storage, every: list[tuple[Session, Report]], project: str | None,
                  start: str | None, read=folder_sessions) -> list[Session]:
    """The sessions whose plan blocks the progress page counts: the chosen project's, or those of
    every project Projectale knows (reviewed, allowed, or the folder the dashboard was started in).
    Only their own log folders are read, and parsed logs are kept between visits."""
    if project:
        known = [project] + [s.project for s, _ in every
                             if same_folder(repository(s.project), project)]
    else:
        known = [s.project for s, _ in every] + db.allowed_projects() + [start or ""]
    folders = {folder_key(p): p for p in reversed(known) if p}
    return list({s.id: s for p in folders.values() for s in read(p)}.values())


def unsaid_section(sessions: list[Session]) -> str:
    """What the person's tasks most often leave to Claude, from its "I'm assuming" lines in plan
    mode."""
    blocks, counts = assumptions.unsaid(sessions)
    if not blocks:
        return f"<p class='muted unsaid-off'>{t('unsaid_off')}</p>"
    if not counts:
        return (f"<section class='panel unsaid'><h2>{t('unsaid_title')}</h2>"
                f"<p class='muted'>{t('unsaid_none', count=blocks)}</p></section>")
    order = list(assumptions.BUCKETS)
    ranked = sorted(counts, key=lambda kind: (kind == "other", -counts[kind], order.index(kind)))
    shown = ranked[:UNSAID_SHOWN]
    techniques = techniques_by_id()
    items = []
    for kind in shown:
        tid = assumptions.BUCKETS[kind][0]
        name = techniques[tid].name if tid in techniques else tid
        items.append(f"<li><b class='number'>{counts[kind]}</b> {t('unsaid_' + kind)}"
                     f" <a href='/techniques#{technique_anchor(tid)}'>{escape(name)}</a></li>")
    return (f"<section class='panel unsaid'><h2>{t('unsaid_title')}</h2>"
            f"<p class='muted'>{t('unsaid_how', count=blocks)}</p>"
            f"<ul>{''.join(items)}</ul></section>")


def index_page(db: Storage, project: str | None = None, start: str | None = None, read=None) -> str:
    """start: the folder the dashboard was started in; read: the sessions of one folder.
    The server passes folder_sessions; without it no logs are read, so the page stays a function
    of the database."""
    every = analyzed_sessions(db)
    project = project and repository(project)
    pairs = [(s, r) for s, r in every
             if not project or same_folder(repository(s.project), project)]
    unsaid = unsaid_section(plan_sessions(db, every, project, start, read or (lambda folder: [])))
    if not every:
        return page(t("your_progress"), f"<p>{t('no_reports_text')}</p>" + NEW_SESSIONS
                                     + unsaid + weak_concepts(db) + exercise_section(db), "/")
    numbers = {"reviewed": len(pairs), "finding": sum(len(r.findings) for _, r in pairs),
               "idea": sum(len(r.tips) for _, r in pairs)}
    totals = {word(number, key): number for key, number in numbers.items()}
    ids = {s.id for s, _ in pairs}
    ratings = {key: value for key, value in db.get_ratings().items() if key[0] in ids}
    if ratings:
        totals[t("confirmed")] = f"{sum(ratings.values())}/{len(ratings)}"
    stats = ", ".join(f"{value} {name}" for name, value in totals.items() if value)
    body = (f"{project_filter(every, project)}{NEW_SESSIONS}"
            f"{next_step(pairs)}<div class='pair'>{unsaid}{weak_concepts(db)}</div>"
            f"<h2>{t('sessions')}</h2>{session_list(pairs, findings_chart(pairs))}"
            f"<h2>{t('techniques')}</h2>{technique_list(pairs)}"
            f"{exercise_section(db, project)}")
    return page(t("your_progress"), body, "/", stats)


def concept_id(number: int) -> str:
    """Anchor of a concept's row; by position, so names from the model never reach an id."""
    return f"concept-{number + 1}"


def level_key(level: str) -> str:
    """The level's mark, the same as on the map: a ring, a dot, a dot in its light."""
    marks = {"weak": "<circle class='ring' cx='8' cy='8' r='3.5'/>",
             "new": "<circle cx='8' cy='8' r='2'/>",
             "learning": "<circle cx='8' cy='8' r='3'/>",
             "strong": "<circle class='light' cx='8' cy='8' r='7.5'/>"
                       "<circle cx='8' cy='8' r='3.5'/>"}
    return (f"<svg class='level-key {level}' viewBox='0 0 16 16' aria-hidden='true'>"
            f"{marks[level]}</svg>")


def icon(path: str) -> str:
    return f"<svg viewBox='0 0 16 16' aria-hidden='true'><path d='{path}'/></svg>"


ICONS = {
    "in": icon("M8 3v10M3 8h10"),
    "out": icon("M3 8h10"),
    "fit": icon("M8 5.5a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5M8 1v2.5M8 12.5V15M1 8h2.5M12.5 8H15"),
    "full": icon("M2.5 6V2.5H6M10 2.5h3.5V6M13.5 10v3.5H10M6 13.5H2.5V10"),
}


def area_name(area: str) -> str:
    return escape(i18n.area(area)) if area else t("area_other")


def knowledge_map(items: list, ahead: list) -> str:
    """The frame of the map; graph.js draws it from the rows of the table below."""
    filters = "".join(
        f"<button type='button' data-only='{level}' aria-pressed='false'>{level_key(level)}"
        f"{t('level_' + level)} <b>{sum(c.level == level for c in items)}</b></button>"
        for level in knowledge.LEVELS)
    if ahead:
        filters += (f"<button type='button' data-only='new' aria-pressed='false'>"
                    f"{level_key('new')}{t('level_new')} <b>{len(ahead)}</b></button>")
    tools = "".join(f"<button type='button' data-act='{act}' aria-label='{t('map_' + act)}'"
                    f" title='{t('map_' + act)}'>{drawing}</button>"
                    for act, drawing in ICONS.items())
    return (f"<figure class='map' data-close='{t('map_close')}' data-near='{t('map_near')}'"
            f" data-small='{t('map_small')}'>"
            f"<div class='map-bar'><input type='search' placeholder='{t('map_search')}'"
            f" aria-label='{t('map_search')}'><output data-none='{t('map_none')}'"
            f" data-found='{t('map_found')}'></output><div class='map-levels'>{filters}"
            f"<span class='map-line'>{t('map_line')}</span></div></div>"
            f"<div class='map-view'><canvas tabindex='0' role='img' aria-label='{t('map_label')}'>"
            f"</canvas><div class='map-tools'>{tools}</div>"
            "<aside class='map-card' aria-live='polite' hidden></aside></div></figure>")


def ties(topic, ids: dict[str, str]) -> str:
    """What the map ties a topic to, of what stands on it: the topics it builds on, and those of
    other technologies it meets in practice. A concept of the model's own has no ties: which ones
    it was asked next to says nothing about its meaning."""
    after, near = (topic.after, sources.near().get(topic.name, ())) if topic else ((), ())
    return "".join(f" data-{key}='{' '.join(ids[name] for name in names if name in ids)}'"
                   for key, names in (("after", after), ("near", near)))


def read_link(topic) -> str:
    return (f"<a href='{escape(topic.link)}' target='_blank' rel='noreferrer'>"
            f"{escape(topic.source)}</a>") if topic else ""


def words(topic) -> str:
    """What else the map finds a topic by: its technology and its other names."""
    if not topic:
        return " data-words=''"
    names = (topic.subject, i18n.technology(topic.subject), topic.name, topic.ru, *topic.also)
    return f" data-words='{escape(' '.join(dict.fromkeys(names)))}'"


def topic_ids(items: list, ahead: list) -> dict[str, str]:
    return {**{t.name: f"topic-{n}" for n, t in enumerate(ahead, 1)},
            **{c.name: concept_id(n) for n, c in enumerate(items) if sources.find(c.name, c.area)}}


def concept_table(items: list, ids: dict[str, str]) -> str:
    rows = []
    for number, c in enumerate(items):
        topic = sources.find(c.name, c.area)
        places = list(reversed(c.files))  # latest first
        names = [file for _, file in places]
        # The same file name in two projects is told apart by the project's folder.
        files = ", ".join(
            f"<span title='{escape(project)}' dir='auto'>"
            f"{escape((Path(project).name + '/' if names.count(file) > 1 else '') + file)}</span>"
            for project, file in places[:4])
        if len(places) > 4:
            files += f" +{len(places) - 4}"
        rows.append(
            f"<tr id='{concept_id(number)}' data-level='{c.level}' data-area='{escape(c.area)}'"
            f" data-area-name='{area_name(c.area)}'"
            f" data-first='{escape(c.times[0])}' data-answers='{len(c.scores)}'"
            f"{words(topic)}{ties(topic, ids)}>"
            f"<td dir='auto'>{escape(sources.title(c.name, c.area))}</td>"
            f"<td class='level'>{level_key(c.level)}{t('level_' + c.level)}</td>"
            f"<td class='number'>{len(c.scores)}</td>"
            f"<td class='number'>{round(c.value * 100)}%</td>"
            f"<td><time>{escape(local_day(c.last))}</time></td>"
            f"<td dir='auto'>{area_name(c.area)}</td>"
            f"<td class='files'>{files}</td>"
            f"<td>{read_link(topic)}</td></tr>")
    head = "".join(f"<th scope='col' class='number'>{t(key)}</th>"
                   if key in ("col_answers", "col_recent")
                   else f"<th scope='col'>{t(key)}</th>"
                   for key in ("col_concept", "col_level", "col_answers", "col_recent",
                               "col_last_answer", "col_area", "col_files", "map_read"))
    shown = len(rows) if len(rows) <= SHOWN_TOPICS + 1 else SHOWN_TOPICS
    first, rest = (f"<div class='scroll'><table class='concepts' data-card='5 2 3 4 6 7'>"
                   f"<tr>{head}</tr>{''.join(part)}</table></div>"
                   for part in (rows[:shown], rows[shown:]))
    return f"<section class='panel'>{first}" + (
        f"<details class='rest'><summary>{t('show_rest', count=len(rows) - shown)}</summary>"
        f"{rest}</details>" if len(rows) > shown else "") + "</section>"


def ahead_table(ahead: list, ids: dict[str, str]) -> str:
    """The topics nobody asked about yet: the map draws them too."""
    if not ahead:
        return ""
    rows = "".join(
        f"<tr id='{ids[x.name]}' data-level='new' data-area='{escape(x.area)}'"
        f" data-area-name='{area_name(x.area)}' data-first='~' data-answers='0'"
        f"{words(x)}{ties(x, ids)}>"
        f"<td>{escape(sources.title(x.name, x.area))}</td><td>{t('difficulty_' + x.level)}</td>"
        f"<td>{area_name(x.area)}</td>"
        f"<td>{escape(', '.join(sources.title(name) for name in x.after))}</td>"
        f"<td>{read_link(x)}</td></tr>" for x in ahead)
    head = "".join(f"<th scope='col'>{t(key)}</th>" for key in (
        "col_concept", "col_topic_level", "col_area", "col_after", "map_read"))
    return (f"<details class='panel ahead'><summary>{t('ahead_title', count=len(ahead))}</summary>"
            f"<p class='muted'>{t('ahead_how')}</p><div class='scroll'>"
            f"<table class='concepts' data-card='2 1 3 4'><tr>{head}</tr>{rows}</table></div>"
            "</details>")


def topics_ahead(db: Storage) -> list:
    try:
        mine = profile.load(db.path.parent)
    except profile.ProfileError:
        return []  # the form below the map says what is wrong
    levels = {name: entry["level"] for name, entry in mine["technologies"].items()} if mine else {}
    asked = {(concept, area) for concept, area, *_ in db.knowledge()}
    return sources.ahead(levels, sources.touched(asked))


def direction_links() -> str:
    """The map has only the person's technologies, so this leads to everything besides them."""
    return (f"<section class='directions'><h2>{t('directions_title')}</h2><p class='muted'>"
            f"{t('directions_how', count=len(sources.topics()))}</p>{direction_nav()}</section>")


def direction_nav() -> str:
    links = "".join(f"<a class='filter' href='/topics#{direction_id(name)}'>"
                    f"{escape(sources.direction(name))}</a>" for name in sources.directions())
    return f"<nav class='filters' aria-label='{t('directions_title')}'>{links}</nav>"


def direction_id(name: str) -> str:
    return name.lower().replace(" ", "-").replace(",", "")


def topics_link(direction: str, subject: str) -> str:
    return f"/topics?direction={quote(direction)}&amp;technology={quote(subject)}"


def topics_page(db: Storage, query: dict) -> str | None:
    """The whole list: directions with their technologies, or the topics of one technology."""
    levels = {c.name: c.level for c in knowledge.concepts(db.knowledge())
              if sources.find(c.name, c.area)}
    subject = query.get("technology", [""])[0]
    if subject:
        return subject_page(subject, query.get("direction", [""])[0], levels)

    def technology(direction: str, name: str) -> str:
        topics = sources.own(name)
        asked = sum(topic.name in levels for topic in topics)
        count = t("topics_done", asked=asked, total=len(topics)) if asked else len(topics)
        return (f"<li><a href='{topics_link(direction, name)}'>{escape(i18n.technology(name))}</a>"
                f" <span class='muted'>{count}</span></li>")

    body = direction_nav() + "".join(
        f"<section id='{direction_id(name)}'><h2>{escape(sources.direction(name))}</h2>"
        f"<ul class='subjects'>{''.join(technology(name, s) for s in subjects)}</ul></section>"
        for name, subjects in sources.directions().items())
    subjects = {s for found in sources.directions().values() for s in found}
    return page(t("topics_title"), body, "/knowledge",
                t("topics_subtitle", count=len(sources.topics()), subjects=len(subjects)))


def subject_page(subject: str, direction: str, levels: dict[str, str]) -> str | None:
    """The topics of one technology, easy ones first, and the technologies next to it."""
    within = [name for name, subjects in sources.directions().items() if subject in subjects]
    if not within:
        return None
    direction = direction if direction in within else within[0]

    def row(topic) -> str:
        level = levels.get(topic.name)
        known = (f"<span class='level'>{level_key(level)}{t('level_' + level)}</span>"
                 if level else "")
        after = ", ".join(sources.title(name) for name in topic.after)
        after = f"<small>{t('builds_on', names=escape(after))}</small>" if after else ""
        return (f"<li><div>{escape(sources.title(topic.name, topic.area))} {known}{after}</div>"
                f"{read_link(topic)}</li>")

    title = escape(sources.direction(direction))
    near = "".join(f"<a class='filter' href='{topics_link(direction, name)}'"
                   f"{CURRENT if name == subject else ''}>{escape(i18n.technology(name))}</a>"
                   for name in sources.directions()[direction])
    body = (f"<p><a href='/topics#{direction_id(direction)}'>{t('topics_all')}</a></p>"
            f"<nav class='filters' aria-label='{title}'>{near}</nav>")
    for difficulty in technologies.DIFFICULTIES:
        rows = "".join(row(x) for x in sources.own(subject) if x.level == difficulty)
        if rows:
            body += f"<h2>{t('topics_' + difficulty)}</h2><ul class='topic-list'>{rows}</ul>"
    return page(i18n.technology(subject), body, "/knowledge", sources.direction(direction))


def knowledge_page(db: Storage) -> str:
    """Every project: the knowledge belongs to the person, not to one project."""
    items = knowledge.concepts(db.knowledge())
    if not items:
        return page(t("nav_knowledge"), sure_but_wrong(db) + "<p class='muted'>"
                    + t("knowledge_empty", link=f"<a href='/quiz'>{t('nav_quiz')}</a>") + "</p>"
                    + profile_form(db, items) + direction_links(), "/knowledge")
    ahead = topics_ahead(db)
    ids = topic_ids(items, ahead)
    body = (f"{knowledge_map(items, ahead)}{direction_links()}{sure_but_wrong(db)}"
            f"<h2>{t('concepts_weak_first')}</h2><p class='muted'>{t('knowledge_how')}</p>"
            f"{concept_table(items, ids)}{ahead_table(ahead, ids)}{profile_form(db, items)}")
    return page(t("nav_knowledge"), body, "/knowledge", t("knowledge_subtitle"))


def topics_cell(items: list, technology: str) -> str:
    """How far the person is in the topics of a technology. The bright part is known well."""
    done = knowledge.progress(items, technology)
    if not done:
        return "<td></td>"
    known, asked, total = done
    return (f"<td class='topics'>{t('topics_done', asked=asked, total=total)}"
            f"<span class='track'><i style='width:{100 * known / total:.0f}%'></i>"
            f"<i style='width:{100 * (asked - known) / total:.0f}%'></i></span>"
            + (f"<small>{t('topics_known', known=known)}</small>" if known else "") + "</td>")


def profile_form(db: Storage, items: list) -> str:
    """The person's level in every technology, which they can change, and what it rests on."""
    try:
        mine = profile.load(db.path.parent)
    except profile.ProfileError as error:
        return (f"<section class='panel'><h2>{t('technologies_title')}</h2>"
                f"<p class='warning'>{escape(str(error))}</p></section>")
    if not mine:
        return ""
    counts = Counter(name for name, _ in db.technology_answers())

    def concepts(entry: dict, key: str) -> str:  # latest first
        return escape(", ".join(sources.title(c) for c in entry.get(key, [])[:-6:-1]))

    rows = "".join(
        f"<tr><td>{escape(i18n.technology(name))}</td>{topics_cell(items, name)}"
        f"<td><select aria-label='{escape(i18n.technology(name))}'"
        f" data-technology='{escape(name)}'>" + "".join(
            f"<option value='{level}'{' selected' if level == entry['level'] else ''}>"
            f"{t('difficulty_' + level)}</option>" for level in technologies.DIFFICULTIES)
        + f"</select></td><td class='number'>{counts[name]}</td>"
        + "".join(f"<td dir='auto'>{concepts(entry, key)}</td>" for key in ("knows", "gaps"))
        + "</tr>"
        for name, entry in sorted(mine["technologies"].items(), key=lambda x: -counts[x[0]]))
    where = f"<code>{escape(str(profile.path(db.path.parent)))}</code>"
    chosen = mine.get("programs", [])
    boxes = "".join(
        f"<label><input type='checkbox' data-program='{escape(name)}'"
        f"{' checked' if name in chosen else ''}>{escape(name)}</label>"
        for name in technologies.PROGRAMS)
    return (f"<h2>{t('technologies_title')}</h2><p class='muted'>{t('technologies_how')}</p>"
            "<form class='panel' id='profile'><div class='scroll'><table class='technologies'><tr>"
            f"<th scope='col'>{t('col_technology')}</th>"
            f"<th scope='col'>{t('col_topics')}</th>"
            f"<th scope='col'>{t('col_next_question')}</th>"
            f"<th scope='col' class='number'>{t('col_answers')}</th>"
            f"<th scope='col'>{t('col_knows')}</th><th scope='col'>{t('col_gaps')}</th></tr>"
            f"{rows}</table></div>"
            f"<fieldset class='programs'><legend>{t('programs_title')}</legend>"
            f"<p class='muted'>{t('programs_how')}</p><div>{boxes}</div></fieldset>"
            f"<button class='primary' type='submit'>{t('profile_save')}</button>"
            f" <span class='muted' role='status'></span>"
            f"<p class='muted'>{t('profile_file', file=where)}</p></form>")


def sure_but_wrong(db: Storage) -> str:
    """Questions answered wrong without the hint: gaps a person may not see, so they come first."""
    rows = db.sure_but_wrong()
    if not rows:
        return ""
    subjects = db.questions_about(technologies.NO_FILE)
    items = "".join(f"<li><span dir='auto'>{with_code(question)}</span>"
                    f" {question_file(file, question, subjects)}</li>"
                    for question, file, _ in rows)
    how = t("sure_wrong_how", link=f"<a href='/quiz'>{t('nav_quiz')}</a>")
    return (f"<section class='panel sure-wrong'><h2>{t('sure_wrong_title')}</h2>"
            f"<p class='muted'>{how}</p><ul>{items}</ul></section>")


def weak_concepts(db: Storage) -> str:
    """A short pointer from the progress page: up to three weak concepts, from every project."""
    items = knowledge.concepts(db.knowledge())
    weak = [(n, c) for n, c in enumerate(items) if c.level == "weak"][:3]
    if not weak:
        return ""
    links = "".join(f"<li><a dir='auto' href='/knowledge#{concept_id(n)}'>"
                    f"{escape(sources.title(c.name, c.area))}</a>"
                    f" <span class='muted' dir='auto'>{area_name(c.area)}</span></li>"
                    for n, c in weak)
    return (f"<section class='panel weak-concepts'><h2>{t('worth_repeating')}</h2><ul>{links}</ul>"
            f"<p><a href='/knowledge'>{t('see_knowledge')}</a></p></section>")


# Filled by the script: finding new sessions means reading every log, which takes seconds.
NEW_SESSIONS = "<div id='new-sessions' aria-live='polite'></div>"


def quoted(label: str, text: str, kind: str = "") -> str:
    return f"<p class='label'>{label}</p><div class='quote {kind}' dir='auto'>{escape(text)}</div>"


def prompt_at(session: Session, index: int) -> str:
    text = session.messages[index].text if index < len(session.messages) else ""
    return text[:600] + ("…" if len(text) > 600 else "")


def finding_card(session: Session, finding, techniques: dict, rating: bool | None,
                 choice: int) -> str:
    x = techniques.get(finding.technique_id)
    title = escape(x.name if x else finding.technique_id)
    source = (f" <a href='{escape(x.source)}' target='_blank' rel='noreferrer'>{t('source')}</a>"
              if x else "")
    # The script adds rating buttons from these.
    rate = (f" data-session='{escape(session.id)}' data-index='{finding.message_index}'"
            f" data-technique='{escape(finding.technique_id)}'"
            f" data-correct='{'' if rating is None else 'yes' if rating else 'no'}'"
            f" data-choice='{choice}' data-versions='{2 if finding.alternative else 1}'")
    return (f"<article class='panel finding'{rate}><h3>{title}</h3>"
            f"<p class='meta'>{skill_name(finding.skill)}{source}</p>"
            f"{quoted(t('you_wrote_label'), prompt_at(session, finding.message_index))}"
            f"<p dir='auto'>{escape(finding.problem)}</p>"
            + quoted(t('next_time_v1') if finding.alternative else t('next_time'), finding.advice,
                     'better')
            + (quoted(t('or_v2'), finding.alternative, 'better') if finding.alternative else "")
            + "</article>")


def tip_card(session: Session, tip, frameworks: dict) -> str:
    f = frameworks.get(tip.framework_id)
    return (f"<article class='panel'><h3>{escape(f.name if f else tip.framework_id)}</h3>"
            f"<p class='meta'>{escape(f.how if f else '')}</p>"
            f"{quoted(t('you_wrote_label'), prompt_at(session, tip.message_index))}"
            f"<p dir='auto'>{escape(tip.why)}</p>"
            f"{quoted(t('you_could_try'), tip.example, 'better')}</article>")


def session_page(db: Storage, session_id: str) -> str | None:
    session = db.get_session(session_id)
    report = db.get_latest_report(session_id) if session else None
    if not report:
        return None
    techniques = techniques_by_id()
    frameworks = {x.id: x for x in load_frameworks(lang=i18n.LANG)}
    ratings, notes = db.get_ratings(), db.get_notes()

    def card(f):
        key = (session.id, f.message_index, f.technique_id)
        return finding_card(session, f, techniques, ratings.get(key), notes.get(key, ("", 0))[1])

    findings = "".join(card(f) for f in report.findings)
    body = f"<h2>{t('what_better')}</h2>" + (findings or f"<p>{t('nothing_to_improve')}</p>")
    if report.good:
        body += f"<h2>{t('done_well')}</h2><p dir='auto'>{escape(report.good)}</p>"
    if report.tips:
        body += (f"<h2>{t('ideas_next')}</h2>"
                 + "".join(tip_card(session, x, frameworks) for x in report.tips))
    return page(session_name(session), body, subtitle=local_day(session.started_at))


def quiz_page(projects: list[str], chosen: str | None) -> str:
    """The questions themselves are made and checked by the script, through /quiz/*."""
    if not projects:
        return page(t("quiz_title"), f"<p class='muted'>{t('quiz_no_projects')}</p>", "/quiz")
    options = "".join(f"<option value='{escape(p)}'{' selected' if p == chosen else ''}>"
                      f"{escape(Path(p).name or p)} ({escape(p)})</option>" for p in projects)
    body = ("<section class='panel quiz-start'>"
            f"<label class='label' for='project'>{t('quiz_project')}</label>"
            f"<select id='project'>{options}</select>"
            f"<p class='muted'>{t('quiz_privacy')}</p>"
            f"<p class='needs-js muted'>{t('quiz_needs_js')}</p></section>"
            f"<div id='quiz' aria-live='polite' data-start='{t('quiz_start')}'></div>"
            "<section id='missed' hidden></section>")
    return page(t("quiz_title"), body, "/quiz", t("quiz_subtitle"))


def save_rating(db: Storage, data: dict) -> bool:
    """A rating from the dashboard: {session, index, technique, and correct (bool) or choice
    (0-2)}."""
    report = db.get_latest_report(str(data.get("session", "")))
    if type(data.get("index")) is not int:
        return False
    finding = next((f for f in (report.findings if report else [])
                    if f.message_index == data.get("index")
                    and f.technique_id == data.get("technique")), None)
    if finding is None:
        return False
    if isinstance(data.get("correct"), bool):
        db.save_rating(report.session_id, finding, data["correct"])
        return True
    if (data.get("choice") in (0, 1, 2) and finding.alternative
            and not isinstance(data["choice"], bool)):
        db.save_choice(report.session_id, finding, data["choice"])
        return True
    return False


def small_int(value, low: int, high: int) -> bool:
    return type(value) is int and low <= value <= high


def make_server(db_path, port: int, project: str | None = None, sessions=read_sessions,
                ask=ask_claude) -> ThreadingHTTPServer:
    """project: the folder the dashboard was started in, chosen first on the questions page."""
    token = secrets.token_urlsafe(24)
    # Read on opening the questions page: reading every log takes seconds
    known = {"sessions": None}

    def current_sessions():
        found = known["sessions"]
        if found is None:  # a local copy: another request may reset the cache meanwhile
            found = known["sessions"] = sessions()
        return found

    def folders() -> list[str]:
        # Claude Code deletes logs after a month: a project the person allowed keeps its missed
        # questions without them.
        found = list(project_list(current_sessions()))
        seen = {folder_key(p) for p in found}
        with Storage(db_path) as db:
            found += [p for p in db.allowed_projects() if folder_key(p) not in seen]
        return [p for p in found if Path(p).is_dir()]

    questions = BrowserQuiz(db_path, current_sessions, ask=ask)
    reviews = BrowserAnalysis(db_path, ask=ask)

    def ask_consent(folder: str) -> dict:
        return {"status": "consent", "title": consent.title(folder), "text": t("consent_text")}

    def profile_action(data: dict) -> dict | None:
        try:
            return {"status": "saved"} if profile.change(db_path.parent, data) else None
        except (profile.ProfileError, OSError):  # OSError: open in an editor on Windows
            return None

    def consent_action(data: dict) -> dict | None:
        if data.get("project") not in folders():
            return None
        with Storage(db_path) as db:
            consent.give(db, data["project"])
        return {"status": "allowed"}

    def analysis_action(path: str, data: dict) -> dict | None:
        if path == "/analyze/new":
            known["sessions"] = None  # Claude Code may have written more since
            found = folders()
            found.sort(key=lambda p: not (project and same_folder(p, project)))  # this folder first
            with Storage(db_path) as db:
                rows = [(p, new_sessions(db, current_sessions(), p)) for p in found]
            return {"projects": [{"project": p, "name": Path(p).name or p, "count": len(todo),
                                  "titles": [s.title or s.id[:8] for s in todo]}
                                 for p, todo in rows if todo][:3]}
        if path == "/analyze/start":
            # Only a folder that has Claude Code sessions, as for questions.
            if data.get("project") not in folders():
                return None
            with Storage(db_path) as db:
                if consent.needed(db, data["project"]):
                    return ask_consent(data["project"])
                todo = new_sessions(db, current_sessions(), data["project"])
            return reviews.start(data["project"], todo) if todo else {"status": "nothing"}
        if path == "/analyze/poll":
            return reviews.poll(str(data.get("job", "")))
        return None

    def quiz_action(path: str, data: dict) -> dict | None:
        left = data.get("left", 0)
        if not small_int(left, 0, 10):
            return None
        if path == "/quiz/next":
            # Only a folder that has Claude Code sessions or was allowed: the page cannot make us
            # read any other.
            if data.get("project") not in folders():
                return None
            with Storage(db_path) as db:
                if consent.needed(db, data["project"]):
                    return ask_consent(data["project"])
            try:
                return questions.next(data["project"], left)
            except (NoMaterial, profile.ProfileError) as error:
                return {"status": "error", "message": str(error)}
        if path in ("/quiz/missed", "/quiz/repeat"):
            if data.get("project") not in folders():
                return None
            return (questions.missed(data["project"]) if path == "/quiz/missed" else
                    questions.repeat(data["project"], str(data.get("question", ""))))
        if path == "/quiz/poll":
            return questions.poll(str(data.get("job", "")), left)
        if path == "/quiz/answer":
            picked, sure = data.get("picked"), data.get("sure")
            if not small_int(picked, 0, 3) or not (sure is None or isinstance(sure, bool)):
                return None
            return questions.answer(str(data.get("id", "")), picked, sure)
        if path == "/quiz/dispute":
            return questions.dispute(str(data.get("id", "")))
        return None

    class Handler(BaseHTTPRequestHandler):
        def local_host(self) -> bool:
            # Refuse requests addressed to other host names (DNS rebinding).
            return self.headers.get("Host", "").split(":")[0] in ("127.0.0.1", "localhost")

        def do_GET(self):
            if not self.local_host():
                return self.send_error(403)
            url = urlparse(self.path)
            if url.path in SCRIPTS:
                return self.reply(SCRIPTS[url.path].read_bytes(), "text/javascript")
            if url.path in FONTS:
                return self.reply(FONTS[url.path].read_bytes(), "font/woff2")
            try:
                html = self.html(url)
            except sqlite3.Error as error:  # not an empty page: the browser says nothing useful
                html = page(t("no_database"), "<p>" + escape(
                    t("database_failed", path=db_path, error=error)) + "</p>")
            if html is None:
                return self.send_error(404)
            # Dark unless the person chose light. A cookie, not localStorage: the port changes.
            if "projectale_theme=light" in (self.headers.get("Cookie") or ""):
                html = html.replace("<html ", "<html data-theme='light' ", 1)
            # The slot is in <head>, before any text from sessions.
            self.reply(html.replace(TOKEN_SLOT, token, 1).encode("utf-8", errors="replace"),
                       "text/html")

        def html(self, url) -> str | None:
            with Storage(db_path) as db:
                if url.path == "/":
                    chosen = parse_qs(url.query).get("project", [""])[0] or None
                    return index_page(db, chosen, project, folder_sessions)
                if url.path == "/techniques":
                    return techniques_page(db)
                if url.path == "/knowledge":
                    if project and not db.knowledge():
                        meet(db, folder_sessions(project), project)
                    return knowledge_page(db)
                if url.path == "/topics":
                    return topics_page(db, parse_qs(url.query))
                if url.path == "/feedback":
                    return feedback_page(db, parse_qs(url.query))
                if url.path == "/quiz":
                    known["sessions"] = None  # Claude Code may have written more since
                    found = folders()
                    return quiz_page(found, next((p for p in found
                                                  if project and same_folder(p, project)), None))
                if url.path == "/session":
                    return session_page(db, parse_qs(url.query).get("id", [""])[0])
            return None

        def do_POST(self):
            # Other sites cannot read the token, and a custom
            # header needs a CORS check we never pass.
            path = urlparse(self.path).path
            if (not self.local_host()
                    or path not in ("/rate", "/quiz/next", "/quiz/poll", "/quiz/answer",
                                    "/quiz/dispute", "/quiz/missed", "/quiz/repeat",
                                    "/analyze/new", "/analyze/start",
                                    "/analyze/poll", "/consent", "/profile")
                    or not secrets.compare_digest(
                        self.headers.get("X-Projectale-Token", "").encode(), token.encode())):
                return self.send_error(403)
            length = self.headers.get("Content-Length") or ""
            length = int(length) if length.isdecimal() else 0
            if not 0 < length <= (MAX_PROFILE if path == "/profile" else MAX_BODY):
                return self.send_error(400)
            try:
                data = json.loads(self.rfile.read(length).decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                return self.send_error(400)
            if not isinstance(data, dict):
                return self.send_error(400)
            if path != "/rate":
                result = (consent_action(data) if path == "/consent" else
                          profile_action(data) if path == "/profile" else
                          (analysis_action if path.startswith("/analyze/")
                           else quiz_action)(path, data))
                if result is None:
                    return self.send_error(400)
                return self.reply(json.dumps(result, ensure_ascii=False).encode("utf-8"),
                                  "application/json")
            db = Storage(db_path)
            try:
                saved = save_rating(db, data)
            finally:
                db.close()
            if not saved:
                return self.send_error(400)
            self.send_response(204)
            self.send_header("Content-Security-Policy", CSP)
            self.end_headers()

        def reply(self, data: bytes, kind: str):
            self.send_response(200)
            self.send_header("Content-Type", f"{kind}; charset=utf-8")
            self.send_header("Content-Security-Policy", CSP)
            self.send_header("X-Frame-Options", "DENY")  # for browsers that ignore frame-ancestors
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass  # keep the terminal quiet

    return Server(("127.0.0.1", port), Handler)

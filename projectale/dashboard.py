"""A local website with reports and progress. Listens on this computer only."""
import json
import math
import secrets
from collections import Counter
from datetime import datetime, timezone
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

from projectale import assumptions, consent, feedback, i18n, knowledge, profile, technologies
from projectale.browser_analysis import BrowserAnalysis
from projectale.i18n import count, t, word
from projectale.llm import ask_claude
from projectale.models import SKILLS, Report, Session, folder_key
from projectale.quiz import BrowserQuiz, NoMaterial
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
SCRIPT_PATH = Path(__file__).with_name("dashboard.js")
LOGO = Path(__file__).with_name("logo.svg").read_text(encoding="utf-8")
FONTS = {f"/fonts/{p.name}": p for p in Path(__file__).with_name("fonts").glob("*.woff2")}
# The text fonts load with the page, so the words don't jump when they arrive.
PRELOAD = {lang: "".join(f"<link rel='preload' as='font' type='font/woff2' crossorigin"
                         f" href='/fonts/source-sans-3-{part}.woff2'>" for part in parts)
           for lang, parts in (("en", ("latin",)), ("ru", ("latin", "cyrillic")))}
# Only our own script may run, it may talk only to this server, and nothing is loaded from
# other sites. No other page may show it in a frame: an invisible one would let a site click
# "Allow" for the person.
CSP = ("default-src 'none'; style-src 'unsafe-inline'; script-src 'self'; connect-src 'self'; "
       "font-src 'self'; frame-ancestors 'none'")
# Replaced by the server with a secret per run, so other sites cannot send ratings.
TOKEN_SLOT = "%projectale-token%"
MAX_BODY = 2048


def skill_name(skill: str) -> str:
    return t("skill_" + skill) if skill in SKILLS else escape(skill)


def techniques_by_id() -> dict:
    return {x.id: x for x in load_techniques(lang=i18n.LANG)}


def page(title: str, body: str, current: str = "", subtitle: str = "",
         own_name: bool = False) -> str:
    """own_name: the title is the person's text, so it isn't set in capitals."""
    style = STYLE_PATH.read_text(encoding="utf-8")
    nav = (("/", t("nav_progress")), ("/quiz", t("nav_quiz")), ("/knowledge", t("nav_knowledge")),
           ("/techniques", t("nav_techniques")))
    return (f"<!doctype html><html lang='{i18n.LANG}'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width, initial-scale=1'>"
            f"<meta name='projectale-token' content='{TOKEN_SLOT}'>"
            f"<title>{escape(title)}</title>{PRELOAD[i18n.LANG]}<style>{style}</style>"
            "<script src='/app.js' defer></script></head><body>"
            "<header><div class='top'>"
            f"<a class='brand' href='/'>{LOGO}</a>"
            f"<nav>{''.join(nav_link(url, name, current) for url, name in nav)}</nav>"
            "</div></header>"
            + f"<main><h1 class='{'name' if own_name else ''}' dir='auto'>{escape(title)}</h1>"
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


def session_list(pairs: list[tuple[Session, Report]], chart: str = "") -> str:
    """Newest first."""
    totals = {s: sum(f.skill == s for _, r in pairs for f in r.findings) for s in SKILLS}
    # The squares are the key to the columns, so without them they would mean nothing.
    legend = "".join((f"<li><span class='swatch {s}'></span>" if chart else "<li>")
                     + f"{skill_name(s)} <b>{totals[s]}</b></li>" for s in SKILLS)
    return f"<ul class='legend'>{legend}</ul>{chart}" + rows([
        f"<a class='row' href='{session_link(session)}'>"
        f"<span class='name' dir='auto'>{escape(session_name(session))}</span>"
        f"<time>{escape(session.started_at[:10])}</time>"
        f"<span class='count'>{count(len(report.findings), 'finding')}</span></a>"
        for session, report in reversed(pairs)])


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
        label = (f"{session_name(session)}, {session.started_at[:10]}: "
                 + (", ".join(f"{skill_name(s)} {n}" for s, n in zip(SKILLS, column) if n)
                    or count(0, "finding")))
        parts.append(
            f"<a class='bar' href='{session_link(session)}'"
            f" data-title='{escape(session_name(session))}'"
            f" data-date='{escape(session.started_at[:10])}'"
            f" data-counts='{','.join(map(str, column))}'"
            f" aria-label='{escape(label)}'><title>{escape(label)}</title>"
            f"<rect class='hit' x='{LEFT + number * slot:.1f}' y='{TOP}' width='{slot:.1f}'"
            f" height='{CHART_HEIGHT}'/>"
            + "".join(segments) + "</a>")
    first, last = pairs[0][0].started_at[:10], pairs[-1][0].started_at[:10]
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


def exercise_section(db: Storage, project: str | None = None) -> str:
    done = [e for e in db.list_exercises() if not project or same_folder(e.project, project)]
    if not done:
        return (f"<h2>{t('exercises')}</h2><p class='muted'>"
                + t("exercises_empty", link=f"<a href='/quiz'>{t('nav_quiz')}</a>") + "</p>")
    good = sum(e.verdict == "good" for e in done)
    cards = rows([
        f"<details><summary class='row'><span class='name' dir='auto'>{escape(e.question)}</span>"
        f"<span class='file'>{escape(e.file)}</span><span class='count'>"
        + (t('verdict_' + e.verdict) if e.verdict in ('good', 'partial', 'guessed', 'missed')
           else escape(e.verdict))
        + f"</span></summary>{quoted(t('your_answer_label'), e.answer)}"
          f"<p dir='auto'>{escape(e.feedback)}</p></details>"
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
    projects = list(dict.fromkeys(s.project for s, _ in reversed(pairs)))
    if len(projects) < 2:
        return ""
    links = [("/", t("all_projects"), not chosen)] + [
        (f"/?project={quote(p)}", Path(p).name or p, bool(chosen) and same_folder(p, chosen))
        for p in projects]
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
        known = [project]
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
    pairs = [(s, r) for s, r in every if not project or same_folder(s.project, project)]
    unsaid = unsaid_section(plan_sessions(db, every, project, start, read or (lambda folder: [])))
    if not every:
        return page(t("no_reports"), NEW_SESSIONS + f"<p>{t('no_reports_text')}</p>"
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
    """The level's mark, the same shape as in the graph: color is not the only sign."""
    return (f"<svg class='level-key' viewBox='0 0 16 16' aria-hidden='true'>"
            f"<circle class='node {level}' cx='8' cy='8' r='5.5'/></svg>")


def short(text: str, size: int = 22) -> str:
    return text if len(text) <= size else text[:size - 1] + "…"


def area_name(area: str) -> str:
    return escape(i18n.area(area)) if area else t("area_other")


def knowledge_graph(items: list) -> str:
    """Areas are hubs, concepts sit around their area, concepts of one area asked about in the same
    file are linked (links between areas would cross the whole graph and hide it), one after another
    around the area: every pair would make a gray disc of a big area.
    Every concept node links to its row in the table below, which is the graph's text version."""
    groups = knowledge.areas(items)
    hubs = knowledge.layout(groups)
    ids = {id(c): concept_id(n) for n, c in enumerate(items)}
    linked = {}
    for group in groups.values():
        by_file = {}
        for c in group:  # in their order around the area
            for place in c.files:
                by_file.setdefault(place, []).append(c)
        for together in by_file.values():
            for a, b in zip(together, together[1:]):
                linked[tuple(sorted((ids[id(a)], ids[id(b)])))] = (a, b)
    lines = [f"<line class='same-file' x1='{a.x:.1f}' y1='{a.y:.1f}'"
             f" x2='{b.x:.1f}' y2='{b.y:.1f}'/>"
             for a, b in linked.values()]
    hub_marks = []
    for area, group in groups.items():
        hx, hy = hubs[area]
        lines += [f"<line class='to-area' x1='{hx:.1f}' y1='{hy:.1f}'"
                  f" x2='{c.x:.1f}' y2='{c.y:.1f}'/>" for c in group]
        # The name goes toward the middle of the graph: the concepts fan out the other way. In a
        # full circle there is no free side, so it stands under the hub, short enough to fit inside.
        full = len(group) > knowledge.FAN
        size = math.hypot(hx, hy)
        ux, uy = (-hx / size, -hy / size) if size and not full else (0.0, 1.0)
        name = escape(short(i18n.area(area), 16 if full else 22)) if area else t("area_other")
        anchor = "start" if ux > 0.3 else "end" if ux < -0.3 else "middle"
        hub_marks.append(f"<circle class='hub' cx='{hx:.1f}' cy='{hy:.1f}' r='14'/>"
                         f"<text class='hub-label' x='{hx + ux * 22:.1f}'"
                         f" y='{hy + uy * 26 + 5:.1f}'"
                         f" text-anchor='{anchor}'>"
                         f"{name}</text>")
    nodes = []
    xs = [c.x for c in items] + [x for x, _ in hubs.values()]
    ys = [c.y for c in items] + [y for _, y in hubs.values()]
    for c in items:
        hx, hy = hubs[c.area]
        size = math.hypot(c.x - hx, c.y - hy) or 1
        dx, dy = (c.x - hx) / size, (c.y - hy) / size  # the label goes outward
        r = 7 + 3 * math.sqrt(min(len(c.scores), 9))  # bigger when it rests on more answers
        name = short(i18n.concept(c.name))
        if len(groups[c.area]) > knowledge.FAN:
            # A full circle: names would overlap at its top and bottom, so they point outward.
            lx, ly = c.x + dx * (r + 5), c.y + dy * (r + 5)
            ys.append(c.y + dy * (r + 5 + 7.8 * len(name)))  # reaches up or down
            turn = math.degrees(math.atan2(dy, dx)) + (180 if dx < 0 else 0)  # never upside down
            text = (f"<text transform='rotate({turn:.1f} {lx:.1f} {ly:.1f})'"
                    f" x='{lx:.1f}' y='{ly:.1f}' dominant-baseline='central'"
                    f" text-anchor='{'end' if dx < 0 else 'start'}'>")
        else:
            anchor = "start" if dx > 0.3 else "end" if dx < -0.3 else "middle"
            lx, ly = (c.x + dx * (r + 5),
                      c.y + dy * (r + 5) + 4 + (dy * 8 if anchor == "middle" else 0))
            text = f"<text x='{lx:.1f}' y='{ly:.1f}' text-anchor='{anchor}'>"
        label = (f"{i18n.concept(c.name)} · {t('level_' + c.level)}"
                 f" · {count(len(c.scores), 'answer')}")
        nodes.append(f"<a class='concept' href='#{ids[id(c)]}' aria-label='{escape(label)}'>"
                     f"<title>{escape(label)}</title>"
                     f"<circle class='node {c.level}' cx='{c.x:.1f}' cy='{c.y:.1f}' r='{r:.1f}'/>"
                     f"{text}{escape(name)}</text></a>")
    left, top = min(xs) - 190, min(ys) - 40
    width, height = max(xs) - min(xs) + 380, max(ys) - min(ys) + 90
    legend = "".join(f"<li>{level_key(level)}{t('level_' + level)}"
                     f" <b>{sum(c.level == level for c in items)}</b></li>"
                     for level in knowledge.LEVELS)
    return (f"<ul class='legend'>{legend}<li>{t('graph_size')}</li>"
            f"<li><i class='dash' aria-hidden='true'></i>{t('graph_same_file')}</li></ul>"
            "<figure class='chart graph'>"
            f"<svg viewBox='{left:.0f} {top:.0f} {width:.0f} {height:.0f}'"
            f" style='max-width:{width:.0f}px;--min-width:{width * 0.65:.0f}px' role='group'"
            f" aria-label='{t('graph_label')}'>"
            + "".join(lines) + "".join(hub_marks) + "".join(nodes) + "</svg></figure>")


def concept_table(items: list) -> str:
    rows = []
    for number, c in enumerate(items):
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
            f"<tr id='{concept_id(number)}'><td dir='auto'>{escape(i18n.concept(c.name))}</td>"
            f"<td class='level'>{level_key(c.level)}{t('level_' + c.level)}</td>"
            f"<td class='number'>{len(c.scores)}</td>"
            f"<td class='number'>{round(c.value * 100)}%</td>"
            f"<td><time>{escape(c.last[:10])}</time></td>"
            f"<td dir='auto'>{area_name(c.area)}</td><td class='files'>{files}</td></tr>")
    head = "".join(f"<th scope='col' class='number'>{t(key)}</th>"
                   if key in ("col_answers", "col_recent")
                   else f"<th scope='col'>{t(key)}</th>"
                   for key in ("col_concept", "col_level", "col_answers", "col_recent",
                               "col_last_answer", "col_area", "col_files"))
    return (f"<section class='panel'><div class='scroll'><table class='concepts'><tr>{head}</tr>"
            f"{''.join(rows)}</table></div></section>")


def knowledge_page(db: Storage) -> str:
    """Every project: the knowledge belongs to the person, not to one project."""
    items = knowledge.concepts(db.knowledge())
    if not items:
        return page(t("nav_knowledge"), sure_but_wrong(db) + "<p class='muted'>"
                    + t("knowledge_empty", link=f"<a href='/quiz'>{t('nav_quiz')}</a>") + "</p>",
                    "/knowledge")
    body = (f"{sure_but_wrong(db)}{knowledge_graph(items)}"
            f"<h2>{t('concepts_weak_first')}</h2><p class='muted'>{t('knowledge_how')}</p>"
            f"{concept_table(items)}{profile_form(db)}")
    return page(t("nav_knowledge"), body, "/knowledge", t("knowledge_subtitle"))


def profile_form(db: Storage) -> str:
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
        return escape(", ".join(i18n.concept(c) for c in entry.get(key, [])[:-6:-1]))

    rows = "".join(
        f"<tr><td>{escape(name)}</td><td><select aria-label='{escape(name)}'"
        f" data-technology='{escape(name)}'>" + "".join(
            f"<option value='{level}'{' selected' if level == entry['level'] else ''}>"
            f"{t('difficulty_' + level)}</option>" for level in technologies.DIFFICULTIES)
        + f"</select></td><td class='number'>{counts[name]}</td>"
        + "".join(f"<td dir='auto'>{concepts(entry, key)}</td>" for key in ("knows", "gaps"))
        + "</tr>"
        for name, entry in sorted(mine["technologies"].items(), key=lambda x: -counts[x[0]]))
    where = f"<code>{escape(str(profile.path(db.path.parent)))}</code>"
    return (f"<h2>{t('technologies_title')}</h2><p class='muted'>{t('technologies_how')}</p>"
            "<form class='panel' id='profile'><div class='scroll'><table class='technologies'><tr>"
            f"<th scope='col'>{t('col_technology')}</th>"
            f"<th scope='col'>{t('col_next_question')}</th>"
            f"<th scope='col' class='number'>{t('col_answers')}</th>"
            f"<th scope='col'>{t('col_knows')}</th><th scope='col'>{t('col_gaps')}</th></tr>"
            f"{rows}</table></div>"
            f"<button class='primary' type='submit'>{t('profile_save')}</button>"
            f" <span class='muted' role='status'></span>"
            f"<p class='muted'>{t('profile_file', file=where)}</p></form>")


def sure_but_wrong(db: Storage) -> str:
    """Questions answered wrong without the hint: gaps a person may not see, so they come first."""
    rows = db.sure_but_wrong()
    if not rows:
        return ""
    items = "".join(f"<li><span dir='auto'>{escape(question)}</span>"
                    f" <span class='file'>{escape(file)}</span></li>"
                    for question, file, _ in rows)
    return (f"<section class='panel sure-wrong'><h2>{t('sure_wrong_title')}</h2>"
            f"<p class='muted'>{t('sure_wrong_how')}</p><ul>{items}</ul></section>")


def weak_concepts(db: Storage) -> str:
    """A short pointer from the progress page: up to three weak concepts, from every project."""
    items = knowledge.concepts(db.knowledge())
    weak = [(n, c) for n, c in enumerate(items) if c.level == "weak"][:3]
    if not weak:
        return ""
    links = "".join(f"<li><a dir='auto' href='/knowledge#{concept_id(n)}'>"
                    f"{escape(i18n.concept(c.name))}</a>"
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
    body = f"<h2>{t('what_better')}</h2>" + (findings or f"<p>{t('no_problems')}</p>")
    if report.tips:
        body += (f"<h2>{t('ideas_next')}</h2>"
                 + "".join(tip_card(session, x, frameworks) for x in report.tips))
    return page(session_name(session), body, subtitle=session.started_at[:10], own_name=True)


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
            f"<div id='quiz' aria-live='polite' data-start='{t('quiz_start')}'></div>")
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
        return [p for p in project_list(current_sessions()) if Path(p).is_dir()]

    questions = BrowserQuiz(db_path, current_sessions, ask=ask)
    reviews = BrowserAnalysis(db_path, ask=ask)

    def ask_consent(folder: str) -> dict:
        return {"status": "consent", "title": consent.title(folder), "text": t("consent_text")}

    def profile_action(data: dict) -> dict | None:
        try:
            return {"status": "saved"} if profile.change(db_path.parent, data) else None
        except profile.ProfileError:
            return None

    def consent_action(data: dict) -> dict | None:
        if data.get("project") not in folders():
            return None
        with Storage(db_path) as db:
            db.allow(data["project"], datetime.now(timezone.utc).isoformat(timespec="seconds"))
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
            # Only a folder that has Claude Code sessions: the page cannot make us read any other.
            if data.get("project") not in folders():
                return None
            with Storage(db_path) as db:
                if consent.needed(db, data["project"]):
                    return ask_consent(data["project"])
            try:
                return questions.next(data["project"], left)
            except (NoMaterial, profile.ProfileError) as error:
                return {"status": "error", "message": str(error)}
        if path == "/quiz/poll":
            return questions.poll(str(data.get("job", "")), left)
        if path == "/quiz/answer":
            picked, sure = data.get("picked"), data.get("sure")
            if not small_int(picked, 0, 3) or not (sure is None or isinstance(sure, bool)):
                return None
            return questions.answer(str(data.get("id", "")), picked, sure)
        return None

    class Handler(BaseHTTPRequestHandler):
        def local_host(self) -> bool:
            # Refuse requests addressed to other host names (DNS rebinding).
            return self.headers.get("Host", "").split(":")[0] in ("127.0.0.1", "localhost")

        def do_GET(self):
            if not self.local_host():
                return self.send_error(403)
            url = urlparse(self.path)
            if url.path == "/app.js":
                return self.reply(SCRIPT_PATH.read_bytes(), "text/javascript")
            if url.path in FONTS:
                return self.reply(FONTS[url.path].read_bytes(), "font/woff2")
            db = Storage(db_path)
            try:
                if url.path == "/":
                    chosen = parse_qs(url.query).get("project", [""])[0] or None
                    html = index_page(db, chosen, project, folder_sessions)
                elif url.path == "/techniques":
                    html = techniques_page(db)
                elif url.path == "/knowledge":
                    html = knowledge_page(db)
                elif url.path == "/feedback":
                    html = feedback_page(db, parse_qs(url.query))
                elif url.path == "/quiz":
                    known["sessions"] = None  # Claude Code may have written more since
                    found = folders()
                    html = quiz_page(found, next((p for p in found
                                                  if project and same_folder(p, project)), None))
                elif url.path == "/session":
                    html = session_page(db, parse_qs(url.query).get("id", [""])[0])
                else:
                    html = None
            finally:
                db.close()
            if html is None:
                return self.send_error(404)
            # Dark unless the person chose light. A cookie, not localStorage: the port changes.
            if "projectale_theme=light" in (self.headers.get("Cookie") or ""):
                html = html.replace("<html ", "<html data-theme='light' ", 1)
            # The slot is in <head>, before any text from sessions.
            self.reply(html.replace(TOKEN_SLOT, token, 1).encode("utf-8", errors="replace"),
                       "text/html")

        def do_POST(self):
            # Other sites cannot read the token, and a custom
            # header needs a CORS check we never pass.
            path = urlparse(self.path).path
            if (not self.local_host()
                    or path not in ("/rate", "/quiz/next", "/quiz/poll", "/quiz/answer",
                                    "/analyze/new", "/analyze/start", "/analyze/poll", "/consent",
                                    "/profile")
                    or not secrets.compare_digest(self.headers.get("X-Projectale-Token", ""),
                                                  token)):
                return self.send_error(403)
            length = int(self.headers.get("Content-Length") or 0)
            if not 0 < length <= MAX_BODY:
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

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)

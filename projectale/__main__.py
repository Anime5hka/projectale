"""Command line entry point. `python -m projectale` opens the dashboard; `menu` is the terminal
menu."""
import argparse
import json
import os
import signal
import sqlite3
import sys
import threading
import webbrowser
from datetime import datetime, timezone
from pathlib import Path

from projectale import (
    config,
    consent,
    exercises,
    feedback,
    hook,
    i18n,
    profile,
    quiz,
    review,
    sources,
    ui,
)
from projectale.analyzer import analyze
from projectale.dashboard import make_server
from projectale.i18n import LANG, count, t
from projectale.llm import NEEDS_ACTION, LLMError, cause, friendly
from projectale.models import SKILLS, Report, Session, local_day, repository
from projectale.sessions import (
    MAX_NEW,
    is_new,
    new_sessions,
    pick_sessions,
    project_list,
    read_sessions,
)
from projectale.storage import Storage
from projectale.techniques import load_frameworks, load_techniques


def cmd_projects(args):
    projects = project_list(read_sessions())
    if not projects:
        print(ui.failure(t("no_projects")))
        return
    print(ui.bullet(t("pick_folder")))
    for project, number in projects.items():
        print(f"  {number:4}  {project}")


def print_report(session: Session, report: Report):
    techniques = {x.id: x for x in load_techniques(lang=LANG)}
    frameworks = {x.id: x for x in load_frameworks(lang=LANG)}
    if not report.findings:
        print(ui.success(t("nothing_to_improve")))
        if report.good:
            print("\n" + ui.color("    " + t("done_well"), ui.ACCENT))
            print(ui.wrap(report.good, "    "))
    for finding in report.findings:
        technique = techniques.get(finding.technique_id)
        print(ui.bullet(technique.name if technique else finding.technique_id,
                        t("skill_" + finding.skill) if finding.skill in SKILLS else finding.skill,
                        ui.YELLOW))
        print(ui.under(t("you_wrote") + ui.short(session.messages[finding.message_index].text, 160),
                       ui.DIM))
        print("\n" + ui.wrap(finding.problem, "    "))
        print("\n" + ui.color("    " + t("next_time_v1" if finding.alternative else "next_time"),
                              ui.ACCENT))
        print(ui.quote(finding.advice))
        if finding.alternative:
            print("\n" + ui.color("    " + t("or_v2"), ui.ACCENT))
            print(ui.quote(finding.alternative))
            print(ui.under(t("say_which"), ui.DIM))
    if report.tips and not report.findings:  # not a mistake after all: the dashboard's heading
        print("\n" + ui.color("  " + t("ideas_next"), ui.ACCENT))
    for tip in report.tips:
        framework = frameworks.get(tip.framework_id)
        print(ui.bullet(t("idea") + (framework.name if framework else tip.framework_id)))
        print(ui.under(tip.why, ui.DIM))
        print("\n" + ui.quote(tip.example))


def chat_report(session: Session, report: Report, note: str = "") -> str:
    """The same report for the chat of Claude Code, which draws Markdown: no boxes, no indents."""
    techniques = {x.id: x for x in load_techniques(lang=LANG)}
    frameworks = {x.id: x for x in load_frameworks(lang=LANG)}

    def quoted(text: str) -> str:
        return "> " + " ".join(text.split())

    title = ui.short(session.title or session.id[:8], 70)
    parts = [f"**{title}** · {local_day(session.started_at)}"]
    if note:
        parts.append(note)
    if not report.findings:
        parts.append(t("nothing_to_improve"))
        if report.good:
            parts += [f"**{t('done_well')}**", report.good]
    for finding in report.findings:
        technique = techniques.get(finding.technique_id)
        skill = t("skill_" + finding.skill) if finding.skill in SKILLS else finding.skill
        parts += [f"**{technique.name if technique else finding.technique_id}** · {skill}",
                  t("you_wrote") + ui.short(session.messages[finding.message_index].text, 160),
                  finding.problem,
                  t("next_time_v1" if finding.alternative else "next_time") + ":",
                  quoted(finding.advice)]
        if finding.alternative:
            parts += [t("or_v2") + ":", quoted(finding.alternative), t("say_which")]
    if report.tips and not report.findings:
        parts.append(t("ideas_next") + ":")
    for tip in report.tips:
        framework = frameworks.get(tip.framework_id)
        parts += [f"**{t('idea')}{framework.name if framework else tip.framework_id}**",
                  tip.why, quoted(tip.example)]
    return "\n\n".join(parts)


YES = ("y", "yes", "д", "да", "l", "lf")  # "lf" is "да" typed with the English layout


def allowed(db: Storage, project: str, allow: bool = False) -> bool:
    """Ask once per project before its sessions or code are sent anywhere."""
    if not consent.needed(db, project):
        return True
    if not allow:
        print("\n" + ui.box([(consent.title(project), ui.BOLD)]))
        for line in t("consent_text").splitlines():
            if line.startswith("- "):
                print(ui.wrap(line[2:].strip(), "    ", "  " + ui.sym("dot") + " "))
            else:
                print(ui.wrap(line.strip(), "  "))
        if not sys.stdin.isatty():
            sys.exit(ui.under(t("consent_flag"), ui.DIM))  # non-zero: nothing was done
        try:
            allow = ui.ask(t("consent_ask")).lower() in YES
        except (KeyboardInterrupt, EOFError):
            allow = False
        if not allow:
            print(ui.under(t("consent_declined"), ui.DIM))
            return False
    consent.give(db, project)
    return True


def cmd_analyze(args):
    # The plugin leaves out the session it runs in: it is still going on.
    found = [s for s in read_sessions(args.project) if s.id != args.skip]
    sessions = pick_sessions(found, args.project, args.last)
    if not sessions and not args.count:
        sys.exit(t("no_sessions_for", project=args.project))
    db = Storage(config.DB_PATH)
    findings = ideas = 0
    try:
        # A session already analyzed and unchanged costs nothing to show again.
        todo = sessions if args.again else [s for s in sessions if is_new(db, s)]
        if args.count:  # for the plugin, before it offers a review: nothing is sent
            print(len(todo))
            return
        if todo and not allowed(db, args.project, args.allow):
            return
        if not todo:
            session = db.get_session(sessions[0].id)
            report = db.get_latest_report(session.id)
            if args.chat:
                print(chat_report(session, report, t("already_chat")) + "\n")
            else:
                print("\n" + ui.box([(ui.short(session.title or session.id[:8], 70), ui.BOLD),
                                     (local_day(session.started_at), ui.DIM)]))
                print(ui.under(t("already_analyzed"), ui.DIM))
                print_report(session, report)
        for number, session in enumerate(todo, 1):
            lines = [(ui.short(session.title or session.id[:8], 70), ui.BOLD),
                     (local_day(session.started_at), ui.DIM)]
            if len(todo) > 1:
                lines.insert(0, (t("session_of", number=number, count=len(todo)), ui.ACCENT))
            if args.chat:  # shown when it is all done, so no word about waiting
                report = analyze(session, model=args.model)
            else:
                print("\n" + ui.box(lines))
                with ui.spinner(t("reading_session")):
                    report = analyze(session, model=args.model)
            db.save_session(session)
            db.save_report(report)
            findings += len(report.findings)
            ideas += len(report.tips)
            if args.chat:
                print(chat_report(session, report) + "\n")
            else:
                print_report(session, report)
    except LLMError as error:
        sys.exit(friendly(error))
    finally:
        db.close()
    print(t("after_chat") if args.chat else "\n" + ui.color("  " + t("after_analyze"), ui.DIM))
    if args.summary:  # the last line, for the plugin
        print(json.dumps({"sessions": len(todo), "findings": findings, "ideas": ideas}))


def show_choice(name: str, card: dict, save, dispute, raised=str) -> bool:
    """Show a question with its options and save the answer with save(picked, sure), which says
    whether the question comes back. The hint is there only before the answer, and an answer after
    it is not a sure one. raised() names the level the answer took its technology up to, "" if it
    did not. dispute(picked) checks a question the person doubts: (is it wrong, why).
    Returns whether to go on."""
    technology, file = card.get("technology"), quiz.place(card)
    about = " · ".join(filter(None, [
        i18n.technology(technology or ""),
        card.get("difficulty") and t("difficulty_" + card["difficulty"]),
        t("used_in", file=file) if technology and file else file]))
    print("\n" + ui.box([*([(about, ui.DIM)] if about else []), (card["question"], ui.BOLD)])
          + "\n")
    for number, option in enumerate(card["options"], 1):
        # Wrap first, then color the number, so color codes do not count as width.
        line = ui.wrap(option, "     ", f"  {number}. ")
        print(line.replace(f"{number}.", ui.color(f"{number}.", ui.ACCENT), 1))
    last, hint, hinted = len(card["options"]), card.get("hint"), False
    while True:
        reply = ui.ask(t("choice_hint" if hint and not hinted else "choice", last=last)).lower()
        if reply == "q":
            return False
        if reply == "5" and hint and not hinted:
            hinted = True
            print("\n" + ui.under(t("hint", hint=hint), ui.YELLOW))
        elif reply in [str(number) for number in range(1, last + 1)]:
            break
    picked = int(reply) - 1
    right = picked == card["correct"]
    back = save(picked, not hinted)
    print("\n" + (ui.success(t("right_hint" if hinted and back else "right")) if right
                  else ui.color("  " + t("not_quite", number=card["correct"] + 1), ui.YELLOW)))
    print(ui.under(card["explanation"]))
    if not right:
        if card["quote"]:
            print("\n" + ui.color("    " + t("from_file", file=name), ui.DIM))
            print(ui.code(card["quote"]))
        if back:
            print(ui.under(t("see_again"), ui.DIM))
    if level := raised():
        print(ui.under(t("new_level", technology=i18n.technology(card["technology"]),
                         level=t("difficulty_" + level)), ui.DIM))
    if read := sources.read(card):
        print(ui.under(t("read_more", **read), ui.DIM))
    # Not after a sure right answer: it needs no extra key to go on. In either keyboard layout.
    simple, doubted = card.get("simple"), False
    while (hinted or not right) and (simple or not doubted):
        reply = ui.ask(", ".join([t("go_on"), *([t("simpler")] if simple else []),
                                  *([] if doubted else [t("doubt")])])).lower()
        if simple and reply in ("s", "ы", "п", "g"):
            print("\n" + ui.under(simple))
            simple = None
        elif not doubted and reply in ("w", "ц", "н", "y"):
            doubted = True
            try:
                with ui.spinner(t("doubt_checking")):
                    bad, why = dispute(picked)
            except LLMError as error:
                print("\n" + ui.under(friendly(error), ui.YELLOW))
                continue
            print("\n" + ui.color("  " + t("doubt_bad" if bad else "doubt_good"), ui.YELLOW))
            print(ui.under(why))
            if bad:  # nothing of a wrong question is worth reading on
                simple = None
        else:
            break
    return True


def run_open(question: str, code: str, model: str) -> tuple | None:
    """A question answered in your own words (practice for explaining your code)."""
    print("\n" + ui.box([(question, ui.BOLD)]))
    reply = ui.ask(t("your_answer"))
    if not reply:
        return None
    with ui.spinner(t("checking")):
        verdict, feedback = exercises.check_answer(question, code, reply, model=model)
    print("\n" + (ui.success(t("understood")) if verdict == "good"
                  else ui.color("  " + t("almost" if verdict == "partial" else "not_yet"),
                                ui.YELLOW)))
    print(ui.under(feedback))
    return question, reply, verdict, feedback


def material_of(project: str) -> quiz.Material:
    try:
        return quiz.prepare(read_sessions(project, enough=quiz.RECENT), project)
    except quiz.NoMaterial:  # nothing was edited in the last few: older logs are read only then
        sessions = read_sessions(project, enough=quiz.OLDER)
        try:
            return quiz.prepare(sessions, project)
        except quiz.NoMaterial:  # a project of containers only: questions on Docker
            return quiz.prepare(sessions, project, exercises.is_setup)


def prepare_quiz(project: str) -> quiz.Material:
    try:
        return material_of(project)
    except quiz.NoMaterial as error:
        sys.exit(f"{error}\n{t('other_folder')}")


def wait(job: quiz.Background, text: str):
    if not job.done.is_set():
        with ui.spinner(text):
            while not job.done.wait(0.2):
                pass
    if job.error:
        raise job.error
    return job.result


NO_MATERIAL = 4


def print_card(card: dict):
    """One question for the mod. It sends "file" back with the answer and shows "place"."""
    print(json.dumps({**card, "place": quiz.place(card), "read": sources.read(card)},
                     ensure_ascii=False))


def cmd_ask(args):
    """For the Claude Code mod: print one question as JSON. With --save store the answer from
    stdin, with --dispute check the question it was given to."""
    sys.stdout.reconfigure(encoding="utf-8")
    db = Storage(config.DB_PATH)
    try:
        if args.save:
            data = json.loads(sys.stdin.buffer.read().decode("utf-8"))
            sure = data.get("sure")  # False after the hint; absent from older plugins
            root = Path(args.project).resolve()
            back = review.record(db, root, data, data["picked"],
                                 sure=sure if isinstance(sure, bool) else None)
            print(json.dumps({"back": back, "level": review.raised(db, root, data),
                              "changed": review.changed(root, data)}))
            return
        if args.dispute:
            data = json.loads(sys.stdin.buffer.read().decode("utf-8"))
            root = Path(args.project).resolve()
            bad, why = review.check(root, data, data["picked"], args.model)
            if bad:
                review.reject(db, root, data, why)
            print(json.dumps({"bad": bad, "why": why}, ensure_ascii=False))
            return
        # The mod runs this only in projects where the person typed /projectale on: that is consent.
        if consent.needed(db, args.project):
            consent.give(db, args.project)
        again = review.next_due(db, Path(args.project).resolve())
        if again:  # no model call needed
            print_card(again)
            return
        try:
            material = material_of(args.project)
            card = quiz.make_choice(db, material, args.model)[1]()
        except (quiz.NoMaterial, LLMError):  # answered below, unless an old question can be asked
            card = review.next_due(db, Path(args.project).resolve(), fresh=False)
            if card is None:
                raise
        print_card(card)
    except quiz.NoMaterial as error:
        # Exit code 4: nothing to ask about yet, and no
        # model was called; the plugin may try again soon.
        print(error, file=sys.stderr)
        sys.exit(NO_MATERIAL)
    except profile.ProfileError as error:
        print(error, file=sys.stderr)
        sys.exit(3)
    except LLMError as error:
        # Exit code 3 asks the mod to show the advice: the person has to do something about it.
        print(friendly(error), file=sys.stderr)
        sys.exit(3 if cause(error) in NEEDS_ACTION else 1)
    finally:
        db.close()


def cmd_status(args):
    """For the Claude Code mod: what /projectale shows about a project. No model call."""
    root = repository(Path(args.project).resolve())
    db = Storage(config.DB_PATH)
    try:
        given = [e.verdict for e in db.list_exercises() if e.project == root]
        found = [s for s in read_sessions(args.project) if s.id != args.skip]
        now = local_day(datetime.now(timezone.utc).isoformat())
        right, repeated = db.repeat_score(root)
        print(json.dumps({
            "answered": len(given) + repeated,
            "right": len(given) - given.count("missed") + right,
            "today": list(dict.fromkeys(
                sources.title(concept, area) for concept, area, project, _, at, _ in db.knowledge()
                if project == root and local_day(at) == now)),
            "back": len(review.missed(db, Path(root))),
            "sessions": len(new_sessions(db, found, args.project))}))
    finally:
        db.close()


def cmd_quiz(args):
    material = prepare_quiz(args.project)
    if args.open and exercises.is_setup(material.files[0]):  # it needs code to show
        sys.exit(t("no_ai_code"))
    root = material.root
    db = Storage(config.DB_PATH)
    if not allowed(db, args.project, args.allow):
        return db.close()
    right = answered = 0
    ahead = None  # the next question, made while the person answers this one

    def start() -> quiz.Background:
        if not args.open:
            return quiz.start_choice(db, material, args.model)
        name, code, details = quiz.next_material(db, material)
        return quiz.Background(name, lambda: (
            code + "\n\n" + details["context"], details["technology"], details["difficulty"],
            *exercises.ask_question(name, code, material.samples, model=args.model, **details)))

    try:
        for number in range(1, args.count + 1):
            # Missed questions come back first (not in --open mode: they have options).
            card = None if args.open else review.next_due(db, root)
            job = None
            if card is None:
                try:
                    job, ahead = ahead or start(), None
                    result = wait(job, t("making_question"))
                except (quiz.NoMaterial, LLMError):  # no new question: a known one can do
                    card, job = None if args.open else review.next_due(db, root, fresh=False), None
                    if card is None:
                        raise
            note = (t("asked_known" if card["known"] else "asked_again") if card else
                    job.name if args.open else "")
            print(ui.bullet(t("question_of", number=number, count=args.count), note), flush=True)
            if job:
                if args.open:
                    code, technology, difficulty, question, concept, area = result
                    if concept == exercises.ARCHITECTURE:
                        technology = ""
                else:
                    card, question = result, result["question"]
                material.asked.append(question)
                material.given.append(technology if args.open else card.get("technology", ""))
            # Make the next one now, unless it will be a
            # missed question asked again (no model needed).
            if (number < args.count and ahead is None
                    and (args.open or not review.will_repeat(db, root, card))):
                ahead = start()
            if args.open:
                result = run_open(question, code, args.model)
                if result is None:
                    break
                answered += 1
                right += result[2] == "good"
                db.save_exercise(exercises.Exercise(
                    quiz.now_stamp(), repository(root), job.name, *result))
                if concept:
                    db.save_concept(repository(root), question, job.name, concept, area)
                if technology:
                    db.save_technology(repository(root), question, technology, difficulty)
                    profile.answered(db.path.parent, technology, concept, result[2], [
                        given for name, given in db.technology_answers() if name == technology])
            else:
                def save(picked, sure, card=card):
                    nonlocal answered, right
                    answered += 1
                    right += picked == card["correct"]
                    return review.record(db, root, card, picked, sure=sure)

                def dispute(picked, card=card):
                    nonlocal answered, right
                    bad, why = review.check(root, card, picked, args.model)
                    if bad:
                        review.reject(db, root, card, why)
                        answered -= 1
                        right -= picked == card["correct"]
                    return bad, why

                if not show_choice(card["file"], card, save, dispute,
                                   lambda card=card: review.raised(db, root, card)):
                    break
    except LLMError as error:
        sys.exit(friendly(error))
    except profile.ProfileError as error:
        sys.exit(str(error))
    except quiz.NoMaterial as error:  # the files asked about were deleted meanwhile
        sys.exit(str(error))
    except (KeyboardInterrupt, EOFError):
        print()
    finally:
        db.close()
        if answered:
            print("\n" + ui.box([(t("right_score", right=right, count=answered), ui.BOLD)]))


def cmd_rate(args):
    """Mark findings as right or wrong. This measures how accurate the analysis is."""
    db = Storage(config.DB_PATH)
    try:
        rated = db.get_ratings()
        todo = []
        for summary in db.list_sessions():
            report = db.get_latest_report(summary.id)
            todo += [(summary.id, f) for f in report.findings
                     if (summary.id, f.message_index, f.technique_id) not in rated
                     ] if report else []
        if rated and not todo:
            print(ui.success(t("nothing_to_rate")))
        names = {x.id: x.name for x in load_techniques(lang=LANG)}
        for number, (session_id, finding) in enumerate(todo, 1):
            session = db.get_session(session_id)
            print(ui.bullet(t("finding_of", number=number, count=len(todo)),
                            ui.short(session.title or session.id[:8], 45)))
            print(ui.under(t("you_wrote")
                           + ui.short(session.messages[finding.message_index].text, 200), ui.DIM))
            print("\n" + ui.box([(names.get(finding.technique_id, finding.technique_id), ui.BOLD),
                                 (finding.problem, "")], ui.YELLOW))
            versions = ([finding.advice, finding.alternative] if finding.alternative
                        else [finding.advice])
            for version, advice in enumerate(versions, 1):
                print("\n" + ui.color("    " + (t("version", number=version) if finding.alternative
                                                else t("next_time")), ui.ACCENT))
                print(ui.quote(advice))
            # One key answers both questions: is it right, and which version is better.
            keys = ("1", "2", "y", "n", "s", "q") if finding.alternative else ("y", "n", "s", "q")
            reply, hint = "", t("rate_hint_two" if finding.alternative else "rate_hint")
            while reply not in keys:
                reply = ui.ask(hint).lower()
                hint = t("rate_retry", keys=", ".join(keys))
            if reply == "q":
                return
            if reply == "s":
                continue
            db.save_rating(session.id, finding, reply != "n")
            choice = int(reply) if reply in ("1", "2") else 0
            comment = ui.ask(t("what_wrong")) if reply == "n" else ""
            if comment or choice:
                db.save_note(session.id, finding, comment, choice)
    except (KeyboardInterrupt, EOFError):
        print()
    finally:
        rated = db.get_ratings()
        db.close()
        if rated:
            print("\n  " + t("rated_score", right=sum(rated.values()), count=len(rated)))
        else:
            print("\n  " + t("nothing_rated"))


def cmd_hook(args):
    """Version 0.2 opened questions through a hook. Kept so that an installed one stays harmless."""
    if args.action == "run":
        return  # must succeed silently: a failing hook would block the person's prompt
    try:
        hook.remove(args.project)
    except ValueError:
        sys.exit(f"{hook.settings_path(args.project)} is not "
                 "valid JSON. Fix it first; nothing was changed.")
    print(ui.success("The old hook is removed from this project."))


def cmd_feedback(args):
    """Send comments and ratings to the authors, only if the person decides to."""
    db = Storage(config.DB_PATH)
    try:
        comment = ui.ask(t("fb_comment"))
        texts = bool(db.get_ratings()) and ui.ask(t("fb_texts")).lower() == "y"
        report = feedback.build(db, comment, texts)
    except (KeyboardInterrupt, EOFError):
        return print()
    finally:
        db.close()
    path = config.DATA_DIR / "feedback.md"
    path.write_text(report, encoding="utf-8")
    print(ui.bullet(t("fb_everything"), str(path)) + "\n\n" + report)
    print(ui.under(t("fb_public"), ui.YELLOW))
    try:
        send = ui.ask(t("fb_open")).lower() == "y"
    except (KeyboardInterrupt, EOFError):
        send = False
    if not send:
        return print(ui.success(t("fb_not_sent")))
    url, filled = feedback.issue_url(report)
    webbrowser.open(url)
    print(ui.success(t("fb_check")))
    if not filled:
        print(ui.under(t("fb_too_long", path=path)))


def start_dashboard(args):
    """(server, its address); the caller lets it serve."""
    Storage(config.DB_PATH).close()  # a damaged database is told about here, not on every page
    server = None
    for port in range(args.port, min(args.port + 10, 65536)):  # another may hold the port
        try:
            server = make_server(config.DB_PATH, port, project=args.project)
            break
        except OSError:
            continue
    if server is None:
        sys.exit(t("dash_no_port", port=args.port))
    return server, f"http://127.0.0.1:{server.server_address[1]}"


def cmd_dashboard(args):
    server, url = start_dashboard(args)
    # As it was started: pip may leave no "projectale" on PATH, and pipx has no "python -m".
    program = "python -m projectale" if sys.argv[0].endswith("__main__.py") else "projectale"
    print("\n" + ui.box([(t("dash_running"), ui.BOLD), (url, ui.ACCENT), (t("dash_stop"), ui.DIM),
                         (t("dash_more", program=program), ui.DIM)]), flush=True)
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()
    finally:
        server.server_close()


def dashboard_beside(args, opened: dict[str, str]):
    """Opened from the menu, the dashboard works next to it. When it held the terminal, the menu
    was still on the screen and swallowed every number typed. opened: project -> address."""
    if args.project not in opened:
        server, opened[args.project] = start_dashboard(args)
        threading.Thread(target=server.serve_forever, daemon=True).start()
    url = opened[args.project]
    print("\n" + ui.box([(t("dash_running"), ui.BOLD), (url, ui.ACCENT),
                         (t("dash_beside"), ui.DIM)]), flush=True)
    webbrowser.open(url)


# (command, label key, takes --project)
MENU = [("analyze", "menu_analyze", True),
        ("quiz", "menu_quiz", True),
        ("rate", "menu_rate", False),
        ("feedback", "menu_feedback", False),
        ("folder", "menu_folder", False)]


def choose_project(sessions: list[Session]) -> str | None:
    projects = [(p, n) for p, n in project_list(sessions).items() if Path(p).is_dir()][:9]
    if not projects:
        print(ui.failure(t("no_projects")))
        return None
    print(ui.bullet(t("pick_folder")))
    room = max(8, ui.width() - 49)  # what the number, the name and the count leave of a line
    for number, (project, sessions_count) in enumerate(projects, 1):
        print("  " + ui.color(str(number), ui.ACCENT)
              + f"  {ui.short(Path(project).name or project, 30):32}"
              + ui.color(f"{count(sessions_count, 'session'):11} "
                         + ui.short(project, room), ui.DIM))
    while True:
        try:
            reply = ui.ask(t("pick_folder_hint"))
        except (KeyboardInterrupt, EOFError):
            return None
        if not reply:
            return None
        if reply.isdigit() and 1 <= int(reply) <= len(projects):
            return projects[int(reply) - 1][0]


def suggestion(db: Storage, sessions: list[Session], project: str) -> str | None:
    """The one thing worth doing now in this project, done in the dashboard."""
    mine = pick_sessions(sessions, project, MAX_NEW)
    new = sum(is_new(db, s) for s in mine)
    if new:
        return t("todo_new", count=count(new, "new_session"))
    due = len(review.due(db, Path(project).resolve()))
    if due:
        return t("todo_due", count=due)
    if mine:
        return t("todo_quiz")
    return None


def cmd_menu(parser: argparse.ArgumentParser):
    """Shown when the program is started without a command."""
    sessions = read_sessions()
    project = os.getcwd()
    if not pick_sessions(sessions, project, 1):
        print("\n" + ui.box([(f"{ui.sym('dot')} Projectale", ui.BOLD), (t("tagline"), "")]))
        print(ui.under(t("no_sessions_here"), ui.DIM))
        project = choose_project(sessions)
        if project is None:
            return
    shown = None  # the folder named in the last header
    opened: dict[str, str] = {}
    while True:
        db = Storage(config.DB_PATH)
        try:
            todo = suggestion(db, sessions, project)
        finally:
            db.close()
        if project != shown:
            print("\n" + ui.box([(f"{ui.sym('dot')} Projectale", ui.BOLD), (t("tagline"), ""),
                                 (t("folder", name=ui.short(project, 70)), ui.DIM)]))
            shown = project
        print()
        # The dashboard is the main place: it reviews sessions and asks questions too.
        there = (ui.color(" · " + t("menu_there", todo=todo[:1].lower() + todo[1:]), ui.DIM)
                 if todo else "")
        print("  " + ui.color(ui.sym("enter"), ui.ACCENT) + "  " + ui.color(t("menu_open"), ui.BOLD)
              + there)
        for number, (name, label, _) in enumerate(MENU, 1):
            print("  " + ui.color(f"{number}", ui.ACCENT) + f"  {name:11}"
                  + ui.color(t(label), ui.DIM))
        try:
            reply = ui.ask(t("menu_hint_enter")).lower()
        except (KeyboardInterrupt, EOFError):
            return print()
        if reply == "q":
            return
        if reply == "":
            argv = ["dashboard", "--project", project]
        elif reply.isdigit() and 1 <= int(reply) <= len(MENU):
            name, _, takes_project = MENU[int(reply) - 1]
            if name == "folder":
                project = choose_project(sessions) or project
                continue
            argv = [name] + (["--project", project] if takes_project else [])
        else:
            print(ui.failure(t("menu_wrong", count=len(MENU))))
            continue
        args = parser.parse_args(argv)
        try:
            args.run(args) if reply else dashboard_beside(args, opened)
        except SystemExit as error:  # a command's error message must not close the menu
            if error.code not in (None, 0):
                print(error)
        except KeyboardInterrupt:
            print()
        sessions = read_sessions()  # Claude Code may have written more meanwhile



def folder(path: str) -> str:
    """A folder in the full form that Claude Code's logs have: "." and "../app" match nothing there.
    One that is gone, or is from another computer, stays as typed: it can still have sessions."""
    full = os.path.expanduser(path)
    if not os.path.isdir(full):
        return path
    # Windows: resolving would turn a mapped drive into a network path, which the logs don't have.
    return os.path.abspath(full) if os.name == "nt" else os.path.realpath(full)


def at_least_one(text: str) -> int:
    """--last -1 would mean "all but one" to a list, and use up the person's limits."""
    if not text.isdecimal() or int(text) < 1:
        raise argparse.ArgumentTypeError("must be a whole number, 1 or more")
    return int(text)


def port_number(text: str) -> int:
    if not text.isdecimal() or int(text) > 65535:
        raise argparse.ArgumentTypeError("must be a number from 0 to 65535")
    return int(text)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="projectale",
        description="Learn to understand the code AI writes and to give it clearer tasks.")
    parser.add_argument("--version", action="version",
                        version=f"projectale {feedback.release_version()}")
    commands = parser.add_subparsers(metavar="command")

    p = commands.add_parser("projects", help="list folders that have Claude Code sessions")
    p.set_defaults(run=cmd_projects)

    p = commands.add_parser("analyze", help="analyze recent sessions of one project")
    p.add_argument("--project", type=folder, default=".", help="project folder (default: current)")
    p.add_argument("--last", type=at_least_one, default=1, help="how many sessions (default: 1)")
    p.add_argument("--again", action="store_true",
                   help="analyze again sessions that were already analyzed")
    p.add_argument("--allow", action="store_true",
                   help="you agreed that Claude reads this project's sessions")
    p.add_argument("--model", default="sonnet", help="Claude model (default: sonnet)")
    # Used by the Claude Code plugin for its first-day review, not listed in the help.
    p.add_argument("--count", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--summary", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--skip", help=argparse.SUPPRESS)
    p.add_argument("--chat", action="store_true", help=argparse.SUPPRESS)
    p.set_defaults(run=cmd_analyze)

    p = commands.add_parser("quiz", help="answer short questions about the code the AI wrote")
    p.add_argument("--project", type=folder, default=".", help="project folder (default: current)")
    p.add_argument("--count", type=at_least_one, default=3, help="how many questions (default: 3)")
    p.add_argument("--model", default="sonnet", help="Claude model (default: sonnet)")
    p.add_argument("--open", action="store_true", help="answer in your own words instead of 1-4")
    p.add_argument("--allow", action="store_true",
                   help="you agreed that Claude reads parts of this project's code")
    p.set_defaults(run=cmd_quiz)

    p = commands.add_parser("ask")  # used by the Claude Code mod, not listed in the help
    p.add_argument("--project", type=folder, default=".")
    p.add_argument("--model", default="sonnet")
    p.add_argument("--save", action="store_true")
    p.add_argument("--dispute", action="store_true")
    p.set_defaults(run=cmd_ask)

    p = commands.add_parser("status")  # the same
    p.add_argument("--project", type=folder, default=".")
    p.add_argument("--skip", default="")
    p.set_defaults(run=cmd_status)

    p = commands.add_parser("hook")  # only to switch off what version 0.2 installed
    p.add_argument("action", choices=("off", "run"))
    p.add_argument("--project", type=folder, default=".", help="project folder (default: current)")
    p.set_defaults(run=cmd_hook)

    p = commands.add_parser("rate", help="mark findings as right or wrong (measures accuracy)")
    p.set_defaults(run=cmd_rate)

    p = commands.add_parser("feedback", help="open a filled-in GitHub issue with your comment and "
                                             "ratings; you press Submit")
    p.set_defaults(run=cmd_feedback)

    p = commands.add_parser("dashboard", help="open the local website with reports (the default)")
    p.add_argument("--port", type=port_number, default=8765)
    p.add_argument("--project", type=folder, default=".",
                   help="project folder shown first (default: current)")
    p.set_defaults(run=cmd_dashboard)

    p = commands.add_parser("menu", help="the menu in the terminal, for those who prefer it")
    p.set_defaults(run=lambda args: cmd_menu(parser))

    return parser


def main():
    # Consoles with a legacy encoding must not crash on unusual characters.
    for stream in (sys.stdout, sys.stderr):
        # Redirected output (an AI agent, a file) is written as UTF-8, or non-Latin text is lost.
        stream.reconfigure(errors="replace", **({} if stream.isatty() else {"encoding": "utf-8"}))
    # Claude Code was closed: leave the usual way, so the request to the model stops too.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    parser = build_parser()
    # No command: the dashboard, the one place to work. Commands stay for those who want them.
    args = parser.parse_args(sys.argv[1:] or ["dashboard"])
    if hasattr(args, "run"):
        try:
            args.run(args)
        except sqlite3.Error as error:  # in one line: the plugin shows the first one
            print(t("database_failed", path=config.DB_PATH, error=error), file=sys.stderr)
            sys.exit(3)
    else:  # only options, such as --help handled above: nothing to run
        parser.print_help()


if __name__ == "__main__":
    main()

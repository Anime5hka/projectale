"""Local SQLite storage. Nothing leaves the computer."""
import json
import os
import sqlite3
from pathlib import Path

from projectale.exercises import Exercise
from projectale.models import Finding, Message, Report, Session, Tip, folder_key, repository
from projectale.redact import redact
from projectale.techniques import MERGED

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    project TEXT NOT NULL,
    started_at TEXT,
    ended_at TEXT,
    title TEXT
);
CREATE TABLE IF NOT EXISTS messages (
    session_id TEXT NOT NULL REFERENCES sessions(id),
    position INTEGER NOT NULL,
    role TEXT NOT NULL,
    kind TEXT NOT NULL,
    text TEXT NOT NULL,
    timestamp TEXT,
    tool_name TEXT,
    PRIMARY KEY (session_id, position)
);
CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL REFERENCES sessions(id),
    created_at TEXT NOT NULL,
    model TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS findings (
    report_id INTEGER NOT NULL REFERENCES reports(id),
    skill TEXT NOT NULL,
    message_index INTEGER NOT NULL,
    problem TEXT NOT NULL,
    technique_id TEXT NOT NULL,
    advice TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tips (
    report_id INTEGER NOT NULL REFERENCES reports(id),
    message_index INTEGER NOT NULL,
    framework_id TEXT NOT NULL,
    why TEXT NOT NULL,
    example TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS praise (
    report_id INTEGER PRIMARY KEY REFERENCES reports(id),
    good TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ratings (
    session_id TEXT NOT NULL,
    message_index INTEGER NOT NULL,
    technique_id TEXT NOT NULL,
    correct INTEGER NOT NULL,
    PRIMARY KEY (session_id, message_index, technique_id)
);
CREATE TABLE IF NOT EXISTS alternatives (
    report_id INTEGER NOT NULL REFERENCES reports(id),
    message_index INTEGER NOT NULL,
    technique_id TEXT NOT NULL,
    advice TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS notes (
    session_id TEXT NOT NULL,
    message_index INTEGER NOT NULL,
    technique_id TEXT NOT NULL,
    comment TEXT NOT NULL,
    choice INTEGER NOT NULL,
    PRIMARY KEY (session_id, message_index, technique_id)
);
CREATE TABLE IF NOT EXISTS reviews (
    project TEXT NOT NULL,
    question TEXT NOT NULL,
    card TEXT NOT NULL,
    due_at TEXT NOT NULL,
    PRIMARY KEY (project, question)
);
CREATE TABLE IF NOT EXISTS versions (
    project TEXT NOT NULL,
    question TEXT NOT NULL,
    first TEXT NOT NULL,
    card TEXT NOT NULL,
    due_at TEXT NOT NULL,
    PRIMARY KEY (project, question)
);
CREATE TABLE IF NOT EXISTS repeats (
    created_at TEXT NOT NULL,
    project TEXT NOT NULL,
    question TEXT NOT NULL,
    correct INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS confidence (
    created_at TEXT NOT NULL,
    project TEXT NOT NULL,
    file TEXT NOT NULL,
    question TEXT NOT NULL,
    sure INTEGER NOT NULL,
    correct INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS allowed (
    project TEXT PRIMARY KEY,
    allowed_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS concepts (
    project TEXT NOT NULL,
    question TEXT NOT NULL,
    file TEXT NOT NULL,
    concept TEXT NOT NULL,
    area TEXT NOT NULL,
    PRIMARY KEY (project, question)
);
CREATE TABLE IF NOT EXISTS technologies (
    project TEXT NOT NULL,
    question TEXT NOT NULL,
    technology TEXT NOT NULL,
    difficulty TEXT NOT NULL,
    PRIMARY KEY (project, question)
);
CREATE TABLE IF NOT EXISTS levels (
    project TEXT NOT NULL,
    question TEXT NOT NULL,
    before TEXT NOT NULL,
    PRIMARY KEY (project, question)
);
CREATE TABLE IF NOT EXISTS rejected (
    created_at TEXT NOT NULL,
    project TEXT NOT NULL,
    question TEXT NOT NULL,
    technology TEXT NOT NULL,
    why TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ready (
    question TEXT PRIMARY KEY,
    technology TEXT NOT NULL,
    difficulty TEXT NOT NULL,
    russian INTEGER NOT NULL,
    card TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS exercises (
    created_at TEXT NOT NULL,
    project TEXT NOT NULL,
    file TEXT NOT NULL,
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    verdict TEXT NOT NULL,
    feedback TEXT NOT NULL
);
-- Pages look up every session's latest report and its rows: without these each is a full scan.
CREATE INDEX IF NOT EXISTS reports_by_session ON reports(session_id);
CREATE INDEX IF NOT EXISTS findings_by_report ON findings(report_id);
CREATE INDEX IF NOT EXISTS tips_by_report ON tips(report_id);
CREATE INDEX IF NOT EXISTS alternatives_by_report ON alternatives(report_id);
"""

# Every answer with its score: first tries, then questions asked again
SCORED = """
SELECT project, question, created_at AS at, CASE verdict WHEN 'good' THEN 1.0
  WHEN 'partial' THEN 0.5 WHEN 'guessed' THEN 0.5 ELSE 0.0 END AS score FROM exercises
UNION ALL
SELECT r.project, r.question, r.created_at,
  CASE WHEN r.correct = 1 AND g.sure = 0 THEN 0.5 ELSE CAST(r.correct AS REAL) END
FROM repeats r LEFT JOIN confidence g  -- the same answer's confidence, saved at the same moment
  ON g.project = r.project AND g.question = r.question AND g.created_at = r.created_at
"""


def _private(db_path: Path):
    """Only the person may read what is stored: it holds their sessions, as Claude Code's own logs
    do. Projectale's own folder is closed too, also when an older version made it open."""
    folder = db_path.parent
    new = not folder.exists()
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        if new or folder.name == ".projectale":
            os.chmod(folder, 0o700)
        db_path.touch(mode=0o600)
        os.chmod(db_path, 0o600)
    except OSError:
        pass  # e.g. a folder of someone else's; SQLite says so if it cannot write


class Storage:
    def __init__(self, db_path: Path):
        try:
            _private(db_path)
        except OSError as error:  # said like the database's own errors, not as a traceback
            raise sqlite3.OperationalError(error.strerror or str(error)) from error
        self.path = db_path
        self.conn = sqlite3.connect(db_path)
        try:
            self.conn.executescript(SCHEMA)
            self._move_merged_techniques()
        except BaseException:
            self.conn.close()  # Windows does not let an open file be renamed, as we advise to
            raise

    def _move_merged_techniques(self):
        """Findings of a technique that was folded into another one now name that one.
        Done once per merge: the database remembers how many merges it has seen."""
        if self.conn.execute("PRAGMA user_version").fetchone()[0] >= len(MERGED):
            return
        with self.conn:
            for old, new in MERGED.items():
                for table in ("findings", "alternatives", "ratings", "notes"):
                    # a rating or note of the same prompt under the new id already wins
                    self.conn.execute(f"UPDATE OR IGNORE {table} SET technique_id = ? "
                                      "WHERE technique_id = ?", (new, old))
                    self.conn.execute(f"DELETE FROM {table} WHERE technique_id = ?", (old,))
            self.conn.execute(f"PRAGMA user_version = {len(MERGED)}")

    def close(self):
        self.conn.close()

    def __enter__(self):
        return self

    def __exit__(self, *error):
        self.close()

    # --- sessions ---

    def save_session(self, s: Session):
        """Save a session, replacing an older copy (a session grows while it runs).

        Secrets are masked in the stored copy too, not only in what is sent.
        """
        with self.conn:
            self.conn.execute("DELETE FROM messages WHERE session_id = ?", (s.id,))
            self.conn.execute(
                "INSERT OR REPLACE INTO sessions VALUES (?, ?, ?, ?, ?, ?)",
                (s.id, s.source, s.project, s.started_at, s.ended_at, redact(s.title)),
            )
            self.conn.executemany(
                "INSERT INTO messages VALUES (?, ?, ?, ?, ?, ?, ?)",
                [(s.id, i, m.role, m.kind, redact(m.text), m.timestamp, m.tool_name)
                 for i, m in enumerate(s.messages)],
            )

    def get_session(self, session_id: str) -> Session | None:
        row = self.conn.execute(
            "SELECT id, source, project, started_at, ended_at, title FROM sessions WHERE id = ?",
            (session_id,),
        ).fetchone()
        if row is None:
            return None
        msgs = self.conn.execute(
            "SELECT role, kind, text, timestamp, tool_name FROM messages "
            "WHERE session_id = ? ORDER BY position",
            (session_id,),
        ).fetchall()
        return Session(*row, messages=[Message(*m) for m in msgs])

    def list_sessions(self) -> list[Session]:
        """All sessions, newest first, without messages (for lists in the dashboard)."""
        rows = self.conn.execute(
            "SELECT id, source, project, started_at, ended_at, title FROM sessions "
            "ORDER BY started_at DESC"
        ).fetchall()
        return [Session(*r) for r in rows]

    # --- reports ---

    def save_report(self, r: Report) -> int:
        # A rating belongs to the finding that was rated. When a new review puts a different
        # finding at the same prompt and technique, the old rating must not pass for a rating of
        # the new one.
        before = self.get_latest_report(r.session_id)
        unchanged = ({(f.message_index, f.technique_id, f.problem, f.advice)
                      for f in before.findings} if before else set())
        stale = [(r.session_id, f.message_index, f.technique_id) for f in r.findings
                 if (f.message_index, f.technique_id, f.problem, f.advice) not in unchanged]
        with self.conn:
            for table in ("ratings", "notes"):
                self.conn.executemany(f"DELETE FROM {table} WHERE session_id = ? "
                                      "AND message_index = ? AND technique_id = ?", stale)
            cur = self.conn.execute(
                "INSERT INTO reports (session_id, created_at, model) VALUES (?, ?, ?)",
                (r.session_id, r.created_at, r.model),
            )
            report_id = cur.lastrowid
            if r.good:
                self.conn.execute("INSERT INTO praise VALUES (?, ?)", (report_id, r.good))
            self.conn.executemany(
                "INSERT INTO findings VALUES (?, ?, ?, ?, ?, ?)",
                [(report_id, f.skill, f.message_index, f.problem, f.technique_id, f.advice)
                 for f in r.findings],
            )
            self.conn.executemany(
                "INSERT INTO alternatives VALUES (?, ?, ?, ?)",
                [(report_id, f.message_index, f.technique_id, f.alternative)
                 for f in r.findings if f.alternative],
            )
            self.conn.executemany(
                "INSERT INTO tips VALUES (?, ?, ?, ?, ?)",
                [(report_id, t.message_index, t.framework_id, t.why, t.example) for t in r.tips],
            )
        return report_id

    def analyzed_until(self, session_id: str) -> str | None:
        """When the session ended at its last analysis, or None if it was never analyzed."""
        row = self.conn.execute(
            "SELECT ended_at FROM sessions WHERE id = ? "
            "AND EXISTS (SELECT 1 FROM reports WHERE session_id = sessions.id)",
            (session_id,)).fetchone()
        return None if row is None else row[0] or ""

    def get_latest_report(self, session_id: str) -> Report | None:
        row = self.conn.execute(
            "SELECT id, session_id, created_at, model FROM reports "
            "WHERE session_id = ? ORDER BY id DESC LIMIT 1",
            (session_id,),
        ).fetchone()
        if row is None:
            return None
        findings = self.conn.execute(
            "SELECT skill, message_index, problem, technique_id, advice FROM findings "
            "WHERE report_id = ?",
            (row[0],),
        ).fetchall()
        alternatives = {(index, technique): advice
                        for index, technique, advice in self.conn.execute(
                            "SELECT message_index, technique_id, advice FROM alternatives "
                            "WHERE report_id = ?", (row[0],))}
        tips = self.conn.execute(
            "SELECT message_index, framework_id, why, example FROM tips WHERE report_id = ?",
            (row[0],),
        ).fetchall()
        good = self.conn.execute("SELECT good FROM praise WHERE report_id = ?",
                                 (row[0],)).fetchone()
        return Report(*row[1:], good=good[0] if good else "",
                      findings=[Finding(*f, alternative=alternatives.get((f[1], f[3]), ""))
                                for f in findings],
                      tips=[Tip(*t) for t in tips])

    # --- exercises ---

    def save_exercise(self, e: Exercise):
        with self.conn:
            self.conn.execute(
                "INSERT INTO exercises VALUES (?, ?, ?, ?, ?, ?, ?)",
                (e.created_at, e.project, e.file, e.question, e.answer, e.verdict, e.feedback),
            )

    def list_exercises(self) -> list[Exercise]:
        """Newest first."""
        rows = self.conn.execute(
            "SELECT created_at, project, file, question, answer, verdict, feedback "
            "FROM exercises ORDER BY rowid DESC"
        ).fetchall()
        return [Exercise(*r) for r in rows]

    # --- reviews: missed questions waiting to be asked again ---

    def save_review(self, project: str, question: str, card: str, due_at: str):
        with self.conn:
            self.conn.execute("INSERT OR REPLACE INTO reviews VALUES (?, ?, ?, ?)",
                              (project, question, card, due_at))

    def drop_review(self, project: str, question: str):
        with self.conn:
            self.conn.execute("DELETE FROM reviews WHERE project = ? AND question = ?",
                              (project, question))

    def get_review(self, project: str, question: str) -> str | None:
        row = self.conn.execute("SELECT card FROM reviews WHERE project = ? AND question = ?",
                                (project, question)).fetchone()
        return row[0] if row else None

    def change_review(self, project: str, question: str, old: str, new: str):
        """If its card is still the old one."""
        with self.conn:
            self.conn.execute("UPDATE reviews SET card = ? WHERE project = ? AND question = ? "
                              "AND card = ?", (new, project, question, old))

    def replace_review(self, project: str, first: str, question: str):
        """Another version of a waiting question was answered and waits in its place. The first one
        is kept aside: it returns if the new one turns out to be wrong (reject)."""
        if first == question:
            return
        with self.conn:
            row = self.conn.execute("SELECT card, due_at FROM reviews WHERE project = ? AND "
                                    "question = ?", (project, first)).fetchone()
            if row:
                card = json.loads(row[0])
                card.pop("twin", None)
                self.conn.execute("INSERT OR REPLACE INTO versions VALUES (?, ?, ?, ?, ?)", (
                    project, question, first, json.dumps(card, ensure_ascii=False), row[1]))
                self.conn.execute("DELETE FROM reviews WHERE project = ? AND question = ?",
                                  (project, first))

    def due_reviews(self, project: str, now: str = "9999") -> list[str]:
        """Oldest first. Without a time, all that wait."""
        rows = self.conn.execute("SELECT card FROM reviews WHERE project = ? AND due_at <= ? "
                                 "ORDER BY due_at", (project, now)).fetchall()
        return [r[0] for r in rows]

    def waiting_reviews(self, project: str) -> list[tuple[str, str]]:
        """(card, when it comes back), the soonest first."""
        return self.conn.execute("SELECT card, due_at FROM reviews WHERE project = ? "
                                 "ORDER BY due_at", (project,)).fetchall()

    def first_versions(self, project: str) -> dict[str, str]:
        """question -> the one it is another version of."""
        return dict(self.conn.execute("SELECT question, first FROM versions WHERE project = ?",
                                      (project,)))

    def repeats(self, project: str) -> list[tuple[str, bool]]:
        """(question, was it right) of every repeat, oldest first."""
        return [(question, bool(correct)) for question, correct in self.conn.execute(
            "SELECT question, correct FROM repeats WHERE project = ? ORDER BY created_at, rowid",
            (project,))]

    def save_repeat(self, created_at: str, project: str, question: str, correct: bool):
        with self.conn:
            self.conn.execute("INSERT INTO repeats VALUES (?, ?, ?, ?)",
                              (created_at, project, question, int(correct)))

    def repeated_last(self, project: str) -> bool:
        """Whether the latest answer in the project was to a question asked again."""
        return bool(self.conn.execute(
            "SELECT (SELECT MAX(created_at) FROM repeats WHERE project = ?)"
            " >= (SELECT MAX(created_at) FROM exercises WHERE project = ?)",
            (project, project)).fetchone()[0])

    def repeat_score(self, project: str | None = None) -> tuple[int, int]:
        """(right, answered) among the questions asked again, in one project or in all."""
        rows = self.conn.execute("SELECT project, correct FROM repeats").fetchall()
        if project:
            wanted = folder_key(project)
            rows = [r for r in rows if folder_key(r[0]) == wanted]
        return sum(r[1] for r in rows), len(rows)

    # --- confidence: was the person sure of an answer, or guessing? ---

    def save_confidence(self, created_at: str, project: str, file: str, question: str, sure: bool,
                        correct: bool):
        with self.conn:
            self.conn.execute("INSERT INTO confidence VALUES (?, ?, ?, ?, ?, ?)",
                              (created_at, project, file, question, int(sure), int(correct)))

    def sure_but_wrong(self, limit: int = 5) -> list[tuple[str, str, str]]:
        """(question, file, when) of questions whose latest answer was sure and wrong, newest first:
        the gaps the person does not know they have. Once another version of a question was
        answered, that one counts."""
        replaced = {(folder_key(project), first) for project, first in
                    self.conn.execute("SELECT project, first FROM versions")}
        latest = {}
        for created_at, project, file, question, sure, correct in self.conn.execute(
                "SELECT * FROM confidence ORDER BY created_at"):
            key = folder_key(project), question
            latest[key] = (question, file, created_at,
                           sure and not correct and key not in replaced)
        found = sorted((row for row in latest.values() if row[3]), key=lambda row: row[2],
                       reverse=True)
        return [row[:3] for row in found[:limit]]

    # --- concepts: what general knowledge a question tests, for the knowledge graph ---

    def save_concept(self, project: str, question: str, file: str, concept: str, area: str):
        with self.conn:
            self.conn.execute("INSERT OR REPLACE INTO concepts VALUES (?, ?, ?, ?, ?)",
                              (project, question, file, concept.strip(), area.strip()))

    def concept_names(self) -> list[str]:
        """Every concept asked about so far, so the model reuses a name instead of inventing a new
        one."""
        names = {}  # one per spelling that differs only in case: the latest saved
        for (name,) in self.conn.execute("SELECT concept FROM concepts ORDER BY rowid"):
            names[name.casefold()] = name
        return sorted(names.values(), key=str.casefold)

    def asked_concepts(self) -> set[tuple[str, str]]:
        """(concept, area) of every question asked or waiting."""
        waiting = [json.loads(card) for (card,) in self.conn.execute("SELECT card FROM ready")]
        return {*self.conn.execute("SELECT concept, area FROM concepts"),
                *((card.get("concept", ""), card.get("area", "")) for card in waiting)}

    def knowledge(self) -> list[tuple[str, str, str, str, str, float]]:
        """Every answer to a question with a concept, oldest first:
        (concept, area, project, file, answered_at, score). First tries score good 1, partial and
        guessed 0.5, missed 0; a question asked again scores 1, or 0.5 if right by a guess, or 0."""
        return self.conn.execute(
            "SELECT c.concept, c.area, c.project, c.file, a.at, a.score FROM concepts c"
            f" JOIN ({SCORED}) a ON a.project = c.project AND a.question = c.question"
            " ORDER BY 5").fetchall()

    # --- technologies: what a question was about and how hard it was ---

    def save_technology(self, project: str, question: str, technology: str, difficulty: str):
        with self.conn:
            self.conn.execute("INSERT OR REPLACE INTO technologies VALUES (?, ?, ?, ?)",
                              (project, question, technology, difficulty))

    def questions_about(self, names) -> set[str]:
        """Questions whose technology is one of these, in all projects."""
        return {question for question, technology in self.conn.execute(
            "SELECT question, technology FROM technologies") if technology in names}

    def technology_answers(self) -> list[tuple[str, str]]:
        """(technology, verdict) of every first answer, in all projects, oldest first."""
        return self.conn.execute(
            "SELECT t.technology, e.verdict FROM technologies t JOIN exercises e"
            " ON e.project = t.project AND e.question = t.question ORDER BY e.rowid").fetchall()

    def technology_concepts(self) -> list[tuple[str, str, float]]:
        """(technology, concept, score) of every answer, in all projects, oldest first."""
        return self.conn.execute(
            "SELECT t.technology, c.concept, a.score FROM technologies t"
            " JOIN concepts c ON c.project = t.project AND c.question = t.question"
            f" JOIN ({SCORED}) a ON a.project = t.project AND a.question = t.question"
            " ORDER BY a.at").fetchall()

    def technology_questions(self, names: list[str], limit: int = 40) -> list[str]:
        """Questions asked or waiting about these technologies, newest first. The wrong ones come
        before them: the model must not make those again."""
        rows = self.conn.execute(
            "SELECT question, technology FROM ready"
            " UNION ALL SELECT * FROM (SELECT question, technology FROM rejected"
            " ORDER BY rowid DESC)"
            " UNION ALL SELECT * FROM (SELECT question, technology FROM technologies"
            " ORDER BY rowid DESC)").fetchall()
        return [question for question, technology in rows if technology in names][:limit]

    # --- rejected: questions that turned out to be wrong ---

    def save_level(self, project: str, question: str, before: str):
        """The level in the question's technology before it was answered."""
        with self.conn:
            self.conn.execute("INSERT OR REPLACE INTO levels VALUES (?, ?, ?)",
                              (project, question, before))

    def level_before(self, project: str, question: str, technology: str) -> str | None:
        """That level, if no other first answer about the technology was given since."""
        last = self.conn.execute(
            "SELECT t.project, t.question FROM technologies t JOIN exercises e"
            " ON e.project = t.project AND e.question = t.question WHERE t.technology = ?"
            " ORDER BY e.rowid DESC LIMIT 1", (technology,)).fetchone()
        if last != (project, question):
            return None
        row = self.conn.execute("SELECT before FROM levels WHERE project = ? AND question = ?",
                                (project, question)).fetchone()
        return row[0] if row else None

    def reject(self, created_at: str, project: str, question: str, technology: str, why: str):
        """Remove a wrong question with every answer to it. Its text stays, not to be made again.
        The question it was another version of waits again."""
        with self.conn:
            self.conn.execute("INSERT OR REPLACE INTO reviews SELECT project, first, card, due_at "
                              "FROM versions WHERE project = ? AND question = ?",
                              (project, question))
            for table in ("exercises", "repeats", "confidence", "concepts", "technologies",
                          "reviews", "levels", "versions"):
                self.conn.execute(f"DELETE FROM {table} WHERE project = ? AND question = ?",
                                  (project, question))
            self.conn.execute("INSERT INTO rejected VALUES (?, ?, ?, ?, ?)",
                              (created_at, project, question, technology, why))

    def rejected_questions(self, project: str) -> list[str]:
        return [question for question, in self.conn.execute(
            "SELECT question FROM rejected WHERE project = ? ORDER BY rowid DESC", (project,))]

    # --- ready: questions made ahead, several in one request ---

    def add_ready(self, card: dict, russian: bool):
        with self.conn:
            self.conn.execute("INSERT OR IGNORE INTO ready VALUES (?, ?, ?, ?, ?)",
                              (card["question"], card["technology"], card["difficulty"],
                               int(russian), json.dumps(card, ensure_ascii=False)))

    def count_ready(self, russian: bool) -> dict[tuple[str, str], int]:
        """(technology, difficulty) -> how many questions wait."""
        return {(row[0], row[1]): row[2] for row in self.conn.execute(
            "SELECT technology, difficulty, COUNT(*) FROM ready WHERE russian = ? "
            "GROUP BY technology, difficulty", (int(russian),))}

    def take_ready(self, technology: str, difficulty: str, russian: bool) -> dict | None:
        """The oldest waiting question. It is gone from the list: two sessions never get the same
        one."""
        while True:
            row = self.conn.execute(
                "SELECT question, card FROM ready WHERE technology = ? AND difficulty = ? "
                "AND russian = ? ORDER BY rowid", (technology, difficulty, int(russian))).fetchone()
            if row is None:
                return None
            with self.conn:
                taken = self.conn.execute("DELETE FROM ready WHERE question = ?", row[:1]).rowcount
            if taken:
                return json.loads(row[1])

    # --- a project folder that was renamed or moved ---

    def asked_files(self) -> dict[str, set[str]]:
        """project -> the files its questions named."""
        found: dict[str, set[str]] = {}
        for project, file in self.conn.execute("SELECT DISTINCT project, file FROM exercises"):
            found.setdefault(project, set()).add(file)
        return found

    def move_questions(self, old: str, new: str):
        """Everything known about the questions of a project, to its new path. Sessions keep the
        path of their logs, and the permission is asked for again."""
        with self.conn:
            for table in ("exercises", "reviews", "versions", "repeats", "confidence", "concepts",
                          "technologies", "levels", "rejected"):
                self.conn.execute(f"UPDATE OR IGNORE {table} SET project = ? WHERE project = ?",
                                  (new, old))

    # --- consent: projects whose sessions and code the person allowed to send ---

    def allow(self, project: str, at: str):
        with self.conn:
            self.conn.execute("INSERT OR REPLACE INTO allowed VALUES (?, ?)",
                              (folder_key(repository(project)), at))

    def is_allowed(self, project: str) -> bool:
        return self.conn.execute("SELECT 1 FROM allowed WHERE project = ?",
                                 (folder_key(repository(project)),)).fetchone() is not None

    def allowed_projects(self) -> list[str]:
        rows = self.conn.execute("SELECT project FROM allowed ORDER BY allowed_at DESC")
        return [row[0] for row in rows]

    # --- ratings: does the person agree with a finding? ---

    def save_rating(self, session_id: str, finding: Finding, correct: bool):
        with self.conn:
            self.conn.execute(
                "INSERT OR REPLACE INTO ratings VALUES (?, ?, ?, ?)",
                (session_id, finding.message_index, finding.technique_id, int(correct)),
            )

    def get_ratings(self) -> dict[tuple[str, int, str], bool]:
        rows = self.conn.execute("SELECT * FROM ratings").fetchall()
        return {(session_id, index, technique): bool(correct)
                for session_id, index, technique, correct in rows}

    # --- notes: the person's comment and which version of the advice they preferred ---

    def save_note(self, session_id: str, finding: Finding, comment: str, choice: int):
        """choice: 1 or 2, or 0 if there was nothing to choose or neither."""
        with self.conn:
            self.conn.execute(
                "INSERT OR REPLACE INTO notes VALUES (?, ?, ?, ?, ?)",
                (session_id, finding.message_index, finding.technique_id, comment, choice),
            )

    def save_choice(self, session_id: str, finding: Finding, choice: int):
        """Which version is better, keeping a comment written earlier."""
        comment = self.get_notes().get((session_id, finding.message_index, finding.technique_id),
                                       ("", 0))[0]
        self.save_note(session_id, finding, comment, choice)

    def get_notes(self) -> dict[tuple[str, int, str], tuple[str, int]]:
        rows = self.conn.execute("SELECT * FROM notes").fetchall()
        return {(session_id, index, technique): (comment, choice)
                for session_id, index, technique, comment, choice in rows}

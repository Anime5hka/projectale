"""The base of best practices. Edit techniques.json to add more.

Each technique is paraphrased from a public document; "source" links to it.
"signs" describes what a session looks like when the technique was missing.
"""
import json
from dataclasses import dataclass
from pathlib import Path

TECHNIQUES_PATH = Path(__file__).with_name("techniques.json")
# Techniques folded into another one: old id -> the
# id that took its place. Saved findings move along.
MERGED = {
    "name-the-boundaries": "limit-the-scope",
    "remove-conflicting-instructions": "remove-contradictions",
    "say-when-you-changed-files": "mention-your-own-edits",
    "save-repeated-corrections": "mistake-to-rule",
    "check-the-setup-loaded": "ask-why-instructions-failed",
    "try-two-from-one-point": "options-then-apply",
    "record-decisions-in-the-spec": "log-decisions",
    "likely-causes-before-fix": "ask-for-root-cause",
    "define-unclear-terms": "use-numbers-not-adjectives",
    "reproduce-before-fixing": "say-how-to-reproduce",
    "quote-the-source": "read-before-claiming",
    "spec-the-how-separately": "interview-then-spec",
    "specify-edge-case-behavior": "test-edge-cases",
    "ask-for-a-format": "describe-the-result",
    "turn-request-into-choice": "options-then-apply",
    "restate-fading-rules": "keep-project-notes-short",
    "material-first-question-last": "say-what-to-take-from-each",
    "answer-only-from-given-source": "point-to-current-docs",
    "give-the-skeleton": "describe-the-result",
    "compute-with-code": "ask-for-evidence",
    "set-answer-length": "describe-the-result",
    "plan-strong-build-fast": "match-effort",
    "global-preferences": "keep-project-notes-short",
    "prune-stale-rules": "keep-project-notes-short",
    "vet-tools-before-installing": "protect-secrets",
    "sandbox-before-auto-approve": "protect-secrets",
    "start-with-default-permissions": "protect-secrets",
    "run-by-hand-before-scheduling": "prepare-unattended-run",
    "size-tasks-to-an-hour": "chain-the-steps",
    "self-rubric": "give-a-check",
    "ask-for-design-directions": "options-then-apply",
    "comment-on-the-plan-file": "plan-before-editing",
    "save-progress-state": "log-decisions",
    "refactor-in-steps": "chain-the-steps",
    "separate-material": "say-what-to-take-from-each",
    "review-against-spec": "findings-with-trigger",
    "give-the-reason": "say-what-its-for",
    "flag-direction-changes": "replan-when-facts-change",
    "insist-on-every-item": "close-out-the-plan",
    "check-loaded-instructions": "ask-why-instructions-failed",
    "say-what-the-mockup-cant-show": "give-design-rules",
    "flag-gaps-not-guess": "say-when-to-ask",
    "required-vs-nice-to-have": "say-the-scope",
    "say-what-to-do": "correct-with-a-standard",
    "trace-the-flow": "overview-first",
    "document-before-building": "overview-first",
    "ask-side-questions-separately": "park-side-ideas",
    "best-of-n": "options-then-apply",
    "review-again-after-fixes": "findings-with-trigger",
    "point-at-the-screenshot-detail": "say-what-to-take-from-each",
    "try-a-few-first": "inventory-before-sweeping-change",
    "scope-rules-by-area": "keep-project-notes-short",
}


@dataclass
class Technique:
    id: str
    skill: str     # one of models.SKILLS
    name: str
    summary: str
    signs: str
    source: str
    details: str
    example: str
    not_a_problem_when: str  # guards the analyzer against false alarms


@dataclass
class Framework:
    """A way of thinking or of setting a task. Offered as an idea, not as a mistake."""
    id: str
    name: str
    how: str
    use_when: str


def _translated(items: list[dict], lang: str) -> list[dict]:
    """Names and short descriptions in the interface language. The analyzer always reads English."""
    if lang != "ru":
        return items
    names = json.loads(TECHNIQUES_PATH.with_name("techniques.ru.json").read_text(encoding="utf-8"))
    return [{**item, **names.get(item["id"], {})} for item in items]


def load_frameworks(path: Path = TECHNIQUES_PATH.with_name("frameworks.json"),
                    lang: str = "en") -> list[Framework]:
    return [Framework(**item)
            for item in _translated(json.loads(path.read_text(encoding="utf-8")), lang)]


def load_techniques(path: Path = TECHNIQUES_PATH, lang: str = "en") -> list[Technique]:
    return [Technique(**item)
            for item in _translated(json.loads(path.read_text(encoding="utf-8")), lang)]

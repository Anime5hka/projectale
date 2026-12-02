"""The base of best practices. Edit techniques.json to add more.

Each technique is paraphrased from a public document; "source" links to it.
"signs" describes what a session looks like when the technique was missing.
"""
import json
from dataclasses import dataclass
from pathlib import Path

TECHNIQUES_PATH = Path(__file__).with_name("techniques.json")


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


def load_techniques(path: Path = TECHNIQUES_PATH) -> list[Technique]:
    return [Technique(**item) for item in json.loads(path.read_text(encoding="utf-8"))]

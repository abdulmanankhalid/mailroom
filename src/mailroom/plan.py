import json
from dataclasses import dataclass
from pathlib import Path

from mailroom.issue import Issue, fill_placeholders, subject_text
from mailroom.subscribers import Subscriber


@dataclass
class Entry:
    to: str
    subject: str
    text: str


@dataclass
class Plan:
    run_date: str
    entries: list[Entry]


def make_plan(issue: Issue, subscribers: list[Subscriber], run_date: str) -> Plan:
    entries: list[Entry] = []
    for subscriber in subscribers:
        filled = fill_placeholders(issue, subscriber.first_name)
        entries.append(Entry(subscriber.email, subject_text(filled), filled.body))
    return Plan(run_date, entries)


def write_plan(plan: Plan, path: str) -> None:
    entries = [{"to": entry.to, "subject": entry.subject, "text": entry.text} for entry in plan.entries]
    text = json.dumps({"run_date": plan.run_date, "entries": entries}, indent=2, ensure_ascii=False)
    Path(path).parent.mkdir(exist_ok=True)
    Path(path).write_text(text + "\n", encoding="utf-8")

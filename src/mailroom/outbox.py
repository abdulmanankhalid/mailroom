import json
from dataclasses import dataclass
from pathlib import Path

from mailroom.mailer import Sent
from mailroom.plan import Plan
from mailroom.subscribers import Subscriber


@dataclass
class SentRecord:
    id: str
    recipient: str
    status: str


def status_of(result: Sent | None) -> str:
    if result is None:
        return "refused"
    if result.id == "":
        return "status code " + str(result.status_code) + ", " + result.message
    return "sent"


def make_records(plan: Plan, results: list[Sent | None]) -> list[SentRecord]:
    records: list[SentRecord] = []
    for index in range(len(plan.entries)):
        result = results[index]
        email_id = ""
        if result is not None:
            email_id = result.id
        records.append(SentRecord(email_id, plan.entries[index].to, status_of(result)))
    return records


def write_sent(records: list[SentRecord], path: str) -> None:
    rows = [{"id": record.id, "recipient": record.recipient, "status": record.status} for record in records]
    text = json.dumps(rows, indent=2, ensure_ascii=False)
    Path(path).parent.mkdir(exist_ok=True)
    Path(path).write_text(text + "\n", encoding="utf-8")


def read_sent(path: str) -> list[SentRecord]:
    rows: list[dict[str, object]] = json.loads(Path(path).read_text(encoding="utf-8"))
    return [SentRecord(str(row["id"]), str(row["recipient"]), str(row["status"])) for row in rows]


def group_of(recipient: str, subscribers: list[Subscriber]) -> str:
    for subscriber in subscribers:
        if subscriber.email == recipient:
            return subscriber.group
    return ""


def count_sent_to_group(records: list[SentRecord], subscribers: list[Subscriber], group: str) -> int:
    total = 0
    for record in records:
        if record.status == "sent" and group_of(record.recipient, subscribers) == group:
            total = total + 1
    return total


def failed_records(records: list[SentRecord]) -> list[SentRecord]:
    return [record for record in records if record.status != "sent"]

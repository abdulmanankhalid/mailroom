import csv
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

COLUMNS = ["first_name", "last_name", "email", "group", "joined_on", "consent"]


@dataclass
class Subscriber:
    first_name: str
    last_name: str
    email: str
    group: str
    joined_on: date
    consent: str


@dataclass
class Problem:
    row: int
    field: str
    reason: str


@dataclass
class Report:
    subscribers: list[Subscriber]
    problems: list[Problem]


def cell(row: dict[str, str | None], field: str) -> str:
    value = row[field]
    if value is None:
        return ""
    return value


def read_date(text: str) -> date | None:
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def is_email(email: str) -> bool:
    parts = email.split("@")
    return len(parts) == 2 and parts[0] != "" and parts[1] != ""


def is_group(group: str) -> bool:
    return group == "small-business" or group == "online-stores" or group == "agencies"


def shape_problems(row: dict[str, str | None], row_number: int) -> list[Problem]:
    problems: list[Problem] = []
    if not is_email(cell(row, "email")):
        problems.append(Problem(row_number, "email", "is not an email address"))
    if not is_group(cell(row, "group")):
        problems.append(Problem(row_number, "group", "is not small-business, online-stores or agencies"))
    if read_date(cell(row, "joined_on")) is None:
        problems.append(Problem(row_number, "joined_on", "is not a YYYY-MM-DD date"))
    if cell(row, "consent") == "":
        problems.append(Problem(row_number, "consent", "is empty"))
    return problems


def make_subscriber(row: dict[str, str | None]) -> Subscriber:
    return Subscriber(
        first_name=cell(row, "first_name"),
        last_name=cell(row, "last_name"),
        email=cell(row, "email"),
        group=cell(row, "group"),
        joined_on=date.fromisoformat(cell(row, "joined_on")),
        consent=cell(row, "consent"),
    )


def rule_problems(subscriber: Subscriber, row_number: int, run_date: str) -> list[Problem]:
    problems: list[Problem] = []
    parts = subscriber.email.split("@")
    if parts[1] != "example.com":
        problems.append(Problem(row_number, "email", "is not at example.com"))
    if subscriber.joined_on > date.fromisoformat(run_date):
        problems.append(Problem(row_number, "joined_on", "is after the run date"))
    return problems


def follows_our_rules(subscriber: Subscriber, run_date: str) -> bool:
    return rule_problems(subscriber, 0, run_date) == []


def is_utf_8(path: str) -> bool:
    try:
        Path(path).read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return False
    return True


def has_right_columns(path: str) -> bool:
    first_line = Path(path).read_text(encoding="utf-8").split("\n")[0]
    columns = first_line.strip().split(",")
    if len(columns) != len(COLUMNS):
        return False
    for column in COLUMNS:
        if column not in columns:
            return False
    return True


def read_subscribers(path: str, run_date: str) -> Report:
    report = Report([], [])
    with open(path, encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        for row in reader:
            row_number = reader.line_num
            problems = shape_problems(row, row_number)
            if problems == []:
                subscriber = make_subscriber(row)
                problems = rule_problems(subscriber, row_number, run_date)
                if problems == []:
                    report.subscribers.append(subscriber)
            report.problems = report.problems + problems
    return report


def count_all(subscribers: list[Subscriber]) -> int:
    total = 0
    for subscriber in subscribers:
        total = total + 1
    return total


def count_group(subscribers: list[Subscriber], group: str) -> int:
    total = 0
    for subscriber in subscribers:
        if subscriber.group == group:
            total = total + 1
    return total


def count_recent(subscribers: list[Subscriber], days: int, run_date: str) -> int:
    end = date.fromisoformat(run_date)
    start = end - timedelta(days=days)
    total = 0
    for subscriber in subscribers:
        if subscriber.joined_on >= start and subscriber.joined_on <= end:
            total = total + 1
    return total


def next_send(run_date: str) -> str:
    start = date.fromisoformat(run_date)
    day = start
    while day.month == start.month:
        day = day + timedelta(days=1)
    while day.weekday() != 0:
        day = day + timedelta(days=1)
    return day.isoformat()

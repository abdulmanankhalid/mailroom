import csv
from dataclasses import dataclass
from datetime import date, timedelta


@dataclass
class Subscriber:
    first_name: str
    last_name: str
    email: str
    group: str
    joined_on: date
    consent: str


def make_subscriber(row: dict[str, str]) -> Subscriber:
    return Subscriber(
        first_name=row["first_name"],
        last_name=row["last_name"],
        email=row["email"],
        group=row["group"],
        joined_on=date.fromisoformat(row["joined_on"]),
        consent=row["consent"],
    )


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


def check_subscriber(row: dict[str, str]) -> Subscriber | None:
    joined_on = read_date(row["joined_on"])
    if joined_on is None or not is_email(row["email"]) or not is_group(row["group"]) or row["consent"] == "":
        return None
    return Subscriber(
        first_name=row["first_name"],
        last_name=row["last_name"],
        email=row["email"],
        group=row["group"],
        joined_on=joined_on,
        consent=row["consent"],
    )


def read_subscribers(path: str) -> list[Subscriber]:
    with open(path) as file:
        return [make_subscriber(row) for row in csv.DictReader(file)]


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

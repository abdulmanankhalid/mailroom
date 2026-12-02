import csv
from dataclasses import dataclass
from datetime import date

from mailroom.subscribers import Subscriber


@dataclass
class Signup:
    first_name: str
    subscriber: Subscriber | None


def read_date(text: str) -> date | None:
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def is_example_email(email: str) -> bool:
    parts = email.split("@")
    return len(parts) == 2 and parts[1] == "example.com"


def is_group(group: str) -> bool:
    return group == "small-business" or group == "online-stores" or group == "agencies"


def make_signup(row: dict[str, str], run_date: str) -> Signup:
    joined_on = read_date(row["joined_on"])
    if joined_on is None or joined_on > date.fromisoformat(run_date):
        return Signup(row["first_name"], None)
    if not is_example_email(row["email"]) or not is_group(row["group"]) or row["consent"] == "":
        return Signup(row["first_name"], None)
    subscriber = Subscriber(
        first_name=row["first_name"],
        last_name=row["last_name"],
        email=row["email"],
        group=row["group"],
        joined_on=joined_on,
        consent=row["consent"],
    )
    return Signup(row["first_name"], subscriber)


def read_signups(path: str, run_date: str) -> list[Signup]:
    with open(path) as file:
        return [make_signup(row, run_date) for row in csv.DictReader(file)]

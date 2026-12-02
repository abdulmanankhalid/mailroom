import csv
from dataclasses import dataclass
from datetime import date

from mailroom.subscribers import Subscriber, check_subscriber


@dataclass
class Signup:
    first_name: str
    subscriber: Subscriber | None


def follows_our_rules(subscriber: Subscriber, run_date: str) -> bool:
    parts = subscriber.email.split("@")
    at_example_com = len(parts) == 2 and parts[1] == "example.com"
    return at_example_com and subscriber.joined_on <= date.fromisoformat(run_date)


def make_signup(row: dict[str, str], run_date: str) -> Signup:
    subscriber = check_subscriber(row)
    if subscriber is None or not follows_our_rules(subscriber, run_date):
        return Signup(row["first_name"], None)
    return Signup(row["first_name"], subscriber)


def read_signups(path: str, run_date: str) -> list[Signup]:
    with open(path) as file:
        return [make_signup(row, run_date) for row in csv.DictReader(file)]

import csv
import sys
from datetime import date, timedelta


def read_subscribers(path: str) -> list[dict[str, str]]:
    with open(path) as file:
        return [row for row in csv.DictReader(file)]


def count_all(subscribers: list[dict[str, str]]) -> int:
    total = 0
    for subscriber in subscribers:
        total = total + 1
    return total


def count_group(subscribers: list[dict[str, str]], group: str) -> int:
    total = 0
    for subscriber in subscribers:
        if subscriber["group"] == group:
            total = total + 1
    return total


def count_recent(subscribers: list[dict[str, str]], days: int, run_date: str) -> int:
    end = date.fromisoformat(run_date)
    start = end - timedelta(days=days)
    total = 0
    for subscriber in subscribers:
        joined_on = date.fromisoformat(subscriber["joined_on"])
        if joined_on >= start and joined_on <= end:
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


def check_subject(issue_text: str) -> list[str]:
    first_line = issue_text.split("\n")[0]
    parts = first_line.split("Subject:")
    if len(parts) == 1 or parts[0] != "":
        return ["missing"]
    subject = parts[1].strip()
    if subject == "":
        return ["empty"]
    if len(subject) > 50:
        return ["too long"]
    return []


for word in sys.argv:
    if word == "subscribers":
        subscribers = read_subscribers("data/subscribers.csv")
        print("Total:", count_all(subscribers))
        for group in ["small-business", "online-stores", "agencies"]:
            print(group + ":", count_group(subscribers, group))

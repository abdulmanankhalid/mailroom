import csv
import sys
from datetime import date, timedelta
from pathlib import Path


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
    parts = ("\n" + first_line).split("\nSubject:")
    if len(parts) == 1:
        return ["missing"]
    subject = parts[1].strip()
    if subject == "":
        return ["empty"]
    if len(subject) > 50:
        return ["too long"]
    return []


def read_issue(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")


def count_text(text: str, piece: str) -> int:
    return len(text.split(piece)) - 1


def has_preview(issue_text: str) -> bool:
    parts = issue_text.split("\nPreview:")
    return len(parts) > 1 and count_text(parts[0], "\n") == 0


def get_preview(issue_text: str) -> str:
    if not has_preview(issue_text):
        return ""
    return issue_text.split("\nPreview:")[1].split("\n")[0].strip()


def get_body(issue_text: str) -> str:
    top_lines = 1
    if has_preview(issue_text):
        top_lines = 2
    body = ""
    line_number = 1
    for line in issue_text.split("\n"):
        if line_number > top_lines:
            body = body + line + "\n"
        line_number = line_number + 1
    return body


def has_one_link(body: str) -> bool:
    return count_text(body, "](") == 1 and count_text(body, "](https://") == 1


def is_reason_line(line: str) -> bool:
    parts = line.split("You're getting this because")
    return len(parts) > 1 and parts[0] == ""


def is_unsubscribe_line(line: str) -> bool:
    return count_text(line, "Unsubscribe: {{unsubscribe_url}}") > 0


def has_sign_off(body: str) -> bool:
    second_last = ""
    last = ""
    for line in body.split("\n"):
        if line.strip() != "" and not is_reason_line(line) and not is_unsubscribe_line(line):
            second_last = last
            last = line
    return second_last.strip() == "Talk soon," and last.strip() == "The Quaror team"


def has_footer(body: str) -> bool:
    second_last = ""
    last = ""
    for line in body.split("\n"):
        if line.strip() != "":
            second_last = last
            last = line
    return is_reason_line(second_last) and is_unsubscribe_line(last)


def has_problem(issue_text: str, problem: str) -> bool:
    body = get_body(issue_text)
    if problem == "preview missing":
        return not has_preview(issue_text)
    if problem == "preview empty":
        return has_preview(issue_text) and get_preview(issue_text) == ""
    if problem == "preview too long":
        return len(get_preview(issue_text)) > 90
    if problem == "no greeting":
        return count_text(body, "{{first_name}}") == 0
    if problem == "not exactly one link":
        return not has_one_link(body)
    if problem == "no sign-off":
        return not has_sign_off(body)
    if problem == "no footer":
        return not has_footer(body)
    return check_subject(issue_text) == [problem]


def check_issue(issue_text: str) -> list[str]:
    problems = ["missing", "empty", "too long", "preview missing", "preview empty", "preview too long", "no greeting", "not exactly one link", "no sign-off", "no footer"]
    return [problem for problem in problems if has_problem(issue_text, problem)]


for word in sys.argv:
    if word == "subscribers":
        subscribers = read_subscribers("data/subscribers.csv")
        print("Total:", count_all(subscribers))
        for group in ["small-business", "online-stores", "agencies"]:
            print(group + ":", count_group(subscribers, group))

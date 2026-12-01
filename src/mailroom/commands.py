import sys
from pathlib import Path

from mailroom.checks import check_issue
from mailroom.issue import read_issue
from mailroom.subscribers import count_all, count_group, read_subscribers


def problem_line(problem: str) -> str:
    if problem == "missing" or problem == "empty" or problem == "too long":
        return "subject " + problem
    return problem


def run_check(words: list[str]) -> None:
    if len(words) != 3:
        print("Usage: mailroom check <issue file>")
        sys.exit(1)
    path = words[2]
    if not Path(path).is_file():
        print("File not found:", path)
        sys.exit(1)
    problems = check_issue(read_issue(path))
    if problems == []:
        print("OK")
        sys.exit(0)
    for problem in problems:
        print(problem_line(problem))
    sys.exit(1)


def main() -> None:
    for word in sys.argv:
        if word == "subscribers":
            subscribers = read_subscribers("data/subscribers.csv")
            print("Total:", count_all(subscribers))
            for group in ["small-business", "online-stores", "agencies"]:
                print(group + ":", count_group(subscribers, group))
        if word == "check":
            run_check(sys.argv)

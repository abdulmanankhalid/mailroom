import argparse
import sys
from datetime import date
from pathlib import Path

from mailroom.checks import check_issue
from mailroom.issue import read_issue
from mailroom.subscribers import count_all, count_group, count_recent, next_send, read_subscribers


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


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mailroom")
    parser.add_argument("command")
    parser.add_argument("--run-date", type=date.fromisoformat, default=date.today())
    return parser


def run_subscribers() -> None:
    parser = make_parser()
    parser.add_argument("--since-days", type=int)
    args = parser.parse_args()
    subscribers = read_subscribers("data/subscribers.csv")
    if args.since_days is None:
        print("Total:", count_all(subscribers))
        for group in ["small-business", "online-stores", "agencies"]:
            print(group + ":", count_group(subscribers, group))
    else:
        count = count_recent(subscribers, args.since_days, args.run_date.isoformat())
        print("Joined in the last", args.since_days, "days:", count)


def run_next_send() -> None:
    args = make_parser().parse_args()
    print(next_send(args.run_date.isoformat()))


def main() -> None:
    for word in sys.argv:
        if word == "subscribers":
            run_subscribers()
        if word == "next-send":
            run_next_send()
        if word == "check":
            run_check(sys.argv)

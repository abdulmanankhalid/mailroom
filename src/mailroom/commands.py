import argparse
import sys
from datetime import date
from pathlib import Path

from mailroom.checks import check_issue
from mailroom.issue import read_issue
from mailroom.signups import read_signups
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


def run_import() -> None:
    parser = make_parser()
    parser.add_argument("file")
    args = parser.parse_args()
    if not Path(args.file).is_file():
        print("File not found:", args.file)
        sys.exit(1)
    for signup in read_signups(args.file, args.run_date.isoformat()):
        if signup.subscriber is None:
            print("rejected", signup.first_name)
        else:
            print("accepted", signup.first_name)
    sys.exit(0)


def is_command(word: str) -> bool:
    return word == "subscribers" or word == "next-send" or word == "check" or word == "import"


def show_usage(code: int) -> None:
    print("Usage: mailroom subscribers | mailroom next-send | mailroom check <issue file>")
    sys.exit(code)


def main() -> None:
    if len(sys.argv) == 2 and (sys.argv[1] == "--help" or sys.argv[1] == "-h"):
        show_usage(0)
    commands = [word for word in sys.argv if is_command(word)]
    if commands == []:
        show_usage(1)
    if commands[0] == "check":
        run_check(sys.argv)
    if len(commands) > 1:
        show_usage(1)
    if commands[0] == "subscribers":
        run_subscribers()
    if commands[0] == "next-send":
        run_next_send()
    if commands[0] == "import":
        run_import()

import argparse
import sys
from datetime import date
from pathlib import Path

from mailroom.checks import check_issue
from mailroom.issue import read_issue
from mailroom.subscribers import Problem, Report, count_all, count_group, count_recent, has_right_columns, is_utf_8, next_send, read_subscribers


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


def read_or_stop(path: str, run_date: str) -> Report:
    if not Path(path).is_file():
        print("File not found:", path)
        sys.exit(2)
    if not is_utf_8(path):
        print("Cannot read " + path + ": save it as UTF-8")
        sys.exit(2)
    if not has_right_columns(path):
        print("Wrong columns in " + path + ": need first_name, last_name, email, group, joined_on, consent")
        sys.exit(2)
    return read_subscribers(path, run_date)


def problem_text(problem: Problem) -> str:
    return "row " + str(problem.row) + ", " + problem.field + ": " + problem.reason


def print_problems(problems: list[Problem]) -> None:
    for problem in problems:
        print(problem_text(problem))


def run_subscribers() -> None:
    parser = make_parser()
    parser.add_argument("--since-days", type=int)
    args = parser.parse_args()
    report = read_or_stop("data/subscribers.csv", args.run_date.isoformat())
    if report.problems != []:
        print_problems(report.problems)
        sys.exit(1)
    subscribers = report.subscribers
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
    report = read_or_stop(args.file, args.run_date.isoformat())
    for subscriber in report.subscribers:
        print("accepted", subscriber.first_name)
    print_problems(report.problems)
    if report.problems != []:
        sys.exit(1)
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

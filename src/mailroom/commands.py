import argparse
import os
import sys
import time
from datetime import date
from pathlib import Path

import httpx

from mailroom.checks import check_issue
from mailroom.guard import guard_problems, read_tool_call, reading_problem
from mailroom.issue import Issue, fill_placeholders, read_issue
from mailroom.mailer import Sent, address_of, email_status, make_client, refusal, send_email, send_plan, send_plan_at_once
from mailroom.outbox import count_sent_to_group, failed_records, make_records, read_sent, write_sent
from mailroom.plan import Plan, make_plan, write_plan
from mailroom.subscribers import Problem, Report, count_all, count_group, count_recent, has_right_columns, is_utf_8, next_send, read_subscribers

SENT_FILE = "outbox/sent.json"
SUBSCRIBERS_FILE = "data/subscribers.csv"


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
    parser.add_argument("--subscribers", default=SUBSCRIBERS_FILE)
    args = parser.parse_args()
    report = read_or_stop(args.subscribers, args.run_date.isoformat())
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


def checked_issue_or_stop(path: str) -> Issue:
    if not Path(path).is_file():
        print("File not found:", path)
        sys.exit(2)
    issue = read_issue(path)
    problems = check_issue(issue)
    if problems != []:
        for problem in problems:
            print(problem_line(problem))
        sys.exit(1)
    return issue


def time_line(count: int, seconds: float) -> str:
    return "Sent " + str(count) + " emails in " + str(round(seconds, 1)) + " seconds"


def failure_lines(plan: Plan, results: list[Sent | None]) -> list[str]:
    lines: list[str] = []
    for index in range(len(plan.entries)):
        entry = plan.entries[index]
        result = results[index]
        start = "email " + str(index + 1) + ", " + entry.to + ": "
        if result is None:
            lines.append(start + "refused")
        elif result.id == "":
            lines.append(start + "status code " + str(result.status_code) + ", " + result.message)
    return lines


def say_too_slow(address: str) -> None:
    print("Cannot reach " + address + ": the server did not answer in time.")
    print("It may have sent the email. Check the inbox at " + address + "/emails before you send again.")
    sys.exit(2)


def say_not_running(address: str) -> None:
    print("Cannot reach " + address + ": the practice server is not running.")
    print("Start it with: uv run python practice_server.py")
    sys.exit(2)


def send_whole_plan(plan: Plan, latency: float, at_once: int | None) -> None:
    environment = dict(os.environ)
    address = server_address(environment)
    key = api_key(environment)
    start = time.perf_counter()
    try:
        if at_once is None:
            results = send_plan(make_client(address, key), plan, latency)
        else:
            results = send_plan_at_once(address, key, plan, latency, at_once)
    except httpx.TimeoutException:
        say_too_slow(address)
        return
    except httpx.TransportError:
        say_not_running(address)
        return
    seconds = time.perf_counter() - start
    write_sent(make_records(plan, results), SENT_FILE)
    lines = failure_lines(plan, results)
    for line in lines:
        print(line)
    print(time_line(len(plan.entries) - len(lines), seconds))
    if lines != []:
        sys.exit(1)


def run_send() -> None:
    parser = make_parser()
    parser.add_argument("issue")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--latency", type=float, default=0.0)
    parser.add_argument("--at-once", type=int)
    parser.add_argument("--subscribers", default=SUBSCRIBERS_FILE)
    args = parser.parse_args()
    issue = checked_issue_or_stop(args.issue)
    if args.at_once is not None and args.at_once < 1:
        print("--at-once must be 1 or more")
        sys.exit(1)
    run_date = args.run_date.isoformat()
    report = read_or_stop(args.subscribers, run_date)
    if report.problems != []:
        print_problems(report.problems)
        sys.exit(1)
    plan = make_plan(issue, report.subscribers, run_date)
    if not args.dry_run:
        send_whole_plan(plan, args.latency, args.at_once)
        return
    write_plan(plan, "outbox/plan.json")
    print("Wrote outbox/plan.json:", len(plan.entries), "emails for", run_date)


def server_address(environment: dict[str, str]) -> str:
    return environment.get("RESEND_API_URL", "http://localhost:4000")


def api_key(environment: dict[str, str]) -> str:
    return environment.get("RESEND_API_KEY", "re_practice")


def send_one(client: httpx.Client, issue_path: str, to: str) -> None:
    issue = checked_issue_or_stop(issue_path)
    address = address_of(client)
    reason = refusal(address, to)
    if reason != "":
        print("Refusing to send: " + reason)
        sys.exit(2)
    try:
        sent = send_email(client, to, fill_placeholders(issue, "there"))
        if sent is None:
            sys.exit(2)
        print("status code:", sent.status_code)
        if sent.id == "":
            print(sent.message)
            sys.exit(1)
        print("id:", sent.id)
        lookup = email_status(client, sent.id)
        if lookup.status_code == 404:
            print("Unknown email id: " + sent.id)
            sys.exit(1)
        if lookup.status_code != 200:
            print("Status lookup failed: status code " + str(lookup.status_code) + ", " + lookup.message)
            sys.exit(1)
        if lookup.last_event == "":
            print("Status lookup failed: the answer has no last_event")
            sys.exit(1)
        print("status:", lookup.last_event)
    except httpx.TimeoutException:
        say_too_slow(address)
    except httpx.TransportError:
        say_not_running(address)


def run_send_one() -> None:
    parser = make_parser()
    parser.add_argument("issue")
    parser.add_argument("--to", required=True)
    args = parser.parse_args()
    environment = dict(os.environ)
    client = make_client(server_address(environment), api_key(environment))
    send_one(client, args.issue, args.to)


def run_report() -> None:
    parser = make_parser()
    parser.add_argument("--subscribers", default=SUBSCRIBERS_FILE)
    args = parser.parse_args()
    if not Path(SENT_FILE).is_file():
        print("File not found: " + SENT_FILE + ". Run mailroom send first.")
        sys.exit(2)
    report = read_or_stop(args.subscribers, args.run_date.isoformat())
    if report.problems != []:
        print_problems(report.problems)
        sys.exit(1)
    records = read_sent(SENT_FILE)
    for group in ["small-business", "online-stores", "agencies"]:
        print(group + ":", count_sent_to_group(records, report.subscribers, group))
    failures = failed_records(records)
    if failures == []:
        print("No failures")
        return
    for record in failures:
        print("failed, " + record.recipient + ": " + record.status)
    sys.exit(1)


def guard(text: str) -> None:
    call = read_tool_call(text)
    if call is None:
        print("Cannot read the tool call: " + reading_problem(text), file=sys.stderr)
        sys.exit(2)
    problems = guard_problems(call)
    for problem in problems:
        print("Refusing to send: " + problem, file=sys.stderr)
    if problems != []:
        sys.exit(2)
    sys.exit(0)


def run_guard() -> None:
    guard(sys.stdin.read())


def is_command(word: str) -> bool:
    commands = ["subscribers", "next-send", "check", "import", "send", "send-one", "report", "guard"]
    return word in commands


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
    if commands[0] == "send":
        run_send()
    if commands[0] == "send-one":
        run_send_one()
    if commands[0] == "report":
        run_report()
    if commands[0] == "guard":
        run_guard()

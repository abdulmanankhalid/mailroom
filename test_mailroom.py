import asyncio
import json
import sys
import time
from collections.abc import Mapping
from datetime import date
from pathlib import Path
from typing import Any

import httpx
import pytest
import resend
from resend.http_client import HTTPClient

import mailroom
import mailroom.commands

FILE = "data/subscribers.csv"


def sample_subscriber(email: str, joined_on: str) -> mailroom.Subscriber:
    return mailroom.Subscriber(
        first_name="Sam",
        last_name="Lee",
        email=email,
        group="agencies",
        joined_on=date.fromisoformat(joined_on),
        consent="waitlist form",
    )


def subscriber_who_joined(joined_on: str) -> mailroom.Subscriber:
    return sample_subscriber("sam.lee@example.com", joined_on)


def test_there_are_24_subscribers_in_total() -> None:
    subscribers = mailroom.read_subscribers(FILE, "2026-11-20").subscribers
    assert mailroom.count_all(subscribers) == 24


def test_small_business_has_8_subscribers() -> None:
    subscribers = mailroom.read_subscribers(FILE, "2026-11-20").subscribers
    assert mailroom.count_group(subscribers, "small-business") == 8


def test_online_stores_has_8_subscribers() -> None:
    subscribers = mailroom.read_subscribers(FILE, "2026-11-20").subscribers
    assert mailroom.count_group(subscribers, "online-stores") == 8


def test_agencies_has_8_subscribers() -> None:
    subscribers = mailroom.read_subscribers(FILE, "2026-11-20").subscribers
    assert mailroom.count_group(subscribers, "agencies") == 8


def test_7_subscribers_joined_in_the_last_30_days() -> None:
    subscribers = mailroom.read_subscribers(FILE, "2026-11-20").subscribers
    assert mailroom.count_recent(subscribers, 30, "2026-11-20") == 7


def test_someone_who_joined_exactly_30_days_ago_counts() -> None:
    subscribers = [subscriber_who_joined("2026-10-21")]
    assert mailroom.count_recent(subscribers, 30, "2026-11-20") == 1


def test_someone_who_joined_after_the_run_date_does_not_count() -> None:
    subscribers = [subscriber_who_joined("2026-11-21")]
    assert mailroom.count_recent(subscribers, 30, "2026-11-20") == 0


def test_next_send_is_first_monday_of_next_month() -> None:
    assert mailroom.next_send("2026-11-20") == "2026-12-07"


def test_next_send_skips_a_first_monday_that_is_today() -> None:
    assert mailroom.next_send("2026-12-07") == "2027-01-04"


def test_next_send_from_the_last_day_of_the_year_is_in_january() -> None:
    assert mailroom.next_send("2026-12-31") == "2027-01-04"


def test_a_normal_subject_has_no_problems() -> None:
    issue_text = "Subject: Quaror Agent Notes starts Monday\n\nHi there"
    assert mailroom.check_subject(mailroom.Issue(issue_text)) == []


def test_a_subject_of_50_characters_has_no_problems() -> None:
    issue_text = "Subject: Your Quaror agent goes live on Monday, ready to go\n\nHi there"
    assert mailroom.check_subject(mailroom.Issue(issue_text)) == []


def test_a_subject_of_51_characters_is_too_long() -> None:
    issue_text = "Subject: Your Quaror agent goes live on Monday, ready to go.\n\nHi there"
    assert mailroom.check_subject(mailroom.Issue(issue_text)) == ["too long"]


def test_an_empty_subject_is_empty() -> None:
    issue_text = "Subject:\n\nHi there"
    assert mailroom.check_subject(mailroom.Issue(issue_text)) == ["empty"]


def test_a_subject_of_only_spaces_is_empty() -> None:
    issue_text = "Subject:     \n\nHi there"
    assert mailroom.check_subject(mailroom.Issue(issue_text)) == ["empty"]


def test_no_subject_line_is_missing() -> None:
    issue_text = "Hi there"
    assert mailroom.check_subject(mailroom.Issue(issue_text)) == ["missing"]


def test_subject_length_is_what_len_counts_so_this_emoji_is_2() -> None:
    subject = "👍🏽 Thanks for joining Quaror Agent Notes this week"
    assert len(subject) == 50
    assert mailroom.check_subject(mailroom.Issue("Subject: " + subject + "\n\nHi there")) == []
    assert mailroom.check_subject(mailroom.Issue("Subject: " + subject + "!\n\nHi there")) == ["too long"]


TOP = "Subject: Quaror Agent Notes starts Monday\nPreview: We build your agent and run it.\n\n"
GREETING = "Hi {{first_name}},\n\n"
LINK = "[Book a call](https://quaror.example/call)\n\n"
HTTP_LINK = "[See prices](http://quaror.example/prices)\n\n"
SIGN_OFF = "Talk soon,\nThe Quaror team\n\n"
FOOTER = "You're getting this because you joined the waitlist.\nUnsubscribe: {{unsubscribe_url}}\n"


def test_issue_01_has_no_problems() -> None:
    issue = mailroom.read_issue("issues/issue-01.md")
    assert mailroom.check_issue(issue) == []


def test_a_preview_of_91_characters_is_one_problem() -> None:
    top = "Subject: Quaror Agent Notes starts Monday\nPreview: We build an AI agent for your business and keep it running. Book one free setup call today!\n\n"
    issue_text = top + GREETING + LINK + SIGN_OFF + FOOTER
    assert mailroom.check_issue(mailroom.Issue(issue_text)) == ["preview too long"]


def test_no_first_name_in_the_body_is_one_problem() -> None:
    issue_text = TOP + "Hi there,\n\n" + LINK + SIGN_OFF + FOOTER
    assert mailroom.check_issue(mailroom.Issue(issue_text)) == ["no greeting"]


def test_two_links_one_of_them_http_is_two_problems() -> None:
    issue_text = TOP + GREETING + LINK + HTTP_LINK + SIGN_OFF + FOOTER
    assert mailroom.check_issue(mailroom.Issue(issue_text)) == ["not exactly one link", "link not https"]


def test_no_footer_and_no_greeting_is_two_problems() -> None:
    issue_text = TOP + "Hi there,\n\n" + LINK + SIGN_OFF
    assert mailroom.check_issue(mailroom.Issue(issue_text)) == ["no greeting", "no footer"]


def test_no_preview_line_is_one_problem() -> None:
    top = "Subject: Quaror Agent Notes starts Monday\n\n"
    issue_text = top + GREETING + LINK + SIGN_OFF + FOOTER
    assert mailroom.check_issue(mailroom.Issue(issue_text)) == ["preview missing"]


def test_an_empty_preview_is_one_problem() -> None:
    top = "Subject: Quaror Agent Notes starts Monday\nPreview:\n\n"
    issue_text = top + GREETING + LINK + SIGN_OFF + FOOTER
    assert mailroom.check_issue(mailroom.Issue(issue_text)) == ["preview empty"]


def test_a_long_subject_is_too_long_even_with_a_second_subject_label() -> None:
    issue_text = "Subject: Hi Subject: Your Quaror agent goes live on Monday, ready to go\n\nHi there"
    assert mailroom.check_subject(mailroom.Issue(issue_text)) == ["too long"]


def test_no_sign_off_is_one_problem() -> None:
    issue_text = TOP + GREETING + LINK + FOOTER
    assert mailroom.check_issue(mailroom.Issue(issue_text)) == ["no sign-off"]


def test_no_preview_with_the_greeting_on_line_2_is_one_problem() -> None:
    top = "Subject: Quaror Agent Notes starts Monday\n"
    issue_text = top + GREETING + LINK + SIGN_OFF + FOOTER
    assert mailroom.check_issue(mailroom.Issue(issue_text)) == ["preview missing"]


def test_preview_length_is_what_len_counts_so_this_emoji_is_2() -> None:
    preview = "👍🏽 We build an AI agent for your business and keep it running. Book a free setup call now."
    rest = "\n\n" + GREETING + LINK + SIGN_OFF + FOOTER
    top = "Subject: Quaror Agent Notes starts Monday\nPreview: "
    assert len(preview) == 90
    assert mailroom.check_issue(mailroom.Issue(top + preview + rest)) == []
    assert mailroom.check_issue(mailroom.Issue(top + preview + "!" + rest)) == ["preview too long"]


BODY = GREETING + LINK + SIGN_OFF + FOOTER


def test_a_preview_that_is_the_same_as_the_subject_repeats_it() -> None:
    top = "Subject: Your AI agent, built and run for you\nPreview: Your AI agent, built and run for you\n\n"
    assert mailroom.check_issue(mailroom.Issue(top + BODY)) == ["preview repeats subject"]


def test_a_preview_that_differs_from_the_subject_only_in_case_repeats_it() -> None:
    top = "Subject: Your AI agent, built and run for you\nPreview: your ai agent, built and run for you\n\n"
    assert mailroom.check_issue(mailroom.Issue(top + BODY)) == ["preview repeats subject"]


def test_a_preview_that_starts_with_the_whole_subject_repeats_it() -> None:
    top = "Subject: Your AI agent, built and run for you\nPreview: Your AI agent, built and run for you. Book a free call.\n\n"
    assert mailroom.check_issue(mailroom.Issue(top + BODY)) == ["preview repeats subject"]


def test_an_empty_subject_and_an_empty_preview_are_only_the_two_empty_problems() -> None:
    top = "Subject:\nPreview:\n\n"
    assert mailroom.check_issue(mailroom.Issue(top + BODY)) == ["empty", "preview empty"]


def test_check_prints_ok_and_exits_0_for_a_good_issue(capsys: pytest.CaptureFixture[str]) -> None:
    sys.argv = ["mailroom", "check", "issues/issue-01.md"]
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.main()
    assert capsys.readouterr().out == "OK\n"
    assert caught.value.code == 0


def test_check_prints_every_problem_on_its_own_line_and_exits_1(capsys: pytest.CaptureFixture[str]) -> None:
    sys.argv = ["mailroom", "check", "test_issues/two-problems.md"]
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.main()
    assert capsys.readouterr().out == "subject too long\nno greeting\n"
    assert caught.value.code == 1


def test_check_prints_preview_repeats_subject_and_exits_1(capsys: pytest.CaptureFixture[str]) -> None:
    sys.argv = ["mailroom", "check", "test_issues/preview-repeats-subject.md"]
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.main()
    assert capsys.readouterr().out == "preview repeats subject\n"
    assert caught.value.code == 1


def test_check_prints_link_not_https_and_exits_1(capsys: pytest.CaptureFixture[str]) -> None:
    sys.argv = ["mailroom", "check", "test_issues/http-link.md"]
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.main()
    assert capsys.readouterr().out == "link not https\n"
    assert caught.value.code == 1


def test_check_says_subject_missing_when_there_is_no_subject() -> None:
    assert mailroom.commands.problem_line("missing") == "subject missing"


def test_check_says_subject_empty_when_the_subject_is_empty() -> None:
    assert mailroom.commands.problem_line("empty") == "subject empty"


def test_check_says_file_not_found_and_exits_1(capsys: pytest.CaptureFixture[str]) -> None:
    sys.argv = ["mailroom", "check", "issues/nope.md"]
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.main()
    assert capsys.readouterr().out == "File not found: issues/nope.md\n"
    assert caught.value.code == 1


def test_check_without_a_file_name_shows_the_usage_and_exits_1(capsys: pytest.CaptureFixture[str]) -> None:
    sys.argv = ["mailroom", "check"]
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.main()
    assert capsys.readouterr().out == "Usage: mailroom check <issue file>\n"
    assert caught.value.code == 1


def test_check_with_two_files_shows_the_usage_and_exits_1(capsys: pytest.CaptureFixture[str]) -> None:
    sys.argv = ["mailroom", "check", "issues/issue-01.md", "test_issues/two-problems.md"]
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.main()
    assert capsys.readouterr().out == "Usage: mailroom check <issue file>\n"
    assert caught.value.code == 1


def test_subscribers_without_days_prints_the_four_totals(capsys: pytest.CaptureFixture[str]) -> None:
    sys.argv = ["mailroom", "subscribers"]
    mailroom.commands.main()
    assert capsys.readouterr().out == "Total: 24\nsmall-business: 8\nonline-stores: 8\nagencies: 8\n"


def test_subscribers_since_days_prints_only_how_many_joined(capsys: pytest.CaptureFixture[str]) -> None:
    sys.argv = ["mailroom", "subscribers", "--since-days", "30", "--run-date", "2026-11-20"]
    mailroom.commands.main()
    assert capsys.readouterr().out == "Joined in the last 30 days: 7\n"


def test_subscribers_since_negative_days_counts_0(capsys: pytest.CaptureFixture[str]) -> None:
    sys.argv = ["mailroom", "subscribers", "--since-days", "-1", "--run-date", "2026-11-20"]
    mailroom.commands.main()
    assert capsys.readouterr().out == "Joined in the last -1 days: 0\n"


def test_subscribers_since_days_without_a_run_date_uses_today(capsys: pytest.CaptureFixture[str]) -> None:
    sys.argv = ["mailroom", "subscribers", "--since-days", "30"]
    mailroom.commands.main()
    count = mailroom.count_recent(mailroom.read_subscribers(FILE, date.today().isoformat()).subscribers, 30, date.today().isoformat())
    assert capsys.readouterr().out == "Joined in the last 30 days: " + str(count) + "\n"


def test_next_send_command_prints_only_the_date(capsys: pytest.CaptureFixture[str]) -> None:
    sys.argv = ["mailroom", "next-send", "--run-date", "2026-11-20"]
    mailroom.commands.main()
    assert capsys.readouterr().out == "2026-12-07\n"


def test_next_send_command_on_a_send_day_prints_the_next_month(capsys: pytest.CaptureFixture[str]) -> None:
    sys.argv = ["mailroom", "next-send", "--run-date", "2026-12-07"]
    mailroom.commands.main()
    assert capsys.readouterr().out == "2027-01-04\n"


def test_next_send_command_without_a_run_date_uses_today(capsys: pytest.CaptureFixture[str]) -> None:
    sys.argv = ["mailroom", "next-send"]
    mailroom.commands.main()
    assert capsys.readouterr().out == mailroom.next_send(date.today().isoformat()) + "\n"


def test_a_run_date_that_is_not_real_is_an_error_and_exits_2(capsys: pytest.CaptureFixture[str]) -> None:
    sys.argv = ["mailroom", "next-send", "--run-date", "2026-02-30"]
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.main()
    error = capsys.readouterr().err
    assert error.split("error: ")[1] == "argument --run-date: invalid fromisoformat value: '2026-02-30'\n"
    assert caught.value.code == 2


def test_subscribers_since_0_days_is_not_the_same_as_leaving_it_out(capsys: pytest.CaptureFixture[str]) -> None:
    sys.argv = ["mailroom", "subscribers", "--since-days", "0", "--run-date", "2026-11-20"]
    mailroom.commands.main()
    assert capsys.readouterr().out == "Joined in the last 0 days: 0\n"


def test_no_command_shows_the_usage_and_exits_1(capsys: pytest.CaptureFixture[str]) -> None:
    sys.argv = ["mailroom"]
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.main()
    assert capsys.readouterr().out == "Usage: mailroom subscribers | mailroom next-send | mailroom check <issue file>\n"
    assert caught.value.code == 1


def test_an_unknown_command_shows_the_usage_and_exits_1(capsys: pytest.CaptureFixture[str]) -> None:
    sys.argv = ["mailroom", "banana"]
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.main()
    assert capsys.readouterr().out == "Usage: mailroom subscribers | mailroom next-send | mailroom check <issue file>\n"
    assert caught.value.code == 1


def test_subscribers_check_shows_the_usage_and_exits_1(capsys: pytest.CaptureFixture[str]) -> None:
    sys.argv = ["mailroom", "subscribers", "check"]
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.main()
    assert capsys.readouterr().out == "Usage: mailroom subscribers | mailroom next-send | mailroom check <issue file>\n"
    assert caught.value.code == 1


def test_help_shows_the_usage_and_exits_0(capsys: pytest.CaptureFixture[str]) -> None:
    sys.argv = ["mailroom", "--help"]
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.main()
    assert capsys.readouterr().out == "Usage: mailroom subscribers | mailroom next-send | mailroom check <issue file>\n"
    assert caught.value.code == 0


def test_short_help_shows_the_usage_and_exits_0(capsys: pytest.CaptureFixture[str]) -> None:
    sys.argv = ["mailroom", "-h"]
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.main()
    assert capsys.readouterr().out == "Usage: mailroom subscribers | mailroom next-send | mailroom check <issue file>\n"
    assert caught.value.code == 0


def test_next_send_check_shows_the_usage_and_exits_1(capsys: pytest.CaptureFixture[str]) -> None:
    sys.argv = ["mailroom", "next-send", "check"]
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.main()
    assert capsys.readouterr().out == "Usage: mailroom subscribers | mailroom next-send | mailroom check <issue file>\n"
    assert caught.value.code == 1


def test_the_30_day_count_takes_the_run_date_as_text() -> None:
    subscribers = mailroom.read_subscribers(FILE, "2026-11-20").subscribers
    assert mailroom.count_recent(subscribers, 30, "2026-11-20") == 7


def test_issue_01_has_one_link_to_the_setup_call() -> None:
    issue = mailroom.read_issue("issues/issue-01.md")
    assert issue.links == ["https://quaror.example/setup-call"]


def test_personalize_puts_the_first_name_in_and_leaves_the_unsubscribe_url() -> None:
    issue = mailroom.Issue(TOP + GREETING + LINK + SIGN_OFF + FOOTER)
    expected = mailroom.Issue(TOP + "Hi Ayesha,\n\n" + LINK + SIGN_OFF + FOOTER)
    assert issue.personalize("Ayesha").body == expected.body


def test_personalize_leaves_the_original_issue_as_it_was() -> None:
    issue = mailroom.Issue(TOP + GREETING + LINK + SIGN_OFF + FOOTER)
    issue.personalize("Ayesha")
    assert issue.body == mailroom.Issue(TOP + GREETING + LINK + SIGN_OFF + FOOTER).body


def test_one_http_link_is_one_problem() -> None:
    issue_text = TOP + GREETING + HTTP_LINK + SIGN_OFF + FOOTER
    assert mailroom.check_issue(mailroom.Issue(issue_text)) == ["link not https"]


NEW_SIGNUPS = "data/new-signups.csv"


def test_new_signups_gives_2_good_subscribers_maria_and_ines() -> None:
    report = mailroom.read_subscribers(NEW_SIGNUPS, "2026-12-02")
    assert [subscriber.first_name for subscriber in report.subscribers] == ["Maria", "Ines"]


def test_new_signups_gives_6_problems_each_with_its_row_and_field() -> None:
    report = mailroom.read_subscribers(NEW_SIGNUPS, "2026-12-02")
    assert report.problems == [
        mailroom.Problem(3, "email", "is not an email address"),
        mailroom.Problem(4, "consent", "is empty"),
        mailroom.Problem(5, "group", "is not small-business, online-stores or agencies"),
        mailroom.Problem(6, "joined_on", "is not a YYYY-MM-DD date"),
        mailroom.Problem(7, "email", "is not at example.com"),
        mailroom.Problem(8, "joined_on", "is after the run date"),
    ]


def test_a_row_with_two_problems_reports_both() -> None:
    report = mailroom.read_subscribers("test_data/two-problems-in-one-row.csv", "2026-12-02")
    assert report.problems == [
        mailroom.Problem(2, "group", "is not small-business, online-stores or agencies"),
        mailroom.Problem(2, "consent", "is empty"),
    ]


def test_an_email_not_at_example_com_breaks_our_rules() -> None:
    subscriber = sample_subscriber("sara.ali@gmail.com", "2026-11-06")
    assert not mailroom.follows_our_rules(subscriber, "2026-12-02")


def test_joining_after_the_run_date_breaks_our_rules() -> None:
    subscriber = sample_subscriber("tom.lee@example.com", "2027-01-15")
    assert not mailroom.follows_our_rules(subscriber, "2026-12-02")


def test_import_prints_accepted_then_every_problem_and_exits_1(capsys: pytest.CaptureFixture[str]) -> None:
    sys.argv = ["mailroom", "import", NEW_SIGNUPS, "--run-date", "2026-11-20"]
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.main()
    assert capsys.readouterr().out == (
        "accepted Maria\n"
        "accepted Ines\n"
        "row 3, email: is not an email address\n"
        "row 4, consent: is empty\n"
        "row 5, group: is not small-business, online-stores or agencies\n"
        "row 6, joined_on: is not a YYYY-MM-DD date\n"
        "row 7, email: is not at example.com\n"
        "row 8, joined_on: is after the run date\n"
    )
    assert caught.value.code == 1


def test_import_leaves_the_subscribers_file_as_it_was() -> None:
    sys.argv = ["mailroom", "import", NEW_SIGNUPS, "--run-date", "2026-11-20"]
    with pytest.raises(SystemExit):
        mailroom.commands.main()
    assert mailroom.count_all(mailroom.read_subscribers(FILE, "2026-11-20").subscribers) == 24


def test_import_says_file_not_found_and_exits_2(capsys: pytest.CaptureFixture[str]) -> None:
    sys.argv = ["mailroom", "import", "data/nope.csv"]
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.main()
    assert capsys.readouterr().out == "File not found: data/nope.csv\n"
    assert caught.value.code == 2


def test_import_with_wrong_columns_says_so_and_exits_2(capsys: pytest.CaptureFixture[str]) -> None:
    sys.argv = ["mailroom", "import", "test_data/wrong-columns.csv"]
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.main()
    expected = "Wrong columns in test_data/wrong-columns.csv: need first_name, last_name, email, group, joined_on, consent\n"
    assert capsys.readouterr().out == expected
    assert caught.value.code == 2


def test_a_blank_line_does_not_change_the_row_numbers_after_it() -> None:
    report = mailroom.read_subscribers("test_data/blank-line-in-the-middle.csv", "2026-12-02")
    assert report.problems == [mailroom.Problem(4, "consent", "is empty")]


def test_import_of_a_file_that_is_not_utf_8_says_so_and_exits_2(capsys: pytest.CaptureFixture[str]) -> None:
    sys.argv = ["mailroom", "import", "test_data/not-utf-8.csv"]
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.main()
    assert capsys.readouterr().out == "Cannot read test_data/not-utf-8.csv: save it as UTF-8\n"
    assert caught.value.code == 2


SEND_DATE = "2026-12-07"
PLAN = "outbox/plan.json"


def plan_for_issue_01() -> mailroom.Plan:
    issue = mailroom.read_issue("issues/issue-01.md")
    subscribers = mailroom.read_subscribers(FILE, SEND_DATE).subscribers
    return mailroom.make_plan(issue, subscribers, SEND_DATE)


def test_the_plan_has_one_entry_for_each_of_the_24_subscribers() -> None:
    assert len(plan_for_issue_01().entries) == 24


def test_the_first_entry_goes_to_ayesha_with_the_subject_and_hi_ayesha() -> None:
    first = plan_for_issue_01().entries[0]
    assert first.to == "ayesha.khan@example.com"
    assert first.subject == "Your AI agent, built and run for you"
    assert "Hi Ayesha," in first.text


def test_the_plan_fills_the_company_address_and_the_unsubscribe_link() -> None:
    first = plan_for_issue_01().entries[0]
    assert "Office 12, Blue Area, Islamabad 44000" in first.text
    assert "https://quaror.example/unsubscribe" in first.text
    assert "{{" not in first.text


def test_the_plan_keeps_the_run_date() -> None:
    assert plan_for_issue_01().run_date == SEND_DATE


def test_send_dry_run_writes_the_plan_to_the_outbox() -> None:
    Path(PLAN).unlink(missing_ok=True)
    sys.argv = ["mailroom", "send", "issues/issue-01.md", "--dry-run", "--run-date", SEND_DATE]
    mailroom.commands.main()
    assert Path(PLAN).is_file()


def test_send_with_an_issue_that_fails_the_check_writes_no_plan(capsys: pytest.CaptureFixture[str]) -> None:
    Path(PLAN).unlink(missing_ok=True)
    sys.argv = ["mailroom", "send", "test_issues/two-problems.md", "--dry-run", "--run-date", SEND_DATE]
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.main()
    assert capsys.readouterr().out == "subject too long\nno greeting\n"
    assert caught.value.code == 1
    assert not Path(PLAN).is_file()


SEEN: list[httpx.Request] = []


def practice_server(request: httpx.Request) -> httpx.Response:
    SEEN.append(request)
    if request.method == "POST":
        return httpx.Response(200, json={"id": "email-1"})
    return httpx.Response(200, json={"id": "email-1", "last_event": "delivered"})


def practice_client(url: str) -> httpx.Client:
    SEEN.clear()
    return mailroom.make_client(url, "re_practice", httpx.MockTransport(practice_server))


def sent_body() -> dict[str, str]:
    return json.loads(SEEN[0].content)


SHORT_ISSUE = mailroom.Issue(TOP + "Hi there,\n\n" + LINK + SIGN_OFF + FOOTER)


def test_send_email_posts_from_to_subject_and_text_to_emails() -> None:
    client = practice_client("http://localhost:4000")
    mailroom.send_email(client, "delivered@resend.dev", SHORT_ISSUE)
    assert SEEN[0].method == "POST"
    assert SEEN[0].url == "http://localhost:4000/emails"
    assert sent_body() == {
        "from": "onboarding@resend.dev",
        "to": "delivered@resend.dev",
        "subject": "Quaror Agent Notes starts Monday",
        "text": SHORT_ISSUE.body,
    }


def test_send_email_sends_the_key_as_a_bearer_header() -> None:
    client = practice_client("http://localhost:4000")
    mailroom.send_email(client, "delivered@resend.dev", SHORT_ISSUE)
    assert SEEN[0].headers["Authorization"] == "Bearer re_practice"


def test_send_email_gives_back_the_status_code_and_the_id() -> None:
    client = practice_client("http://localhost:4000")
    assert mailroom.send_email(client, "delivered@resend.dev", SHORT_ISSUE) == mailroom.Sent(200, "email-1")


def test_the_email_status_comes_from_getting_the_email_back() -> None:
    client = practice_client("http://localhost:4000")
    assert mailroom.email_status(client, "email-1").last_event == "delivered"
    assert SEEN[0].method == "GET"
    assert SEEN[0].url == "http://localhost:4000/emails/email-1"


def test_send_email_refuses_an_address_that_is_not_localhost() -> None:
    client = practice_client("https://api.resend.com")
    assert mailroom.send_email(client, "delivered@resend.dev", SHORT_ISSUE) is None
    assert SEEN == []


def test_send_email_refuses_a_recipient_not_at_example_com_or_resend_dev() -> None:
    client = practice_client("http://localhost:4000")
    assert mailroom.send_email(client, "sara.ali@gmail.com", SHORT_ISSUE) is None
    assert SEEN == []


def test_the_address_and_key_default_to_localhost_4000_and_re_practice() -> None:
    assert mailroom.commands.server_address({}) == "http://localhost:4000"
    assert mailroom.commands.api_key({}) == "re_practice"


def test_the_address_and_key_come_from_the_environment() -> None:
    environment = {"RESEND_API_URL": "http://localhost:5000", "RESEND_API_KEY": "re_other"}
    assert mailroom.commands.server_address(environment) == "http://localhost:5000"
    assert mailroom.commands.api_key(environment) == "re_other"


def test_send_one_prints_the_status_code_the_id_and_the_status(capsys: pytest.CaptureFixture[str]) -> None:
    client = practice_client("http://localhost:4000")
    mailroom.commands.send_one(client, "issues/issue-01.md", "delivered@resend.dev")
    assert capsys.readouterr().out == "status code: 200\nid: email-1\nstatus: delivered\n"


def test_send_one_says_hi_there_and_fills_every_placeholder() -> None:
    client = practice_client("http://localhost:4000")
    mailroom.commands.send_one(client, "issues/issue-01.md", "delivered@resend.dev")
    text = sent_body()["text"]
    assert "Hi there," in text
    assert "Office 12, Blue Area, Islamabad 44000" in text
    assert "https://quaror.example/unsubscribe" in text
    assert "{{" not in text


def test_send_one_with_an_issue_that_fails_the_check_sends_nothing_and_exits_1(capsys: pytest.CaptureFixture[str]) -> None:
    client = practice_client("http://localhost:4000")
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.send_one(client, "test_issues/two-problems.md", "delivered@resend.dev")
    assert capsys.readouterr().out == "subject too long\nno greeting\n"
    assert caught.value.code == 1
    assert SEEN == []


def test_send_one_to_a_recipient_not_at_example_com_or_resend_dev_says_so_and_exits_2(capsys: pytest.CaptureFixture[str]) -> None:
    client = practice_client("http://localhost:4000")
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.send_one(client, "issues/issue-01.md", "sara.ali@gmail.com")
    assert capsys.readouterr().out == "Refusing to send: sara.ali@gmail.com is not at @example.com or @resend.dev\n"
    assert caught.value.code == 2
    assert SEEN == []


def test_send_one_to_an_address_that_is_not_localhost_says_so_and_exits_2(capsys: pytest.CaptureFixture[str]) -> None:
    client = practice_client("https://api.resend.com")
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.send_one(client, "issues/issue-01.md", "delivered@resend.dev")
    assert capsys.readouterr().out == "Refusing to send: https://api.resend.com is not localhost\n"
    assert caught.value.code == 2
    assert SEEN == []


def server_not_running(request: httpx.Request) -> httpx.Response:
    SEEN.append(request)
    raise httpx.ConnectError("Connection refused", request=request)


def record_waits(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    waits: list[float] = []

    def fake_sleep(seconds: float) -> None:
        waits.append(seconds)

    monkeypatch.setattr(time, "sleep", fake_sleep)
    return waits


def server_says_no(request: httpx.Request) -> httpx.Response:
    SEEN.append(request)
    return httpx.Response(401, text="API key is invalid")


def test_send_one_when_the_server_is_not_running_says_how_to_start_it_and_exits_2(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    record_waits(monkeypatch)
    SEEN.clear()
    client = mailroom.make_client("http://localhost:4000", "re_practice", httpx.MockTransport(server_not_running))
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.send_one(client, "issues/issue-01.md", "delivered@resend.dev")
    assert capsys.readouterr().out == (
        "Cannot reach http://localhost:4000: the practice server is not running.\n"
        "Start it with: uv run python practice_server.py\n"
    )
    assert caught.value.code == 2


def test_send_one_when_the_server_says_no_prints_the_code_and_message_and_exits_1(capsys: pytest.CaptureFixture[str]) -> None:
    SEEN.clear()
    client = mailroom.make_client("http://localhost:4000", "re_wrong", httpx.MockTransport(server_says_no))
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.send_one(client, "issues/issue-01.md", "delivered@resend.dev")
    assert capsys.readouterr().out == "status code: 401\nAPI key is invalid\n"
    assert caught.value.code == 1
    assert len(SEEN) == 1


def server_says_422(request: httpx.Request) -> httpx.Response:
    SEEN.append(request)
    return httpx.Response(422, json={"message": "Missing: subject"})


def id_not_found(request: httpx.Request) -> httpx.Response:
    SEEN.append(request)
    if request.method == "POST":
        return httpx.Response(200, json={"id": "email-1"})
    return httpx.Response(404, json={"message": "No email with that id"})


def test_send_one_when_the_server_says_422_prints_the_code_and_its_message_and_exits_1(capsys: pytest.CaptureFixture[str]) -> None:
    SEEN.clear()
    client = mailroom.make_client("http://localhost:4000", "re_practice", httpx.MockTransport(server_says_422))
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.send_one(client, "issues/issue-01.md", "delivered@resend.dev")
    assert capsys.readouterr().out == "status code: 422\nMissing: subject\n"
    assert caught.value.code == 1


def test_send_one_never_retries_a_422() -> None:
    SEEN.clear()
    client = mailroom.make_client("http://localhost:4000", "re_practice", httpx.MockTransport(server_says_422))
    with pytest.raises(SystemExit):
        mailroom.commands.send_one(client, "issues/issue-01.md", "delivered@resend.dev")
    assert len(SEEN) == 1


def test_send_one_when_the_email_id_is_unknown_says_so_and_exits_1(capsys: pytest.CaptureFixture[str]) -> None:
    SEEN.clear()
    client = mailroom.make_client("http://localhost:4000", "re_practice", httpx.MockTransport(id_not_found))
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.send_one(client, "issues/issue-01.md", "delivered@resend.dev")
    assert capsys.readouterr().out == "status code: 200\nid: email-1\nUnknown email id: email-1\n"
    assert caught.value.code == 1


def answer_without_an_id(request: httpx.Request) -> httpx.Response:
    SEEN.append(request)
    return httpx.Response(200, json={"object": "email"})


def status_lookup_says_500(request: httpx.Request) -> httpx.Response:
    SEEN.append(request)
    if request.method == "POST":
        return httpx.Response(200, json={"id": "email-1"})
    return httpx.Response(500, json={"message": "Server broke"})


def status_answer_without_last_event(request: httpx.Request) -> httpx.Response:
    SEEN.append(request)
    return httpx.Response(200, json={"id": "email-1"})


def server_says_429(request: httpx.Request) -> httpx.Response:
    SEEN.append(request)
    return httpx.Response(429, json={"message": "Too many requests"})


def server_says_500(request: httpx.Request) -> httpx.Response:
    SEEN.append(request)
    return httpx.Response(500, json={"message": "Server broke"})


def server_too_slow(request: httpx.Request) -> httpx.Response:
    SEEN.append(request)
    raise httpx.ReadTimeout("timed out", request=request)


def test_send_one_when_the_answer_has_no_id_says_so_and_exits_1(capsys: pytest.CaptureFixture[str]) -> None:
    SEEN.clear()
    client = mailroom.make_client("http://localhost:4000", "re_practice", httpx.MockTransport(answer_without_an_id))
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.send_one(client, "issues/issue-01.md", "delivered@resend.dev")
    assert capsys.readouterr().out == "status code: 200\nThe server's answer has no id\n"
    assert caught.value.code == 1


def test_send_one_when_the_status_lookup_says_500_says_it_failed_and_exits_1(capsys: pytest.CaptureFixture[str]) -> None:
    SEEN.clear()
    client = mailroom.make_client("http://localhost:4000", "re_practice", httpx.MockTransport(status_lookup_says_500))
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.send_one(client, "issues/issue-01.md", "delivered@resend.dev")
    assert capsys.readouterr().out == "status code: 200\nid: email-1\nStatus lookup failed: status code 500, Server broke\n"
    assert caught.value.code == 1


def test_send_one_never_retries_a_failed_status_lookup() -> None:
    SEEN.clear()
    client = mailroom.make_client("http://localhost:4000", "re_practice", httpx.MockTransport(status_lookup_says_500))
    with pytest.raises(SystemExit):
        mailroom.commands.send_one(client, "issues/issue-01.md", "delivered@resend.dev")
    assert [request.method for request in SEEN] == ["POST", "GET"]


def test_send_one_when_the_status_answer_has_no_last_event_says_the_lookup_failed_and_exits_1(capsys: pytest.CaptureFixture[str]) -> None:
    SEEN.clear()
    client = mailroom.make_client("http://localhost:4000", "re_practice", httpx.MockTransport(status_answer_without_last_event))
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.send_one(client, "issues/issue-01.md", "delivered@resend.dev")
    assert capsys.readouterr().out == "status code: 200\nid: email-1\nStatus lookup failed: the answer has no last_event\n"
    assert caught.value.code == 1


def test_send_one_when_the_server_says_429_prints_the_code_and_message_and_exits_1(capsys: pytest.CaptureFixture[str]) -> None:
    SEEN.clear()
    client = mailroom.make_client("http://localhost:4000", "re_practice", httpx.MockTransport(server_says_429))
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.send_one(client, "issues/issue-01.md", "delivered@resend.dev")
    assert capsys.readouterr().out == "status code: 429\nToo many requests\n"
    assert caught.value.code == 1


def test_send_one_never_retries_a_429() -> None:
    SEEN.clear()
    client = mailroom.make_client("http://localhost:4000", "re_practice", httpx.MockTransport(server_says_429))
    with pytest.raises(SystemExit):
        mailroom.commands.send_one(client, "issues/issue-01.md", "delivered@resend.dev")
    assert len(SEEN) == 1


def test_send_one_when_the_server_says_500_prints_the_code_and_message_and_exits_1(capsys: pytest.CaptureFixture[str]) -> None:
    SEEN.clear()
    client = mailroom.make_client("http://localhost:4000", "re_practice", httpx.MockTransport(server_says_500))
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.send_one(client, "issues/issue-01.md", "delivered@resend.dev")
    assert capsys.readouterr().out == "status code: 500\nServer broke\n"
    assert caught.value.code == 1


def test_send_one_never_retries_a_500() -> None:
    SEEN.clear()
    client = mailroom.make_client("http://localhost:4000", "re_practice", httpx.MockTransport(server_says_500))
    with pytest.raises(SystemExit):
        mailroom.commands.send_one(client, "issues/issue-01.md", "delivered@resend.dev")
    assert len(SEEN) == 1


def test_send_one_when_the_server_is_too_slow_says_so_and_exits_2(capsys: pytest.CaptureFixture[str]) -> None:
    SEEN.clear()
    client = mailroom.make_client("http://localhost:4000", "re_practice", httpx.MockTransport(server_too_slow))
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.send_one(client, "issues/issue-01.md", "delivered@resend.dev")
    assert capsys.readouterr().out == (
        "Cannot reach http://localhost:4000: the server did not answer in time.\n"
        "It may have sent the email. Check the inbox at http://localhost:4000/emails before you send again.\n"
    )
    assert caught.value.code == 2


def test_send_one_never_retries_a_timeout() -> None:
    SEEN.clear()
    client = mailroom.make_client("http://localhost:4000", "re_practice", httpx.MockTransport(server_too_slow))
    with pytest.raises(SystemExit):
        mailroom.commands.send_one(client, "issues/issue-01.md", "delivered@resend.dev")
    assert len(SEEN) == 1


def test_send_one_when_the_server_is_not_running_tries_3_times(monkeypatch: pytest.MonkeyPatch) -> None:
    record_waits(monkeypatch)
    SEEN.clear()
    client = mailroom.make_client("http://localhost:4000", "re_practice", httpx.MockTransport(server_not_running))
    with pytest.raises(SystemExit):
        mailroom.commands.send_one(client, "issues/issue-01.md", "delivered@resend.dev")
    assert len(SEEN) == 3


def test_send_one_when_the_server_is_not_running_waits_1_second_between_tries(monkeypatch: pytest.MonkeyPatch) -> None:
    waits = record_waits(monkeypatch)
    SEEN.clear()
    client = mailroom.make_client("http://localhost:4000", "re_practice", httpx.MockTransport(server_not_running))
    with pytest.raises(SystemExit):
        mailroom.commands.send_one(client, "issues/issue-01.md", "delivered@resend.dev")
    assert waits == [1, 1]


def to_of(request: httpx.Request) -> str:
    return json.loads(request.content)["to"]


def test_send_plan_sends_every_entry_one_by_one_in_the_plan_order(monkeypatch: pytest.MonkeyPatch) -> None:
    record_waits(monkeypatch)
    plan = plan_for_issue_01()
    client = practice_client("http://localhost:4000")
    mailroom.send_plan(client, plan, 0.3)
    assert [to_of(request) for request in SEEN] == [entry.to for entry in plan.entries]


def test_send_plan_sends_each_entry_with_its_own_subject_and_text(monkeypatch: pytest.MonkeyPatch) -> None:
    record_waits(monkeypatch)
    first = plan_for_issue_01().entries[0]
    client = practice_client("http://localhost:4000")
    mailroom.send_plan(client, plan_for_issue_01(), 0.3)
    assert sent_body() == {"from": "onboarding@resend.dev", "to": first.to, "subject": first.subject, "text": first.text}


def test_send_plan_waits_the_latency_before_each_request(monkeypatch: pytest.MonkeyPatch) -> None:
    events: list[str] = []

    def fake_sleep(seconds: float) -> None:
        events.append("wait " + str(seconds))

    def server(request: httpx.Request) -> httpx.Response:
        events.append("request")
        return httpx.Response(200, json={"id": "email-1"})

    monkeypatch.setattr(time, "sleep", fake_sleep)
    client = mailroom.make_client("http://localhost:4000", "re_practice", httpx.MockTransport(server))
    mailroom.send_plan(client, plan_for_issue_01(), 0.3)
    assert events == ["wait 0.3", "request"] * 24


def test_send_plan_at_once_keeps_the_plan_order_in_its_results() -> None:
    plan = plan_for_issue_01()
    tos = [entry.to for entry in plan.entries]

    async def earlier_ones_answer_slower(request: httpx.Request) -> httpx.Response:
        to = to_of(request)
        await asyncio.sleep(0.001 * (len(tos) - tos.index(to)))
        return httpx.Response(200, json={"id": "email-for-" + to})

    transport = httpx.MockTransport(earlier_ones_answer_slower)
    results = mailroom.send_plan_at_once("http://localhost:4000", "re_practice", plan, 0, 5, transport)
    assert results == [mailroom.Sent(200, "email-for-" + to) for to in tos]


def count_at_once(count: dict[str, int]) -> httpx.MockTransport:
    async def server(request: httpx.Request) -> httpx.Response:
        count["now"] = count["now"] + 1
        count["most"] = max(count["most"], count["now"])
        await asyncio.sleep(0.01)
        count["now"] = count["now"] - 1
        return httpx.Response(200, json={"id": "email-1"})

    return httpx.MockTransport(server)


def test_send_plan_at_once_never_runs_more_than_5_at_once() -> None:
    count = {"now": 0, "most": 0}
    mailroom.send_plan_at_once("http://localhost:4000", "re_practice", plan_for_issue_01(), 0, 5, count_at_once(count))
    assert count["most"] <= 5


def test_send_plan_at_once_does_run_5_at_once_when_it_can() -> None:
    count = {"now": 0, "most": 0}
    mailroom.send_plan_at_once("http://localhost:4000", "re_practice", plan_for_issue_01(), 0, 5, count_at_once(count))
    assert count["most"] == 5


def test_send_prints_how_many_emails_and_the_seconds_it_took() -> None:
    assert mailroom.commands.time_line(24, 7.43) == "Sent 24 emails in 7.4 seconds"


def test_send_reports_each_failed_email_with_its_number_and_address() -> None:
    entries = [mailroom.Entry("a@example.com", "Hi", "Text"), mailroom.Entry("b@example.com", "Hi", "Text")]
    results: list[mailroom.Sent | None] = [mailroom.Sent(200, "email-1"), mailroom.Sent(422, "", "Missing: subject")]
    lines = mailroom.commands.failure_lines(mailroom.Plan(SEND_DATE, entries), results)
    assert lines == ["email 2, b@example.com: status code 422, Missing: subject"]


KEY = "issue-01/ayesha.khan@example.com"
ENTRY = mailroom.Entry("ayesha.khan@example.com", "Your AI agent, built and run for you", "Hi Ayesha,\n")
ANSWER_409 = (
    "This idempotency key has been used with this HTTP method and endpoint within the last 24 hours, "
    "but the request body was modified and doesn't match the original request."
)
MESSAGES = {
    "500": "Server error",
    "503": "Server is busy",
    "429": "Too many requests",
    "422": "Missing: subject",
    "409": ANSWER_409,
    "401": "Missing API key",
}


class FakeResend(HTTPClient):
    def __init__(self, answers: list[str]) -> None:
        self.answers = answers
        self.urls: list[str] = []
        self.headers: list[Mapping[str, str]] = []

    def request(
        self,
        method: str,
        url: str,
        headers: Mapping[str, str],
        json: dict[str, object] | list[object] | None = None,
        files: dict[str, Any] | None = None,
        data: dict[str, str] | None = None,
    ) -> tuple[bytes, int, Mapping[str, str]]:
        self.urls.append(url)
        self.headers.append(headers)
        answer = self.answers[len(self.urls) - 1]
        if answer == "no connection" or answer == "timed out":
            raise RuntimeError("Request failed: " + answer)
        body: dict[str, str] = {"id": "email-1"}
        if answer != "200":
            body = {"message": MESSAGES[answer]}
        return (to_json(body).encode("utf-8"), int(answer), {"content-type": "application/json"})


def to_json(body: dict[str, str]) -> str:
    return json.dumps(body)


def fake_resend(monkeypatch: pytest.MonkeyPatch, answers: list[str], url: str = "http://localhost:4000") -> FakeResend:
    fake = FakeResend(answers)
    monkeypatch.setattr(resend, "default_http_client", fake)
    monkeypatch.setattr(resend, "api_url", url)
    monkeypatch.setattr(resend, "api_key", "re_practice")
    return fake


def test_the_idempotency_key_is_the_issue_file_name_and_the_recipient() -> None:
    assert mailroom.idempotency_key("issues/issue-01.md", "ayesha.khan@example.com") == "issue-01/ayesha.khan@example.com"


def test_send_with_resend_sends_the_idempotency_key_as_a_header(monkeypatch: pytest.MonkeyPatch) -> None:
    record_waits(monkeypatch)
    fake = fake_resend(monkeypatch, ["200"])
    mailroom.send_entry_resend(ENTRY, KEY)
    assert fake.headers[0]["Idempotency-Key"] == "issue-01/ayesha.khan@example.com"


def test_send_with_resend_gives_back_the_status_code_and_the_id(monkeypatch: pytest.MonkeyPatch) -> None:
    waits = record_waits(monkeypatch)
    fake = fake_resend(monkeypatch, ["200"])
    assert mailroom.send_entry_resend(ENTRY, KEY) == mailroom.Sent(200, "email-1")
    assert len(fake.urls) == 1
    assert waits == []


def test_send_with_resend_retries_a_503_after_1_second(monkeypatch: pytest.MonkeyPatch) -> None:
    waits = record_waits(monkeypatch)
    fake = fake_resend(monkeypatch, ["503", "200"])
    assert mailroom.send_entry_resend(ENTRY, KEY) == mailroom.Sent(200, "email-1")
    assert len(fake.urls) == 2
    assert waits == [1]


def test_send_with_resend_tries_a_500_3_times_waiting_1_then_2_seconds(monkeypatch: pytest.MonkeyPatch) -> None:
    waits = record_waits(monkeypatch)
    fake = fake_resend(monkeypatch, ["500", "500", "500"])
    assert mailroom.send_entry_resend(ENTRY, KEY) == mailroom.Sent(500, "", "Server error")
    assert len(fake.urls) == 3
    assert waits == [1, 2]


def test_send_with_resend_retries_a_429_after_1_second(monkeypatch: pytest.MonkeyPatch) -> None:
    waits = record_waits(monkeypatch)
    fake = fake_resend(monkeypatch, ["429", "200"])
    assert mailroom.send_entry_resend(ENTRY, KEY) == mailroom.Sent(200, "email-1")
    assert len(fake.urls) == 2
    assert waits == [1]


def test_send_with_resend_never_retries_a_422(monkeypatch: pytest.MonkeyPatch) -> None:
    waits = record_waits(monkeypatch)
    fake = fake_resend(monkeypatch, ["422", "200"])
    assert mailroom.send_entry_resend(ENTRY, KEY) == mailroom.Sent(422, "", "Missing: subject")
    assert len(fake.urls) == 1
    assert waits == []


def test_send_with_resend_never_retries_a_409(monkeypatch: pytest.MonkeyPatch) -> None:
    waits = record_waits(monkeypatch)
    fake = fake_resend(monkeypatch, ["409", "200"])
    assert mailroom.send_entry_resend(ENTRY, KEY) == mailroom.Sent(409, "", ANSWER_409)
    assert len(fake.urls) == 1
    assert waits == []


def test_send_with_resend_never_retries_a_401(monkeypatch: pytest.MonkeyPatch) -> None:
    waits = record_waits(monkeypatch)
    fake = fake_resend(monkeypatch, ["401", "200"])
    assert mailroom.send_entry_resend(ENTRY, KEY) == mailroom.Sent(401, "", "Missing API key")
    assert len(fake.urls) == 1
    assert waits == []


def test_send_with_resend_tries_3_times_when_there_is_no_connection(monkeypatch: pytest.MonkeyPatch) -> None:
    waits = record_waits(monkeypatch)
    fake = fake_resend(monkeypatch, ["no connection", "no connection", "no connection"])
    assert mailroom.send_entry_resend(ENTRY, KEY) == mailroom.Sent(500, "", "Request failed: no connection")
    assert len(fake.urls) == 3
    assert waits == [1, 2]


def test_send_with_resend_tries_3_times_when_it_times_out(monkeypatch: pytest.MonkeyPatch) -> None:
    waits = record_waits(monkeypatch)
    fake = fake_resend(monkeypatch, ["timed out", "timed out", "timed out"])
    assert mailroom.send_entry_resend(ENTRY, KEY) == mailroom.Sent(500, "", "Request failed: timed out")
    assert len(fake.urls) == 3
    assert waits == [1, 2]


def test_send_with_resend_refuses_a_recipient_not_at_example_com_or_resend_dev(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = fake_resend(monkeypatch, ["200"])
    entry = mailroom.Entry("sara.ali@gmail.com", "Your AI agent, built and run for you", "Hi Sara,\n")
    assert mailroom.send_entry_resend(entry, "issue-01/sara.ali@gmail.com") is None
    assert fake.urls == []


def test_send_with_resend_refuses_an_address_that_is_not_localhost(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = fake_resend(monkeypatch, ["200"], "https://api.resend.com")
    assert mailroom.send_entry_resend(ENTRY, KEY) is None
    assert fake.urls == []


SENT = "outbox/sent.json"


def send_issue_01_to_all_24(monkeypatch: pytest.MonkeyPatch, fails_for: str = "") -> None:
    record_waits(monkeypatch)

    def server(request: httpx.Request) -> httpx.Response:
        if to_of(request) == fails_for:
            return httpx.Response(422, json={"message": "Missing: subject"})
        return httpx.Response(200, json={"id": "email-for-" + to_of(request)})

    def client_for_this_test(url: str, key: str, transport: httpx.BaseTransport | None = None) -> httpx.Client:
        return httpx.Client(base_url=url, headers={"Authorization": "Bearer " + key}, transport=httpx.MockTransport(server))

    monkeypatch.setattr(mailroom.commands, "make_client", client_for_this_test)
    Path(SENT).unlink(missing_ok=True)
    sys.argv = ["mailroom", "send", "issues/issue-01.md", "--run-date", SEND_DATE]
    mailroom.commands.main()


def test_send_writes_each_emails_id_recipient_and_status_to_outbox_sent_json(monkeypatch: pytest.MonkeyPatch) -> None:
    send_issue_01_to_all_24(monkeypatch)
    records = json.loads(Path(SENT).read_text(encoding="utf-8"))
    assert len(records) == 24
    assert records[0] == {"id": "email-for-ayesha.khan@example.com", "recipient": "ayesha.khan@example.com", "status": "sent"}


def test_after_a_send_to_all_24_the_report_says_8_per_group_and_no_failures(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    send_issue_01_to_all_24(monkeypatch)
    capsys.readouterr()
    sys.argv = ["mailroom", "report", "--run-date", SEND_DATE]
    mailroom.commands.main()
    assert capsys.readouterr().out == "small-business: 8\nonline-stores: 8\nagencies: 8\nNo failures\n"


def test_after_a_send_where_ayesha_gets_a_422_the_report_says_small_business_7_lists_her_failure_and_exits_1(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(SystemExit):
        send_issue_01_to_all_24(monkeypatch, "ayesha.khan@example.com")
    capsys.readouterr()
    sys.argv = ["mailroom", "report", "--run-date", SEND_DATE]
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.main()
    assert capsys.readouterr().out == (
        "small-business: 7\n"
        "online-stores: 8\n"
        "agencies: 8\n"
        "failed, ayesha.khan@example.com: status code 422, Missing: subject\n"
    )
    assert caught.value.code == 1


def test_report_without_outbox_sent_json_says_run_send_first_and_exits_2(capsys: pytest.CaptureFixture[str]) -> None:
    Path(SENT).unlink(missing_ok=True)
    sys.argv = ["mailroom", "report", "--run-date", SEND_DATE]
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.main()
    assert capsys.readouterr().out == "File not found: outbox/sent.json. Run mailroom send first.\n"
    assert caught.value.code == 2


def hook_text(tool_name: str, tool_input: dict[str, object]) -> str:
    return json.dumps({"tool_name": tool_name, "tool_input": tool_input})


def test_guard_blocks_send_email_to_sara_ali_at_gmail_with_a_reason_and_exits_2(capsys: pytest.CaptureFixture[str]) -> None:
    text = hook_text("mcp__resend__send-email", {"to": "sara.ali@gmail.com", "subject": "Hi", "text": "Hello"})
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.guard(text)
    assert capsys.readouterr().err == "Refusing to send: sara.ali@gmail.com is not at @example.com or @resend.dev\n"
    assert caught.value.code == 2


def test_guard_lets_send_email_to_delivered_at_resend_dev_through_and_exits_0(capsys: pytest.CaptureFixture[str]) -> None:
    text = hook_text("mcp__resend__send-email", {"to": "delivered@resend.dev", "subject": "Hi", "text": "Hello"})
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.guard(text)
    assert capsys.readouterr().err == ""
    assert caught.value.code == 0


def test_guard_lets_another_tool_through_and_exits_0(capsys: pytest.CaptureFixture[str]) -> None:
    text = hook_text("Bash", {"command": "uv run pytest"})
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.guard(text)
    assert capsys.readouterr().err == ""
    assert caught.value.code == 0


def test_subscribers_with_a_subscribers_file_reports_that_files_row_problems_and_exits_1(capsys: pytest.CaptureFixture[str]) -> None:
    sys.argv = ["mailroom", "subscribers", "--subscribers", "test_data/two-problems-in-one-row.csv"]
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.main()
    assert capsys.readouterr().out == (
        "row 2, group: is not small-business, online-stores or agencies\n"
        "row 2, consent: is empty\n"
    )
    assert caught.value.code == 1


def test_send_dry_run_with_a_missing_subscribers_file_says_file_not_found_and_exits_2(capsys: pytest.CaptureFixture[str]) -> None:
    sys.argv = ["mailroom", "send", "issues/issue-01.md", "--dry-run", "--subscribers", "data/nope.csv"]
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.main()
    assert capsys.readouterr().out == "File not found: data/nope.csv\n"
    assert caught.value.code == 2


def test_guard_blocks_text_that_is_not_json_and_exits_2(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.guard("this is not json")
    assert capsys.readouterr().err == "Cannot read the tool call: it is not JSON\n"
    assert caught.value.code == 2


def test_guard_blocks_send_email_whose_to_is_an_object_and_exits_2(capsys: pytest.CaptureFixture[str]) -> None:
    text = hook_text("mcp__resend__send-email", {"to": {"email": "sara.ali@gmail.com"}, "subject": "Hi", "text": "Hello"})
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.guard(text)
    assert capsys.readouterr().err == "Refusing to send: cannot read the recipients in to\n"
    assert caught.value.code == 2


def test_guard_blocks_send_batch_emails_whose_emails_is_not_a_list_and_exits_2(capsys: pytest.CaptureFixture[str]) -> None:
    text = hook_text("mcp__resend__send-batch-emails", {"emails": {"first": {"to": "sara.ali@gmail.com"}}})
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.guard(text)
    assert capsys.readouterr().err == "Refusing to send: cannot read the emails in the batch\n"
    assert caught.value.code == 2


def test_guard_blocks_a_send_tool_it_does_not_know_and_exits_2(capsys: pytest.CaptureFixture[str]) -> None:
    text = hook_text("mcp__resend__send-email-v2", {"to": "sara.ali@gmail.com", "subject": "Hi", "text": "Hello"})
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.guard(text)
    assert capsys.readouterr().err == "Refusing to send: mailroom guard does not know the tool send-email-v2\n"
    assert caught.value.code == 2


def test_guard_blocks_json_that_is_not_an_object_and_exits_2(capsys: pytest.CaptureFixture[str]) -> None:
    text = json.dumps([{"tool_name": "mcp__resend__send-email", "tool_input": {"to": "sara.ali@gmail.com"}}])
    with pytest.raises(SystemExit) as caught:
        mailroom.commands.guard(text)
    assert capsys.readouterr().err == "Cannot read the tool call: it is not a JSON object\n"
    assert caught.value.code == 2

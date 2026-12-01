import mailroom

FILE = "data/subscribers.csv"


def test_there_are_24_subscribers_in_total() -> None:
    subscribers = mailroom.read_subscribers(FILE)
    assert mailroom.count_all(subscribers) == 24


def test_small_business_has_8_subscribers() -> None:
    subscribers = mailroom.read_subscribers(FILE)
    assert mailroom.count_group(subscribers, "small-business") == 8


def test_online_stores_has_8_subscribers() -> None:
    subscribers = mailroom.read_subscribers(FILE)
    assert mailroom.count_group(subscribers, "online-stores") == 8


def test_agencies_has_8_subscribers() -> None:
    subscribers = mailroom.read_subscribers(FILE)
    assert mailroom.count_group(subscribers, "agencies") == 8


def test_7_subscribers_joined_in_the_last_30_days() -> None:
    subscribers = mailroom.read_subscribers(FILE)
    assert mailroom.count_recent(subscribers, 30, "2026-11-20") == 7


def test_someone_who_joined_exactly_30_days_ago_counts() -> None:
    subscribers = [{"joined_on": "2026-10-21"}]
    assert mailroom.count_recent(subscribers, 30, "2026-11-20") == 1


def test_someone_who_joined_after_the_run_date_does_not_count() -> None:
    subscribers = [{"joined_on": "2026-11-21"}]
    assert mailroom.count_recent(subscribers, 30, "2026-11-20") == 0


def test_next_send_is_first_monday_of_next_month() -> None:
    assert mailroom.next_send("2026-11-20") == "2026-12-07"


def test_next_send_skips_a_first_monday_that_is_today() -> None:
    assert mailroom.next_send("2026-12-07") == "2027-01-04"


def test_next_send_from_the_last_day_of_the_year_is_in_january() -> None:
    assert mailroom.next_send("2026-12-31") == "2027-01-04"

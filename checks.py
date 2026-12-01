import mailroom

subscribers = mailroom.read_subscribers("data/subscribers.csv")

assert mailroom.count_all(subscribers) == 24
assert mailroom.count_group(subscribers, "small-business") == 8
assert mailroom.count_group(subscribers, "online-stores") == 8
assert mailroom.count_group(subscribers, "agencies") == 8

assert mailroom.count_recent(subscribers, 30, "2026-11-20") == 7
assert mailroom.count_recent([{"joined_on": "2026-10-21"}], 30, "2026-11-20") == 1

assert mailroom.next_send("2026-11-20") == "2026-12-07"
assert mailroom.next_send("2026-12-07") == "2027-01-04"
assert mailroom.next_send("2026-12-31") == "2027-01-04"

print("All checks passed")

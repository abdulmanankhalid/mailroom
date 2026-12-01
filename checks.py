import mailroom

subscribers = mailroom.read_subscribers("data/subscribers.csv")

assert mailroom.count_all(subscribers) == 24
assert mailroom.count_group(subscribers, "small-business") == 8
assert mailroom.count_group(subscribers, "online-stores") == 8
assert mailroom.count_group(subscribers, "agencies") == 8

print("All checks passed")

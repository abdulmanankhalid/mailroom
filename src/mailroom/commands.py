import sys

from mailroom.subscribers import count_all, count_group, read_subscribers


def main() -> None:
    for word in sys.argv:
        if word == "subscribers":
            subscribers = read_subscribers("data/subscribers.csv")
            print("Total:", count_all(subscribers))
            for group in ["small-business", "online-stores", "agencies"]:
                print(group + ":", count_group(subscribers, group))

import csv
import sys


def read_subscribers(path: str) -> list[dict[str, str]]:
    with open(path) as file:
        return [row for row in csv.DictReader(file)]


def count_all(subscribers: list[dict[str, str]]) -> int:
    total = 0
    for subscriber in subscribers:
        total = total + 1
    return total


def count_group(subscribers: list[dict[str, str]], group: str) -> int:
    total = 0
    for subscriber in subscribers:
        if subscriber["group"] == group:
            total = total + 1
    return total


for word in sys.argv:
    if word == "subscribers":
        subscribers = read_subscribers("data/subscribers.csv")
        print("Total:", count_all(subscribers))
        for group in ["small-business", "online-stores", "agencies"]:
            print(group + ":", count_group(subscribers, group))

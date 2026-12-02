import time
from dataclasses import dataclass

import httpx

from mailroom.issue import Issue, subject_text

SENDER = "onboarding@resend.dev"
TRIES = 3
WAIT_SECONDS = 1


@dataclass
class Sent:
    status_code: int
    id: str
    message: str = ""


@dataclass
class Lookup:
    status_code: int
    last_event: str
    message: str = ""


def make_client(url: str, key: str, transport: httpx.BaseTransport | None = None) -> httpx.Client:
    return httpx.Client(base_url=url, headers={"Authorization": "Bearer " + key}, transport=transport)


def address_of(client: httpx.Client) -> str:
    address = str(client.base_url)
    if address.endswith("/"):
        return address[:-1]
    return address


def is_practice_recipient(email: str) -> bool:
    parts = email.split("@")
    return len(parts) == 2 and parts[0] != "" and (parts[1] == "example.com" or parts[1] == "resend.dev")


def refusal(address: str, to: str) -> str:
    if httpx.URL(address).host != "localhost":
        return address + " is not localhost"
    if not is_practice_recipient(to):
        return to + " is not at @example.com or @resend.dev"
    return ""


def server_message(response: httpx.Response) -> str:
    if not response.headers.get("content-type", "").startswith("application/json"):
        return response.text
    body: dict[str, object] = response.json()
    return str(body.get("message", response.text))


def post_email(client: httpx.Client, email: dict[str, str]) -> httpx.Response:
    for try_number in range(1, TRIES):
        try:
            return client.post("/emails", json=email)
        except httpx.ConnectError:
            time.sleep(WAIT_SECONDS)
    return client.post("/emails", json=email)


def send_email(client: httpx.Client, to: str, issue: Issue) -> Sent | None:
    if refusal(address_of(client), to) != "":
        return None
    email = {"from": SENDER, "to": to, "subject": subject_text(issue), "text": issue.body}
    response = post_email(client, email)
    if not response.is_success:
        return Sent(response.status_code, "", server_message(response))
    body: dict[str, object] = response.json()
    if "id" not in body:
        return Sent(response.status_code, "", "The server's answer has no id")
    return Sent(response.status_code, str(body["id"]))


def email_status(client: httpx.Client, email_id: str) -> Lookup:
    response = client.get("/emails/" + email_id)
    if not response.is_success:
        return Lookup(response.status_code, "", server_message(response))
    body: dict[str, object] = response.json()
    return Lookup(response.status_code, str(body.get("last_event", "")))

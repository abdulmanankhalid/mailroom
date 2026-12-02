import asyncio
import time
from dataclasses import dataclass
from pathlib import Path

import httpx
import resend
from resend.exceptions import ResendError

from mailroom.issue import Issue, subject_text
from mailroom.plan import Entry, Plan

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
    return send_entry(client, Entry(to, subject_text(issue), issue.body))


def send_plan(client: httpx.Client, plan: Plan, latency: float) -> list[Sent | None]:
    results: list[Sent | None] = []
    for entry in plan.entries:
        time.sleep(latency)
        results.append(send_entry(client, entry))
    return results


def email_for(entry: Entry) -> dict[str, str]:
    return {"from": SENDER, "to": entry.to, "subject": entry.subject, "text": entry.text}


def sent_from(response: httpx.Response) -> Sent:
    if not response.is_success:
        return Sent(response.status_code, "", server_message(response))
    body: dict[str, object] = response.json()
    if "id" not in body:
        return Sent(response.status_code, "", "The server's answer has no id")
    return Sent(response.status_code, str(body["id"]))


def send_entry(client: httpx.Client, entry: Entry) -> Sent | None:
    if refusal(address_of(client), entry.to) != "":
        return None
    return sent_from(post_email(client, email_for(entry)))


def make_async_client(url: str, key: str, transport: httpx.AsyncBaseTransport | None = None) -> httpx.AsyncClient:
    return httpx.AsyncClient(base_url=url, headers={"Authorization": "Bearer " + key}, transport=transport)


async def post_email_async(client: httpx.AsyncClient, email: dict[str, str]) -> httpx.Response:
    for try_number in range(1, TRIES):
        try:
            return await client.post("/emails", json=email)
        except httpx.ConnectError:
            await asyncio.sleep(WAIT_SECONDS)
    return await client.post("/emails", json=email)


async def send_entry_async(client: httpx.AsyncClient, entry: Entry, latency: float, limit: asyncio.Semaphore) -> Sent | None:
    async with limit:
        await asyncio.sleep(latency)
        if refusal(str(client.base_url).rstrip("/"), entry.to) != "":
            return None
        return sent_from(await post_email_async(client, email_for(entry)))


async def send_all_at_once(client: httpx.AsyncClient, plan: Plan, latency: float, at_once: int) -> list[Sent | None]:
    limit = asyncio.Semaphore(at_once)
    jobs = [send_entry_async(client, entry, latency, limit) for entry in plan.entries]
    return await asyncio.gather(*jobs)


async def send_with_new_client(url: str, key: str, plan: Plan, latency: float, at_once: int, transport: httpx.AsyncBaseTransport | None) -> list[Sent | None]:
    async with make_async_client(url, key, transport) as client:
        return await send_all_at_once(client, plan, latency, at_once)


def send_plan_at_once(url: str, key: str, plan: Plan, latency: float, at_once: int, transport: httpx.AsyncBaseTransport | None = None) -> list[Sent | None]:
    return asyncio.run(send_with_new_client(url, key, plan, latency, at_once, transport))


def email_status(client: httpx.Client, email_id: str) -> Lookup:
    response = client.get("/emails/" + email_id)
    if not response.is_success:
        return Lookup(response.status_code, "", server_message(response))
    body: dict[str, object] = response.json()
    return Lookup(response.status_code, str(body.get("last_event", "")))


def idempotency_key(issue_path: str, to: str) -> str:
    return Path(issue_path).stem + "/" + to


def can_succeed_later(status_code: int) -> bool:
    return status_code == 429 or status_code >= 500


def post_email_resend(entry: Entry, key: str) -> Sent:
    email: resend.Emails.SendParams = {"from": SENDER, "to": entry.to, "subject": entry.subject, "text": entry.text}
    options: resend.Emails.SendOptions = {"idempotency_key": key}
    try:
        answer = resend.Emails.send(email, options)
    except ResendError as error:
        return Sent(int(error.code), "", error.message)
    return Sent(200, answer["id"])


def send_entry_resend(entry: Entry, key: str) -> Sent | None:
    if refusal(resend.api_url, entry.to) != "":
        return None
    sent = post_email_resend(entry, key)
    for try_number in range(1, TRIES):
        if not can_succeed_later(sent.status_code):
            return sent
        time.sleep(try_number)
        sent = post_email_resend(entry, key)
    return sent

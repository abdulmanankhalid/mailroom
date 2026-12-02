import json
from dataclasses import dataclass

from mailroom.mailer import is_practice_recipient


@dataclass
class ToolCall:
    tool_name: str
    addresses: list[str]


def short_name(tool_name: str) -> str:
    return tool_name.split("__")[-1]


def addresses_in(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [str(item) for item in value]
    return []


def addresses_of_email(email: object) -> list[str]:
    addresses: list[str] = []
    if not isinstance(email, dict):
        return addresses
    for field in ["to", "cc", "bcc"]:
        addresses = addresses + addresses_in(email.get(field))
    return addresses


def addresses_of_batch(tool_input: object) -> list[str]:
    addresses: list[str] = []
    if not isinstance(tool_input, dict):
        return addresses
    emails = tool_input.get("emails")
    if not isinstance(emails, list):
        return addresses
    for email in emails:
        addresses = addresses + addresses_of_email(email)
    return addresses


def addresses_of_call(tool_name: str, tool_input: object) -> list[str]:
    name = short_name(tool_name)
    if name == "send-email":
        return addresses_of_email(tool_input)
    if name == "send-batch-emails":
        return addresses_of_batch(tool_input)
    return []


def read_tool_call(text: str) -> ToolCall | None:
    try:
        data: object = json.loads(text.lstrip("﻿"))
    except ValueError:
        return None
    if not isinstance(data, dict):
        return ToolCall("", [])
    tool_name = str(data.get("tool_name", ""))
    return ToolCall(tool_name, addresses_of_call(tool_name, data.get("tool_input")))


def guard_problems(call: ToolCall) -> list[str]:
    return [address + " is not at @example.com or @resend.dev" for address in call.addresses if not is_practice_recipient(address)]

import json
from dataclasses import dataclass

from mailroom.mailer import is_practice_recipient

SEND_TOOLS = ["send-email", "send-batch-emails"]


@dataclass
class ToolCall:
    tool_name: str
    addresses: list[str]
    problems: list[str]


def short_name(tool_name: str) -> str:
    return tool_name.split("__")[-1]


def mentions(text: str, piece: str) -> bool:
    return len(text.split(piece)) > 1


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


def is_readable_recipients(value: object) -> bool:
    return value is None or isinstance(value, str) or isinstance(value, list)


def email_problems(email: object) -> list[str]:
    problems: list[str] = []
    if not isinstance(email, dict):
        return problems
    for field in ["to", "cc", "bcc"]:
        if not is_readable_recipients(email.get(field)):
            problems.append("cannot read the recipients in " + field)
    return problems


def batch_problems(tool_input: object) -> list[str]:
    if not isinstance(tool_input, dict):
        return []
    emails = tool_input.get("emails")
    if not isinstance(emails, list):
        return ["cannot read the emails in the batch"]
    problems: list[str] = []
    for email in emails:
        problems = problems + email_problems(email)
    return problems


def is_unknown_send_tool(name: str) -> bool:
    if name in SEND_TOOLS:
        return False
    for send_tool in SEND_TOOLS:
        if mentions(name, send_tool):
            return True
    return False


def problems_of_call(tool_name: str, tool_input: object) -> list[str]:
    name = short_name(tool_name)
    if name == "send-email":
        return email_problems(tool_input)
    if name == "send-batch-emails":
        return batch_problems(tool_input)
    if is_unknown_send_tool(name):
        return ["mailroom guard does not know the tool " + name]
    return []


def reading_problem(text: str) -> str:
    try:
        data: object = json.loads(text.lstrip("﻿"))
    except ValueError:
        return "it is not JSON"
    if not isinstance(data, dict):
        return "it is not a JSON object"
    return ""


def read_tool_call(text: str) -> ToolCall | None:
    if reading_problem(text) != "":
        return None
    data: dict[str, object] = json.loads(text.lstrip("﻿"))
    tool_name = str(data.get("tool_name", ""))
    tool_input = data.get("tool_input")
    return ToolCall(tool_name, addresses_of_call(tool_name, tool_input), problems_of_call(tool_name, tool_input))


def guard_problems(call: ToolCall) -> list[str]:
    bad_addresses = [address + " is not at @example.com or @resend.dev" for address in call.addresses if not is_practice_recipient(address)]
    return call.problems + bad_addresses

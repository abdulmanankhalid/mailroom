from pathlib import Path


def count_text(text: str, piece: str) -> int:
    return len(text.split(piece)) - 1


def find_subject(text: str) -> str | None:
    first_line = text.split("\n")[0]
    parts = ("\n" + first_line).split("\nSubject:")
    if len(parts) == 1:
        return None
    return parts[1].strip()


def find_preview(text: str) -> str | None:
    parts = text.split("\nPreview:")
    if len(parts) == 1 or count_text(parts[0], "\n") != 0:
        return None
    return parts[1].split("\n")[0].strip()


def find_body(text: str) -> str:
    top_lines = 1
    if find_preview(text) is not None:
        top_lines = 2
    body = ""
    line_number = 1
    for line in text.split("\n"):
        if line_number > top_lines:
            body = body + line + "\n"
        line_number = line_number + 1
    return body


def find_links(body: str) -> list[str]:
    links: list[str] = []
    piece_number = 1
    for piece in body.split("]("):
        if piece_number > 1:
            links.append(piece.split(")")[0])
        piece_number = piece_number + 1
    return links


class Issue:
    def __init__(self, text: str) -> None:
        self.text = text
        self.subject = find_subject(text)
        self.preview = find_preview(text)
        self.body = find_body(text)
        self.links = find_links(self.body)

    def personalize(self, first_name: str) -> "Issue":
        return Issue(self.text.replace("{{first_name}}", first_name))


COMPANY_ADDRESS = "Office 12, Blue Area, Islamabad 44000"
UNSUBSCRIBE_URL = "https://quaror.example/unsubscribe"


def fill_placeholders(issue: Issue, first_name: str) -> Issue:
    text = issue.personalize(first_name).text
    text = text.replace("{{company_address}}", COMPANY_ADDRESS)
    text = text.replace("{{unsubscribe_url}}", UNSUBSCRIBE_URL)
    return Issue(text)


def subject_text(issue: Issue) -> str:
    if issue.subject is None:
        return ""
    return issue.subject


def read_issue(path: str) -> Issue:
    return Issue(Path(path).read_text(encoding="utf-8"))

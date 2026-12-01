from pathlib import Path


def read_issue(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")


def count_text(text: str, piece: str) -> int:
    return len(text.split(piece)) - 1


def has_preview(issue_text: str) -> bool:
    parts = issue_text.split("\nPreview:")
    return len(parts) > 1 and count_text(parts[0], "\n") == 0


def get_preview(issue_text: str) -> str:
    if not has_preview(issue_text):
        return ""
    return issue_text.split("\nPreview:")[1].split("\n")[0].strip()


def get_body(issue_text: str) -> str:
    top_lines = 1
    if has_preview(issue_text):
        top_lines = 2
    body = ""
    line_number = 1
    for line in issue_text.split("\n"):
        if line_number > top_lines:
            body = body + line + "\n"
        line_number = line_number + 1
    return body

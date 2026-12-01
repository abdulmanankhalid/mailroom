from mailroom.issue import count_text, get_body, get_preview, has_preview


def check_subject(issue_text: str) -> list[str]:
    first_line = issue_text.split("\n")[0]
    parts = ("\n" + first_line).split("\nSubject:")
    if len(parts) == 1:
        return ["missing"]
    subject = parts[1].strip()
    if subject == "":
        return ["empty"]
    if len(subject) > 50:
        return ["too long"]
    return []


def has_one_link(body: str) -> bool:
    return count_text(body, "](") == 1 and count_text(body, "](https://") == 1


def is_reason_line(line: str) -> bool:
    parts = line.split("You're getting this because")
    return len(parts) > 1 and parts[0] == ""


def is_unsubscribe_line(line: str) -> bool:
    return count_text(line, "Unsubscribe: {{unsubscribe_url}}") > 0


def has_sign_off(body: str) -> bool:
    second_last = ""
    last = ""
    for line in body.split("\n"):
        if line.strip() != "" and not is_reason_line(line) and not is_unsubscribe_line(line):
            second_last = last
            last = line
    return second_last.strip() == "Talk soon," and last.strip() == "The Quaror team"


def has_footer(body: str) -> bool:
    second_last = ""
    last = ""
    for line in body.split("\n"):
        if line.strip() != "":
            second_last = last
            last = line
    return is_reason_line(second_last) and is_unsubscribe_line(last)


def has_problem(issue_text: str, problem: str) -> bool:
    body = get_body(issue_text)
    if problem == "preview missing":
        return not has_preview(issue_text)
    if problem == "preview empty":
        return has_preview(issue_text) and get_preview(issue_text) == ""
    if problem == "preview too long":
        return len(get_preview(issue_text)) > 90
    if problem == "no greeting":
        return count_text(body, "{{first_name}}") == 0
    if problem == "not exactly one link":
        return not has_one_link(body)
    if problem == "no sign-off":
        return not has_sign_off(body)
    if problem == "no footer":
        return not has_footer(body)
    return check_subject(issue_text) == [problem]


def check_issue(issue_text: str) -> list[str]:
    problems = ["missing", "empty", "too long", "preview missing", "preview empty", "preview too long", "no greeting", "not exactly one link", "no sign-off", "no footer"]
    return [problem for problem in problems if has_problem(issue_text, problem)]

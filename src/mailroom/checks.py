from mailroom.issue import Issue, count_text


def check_subject(issue: Issue) -> list[str]:
    if issue.subject is None:
        return ["missing"]
    if issue.subject == "":
        return ["empty"]
    if len(issue.subject) > 50:
        return ["too long"]
    return []


def begins_with(text: str, start: str) -> bool:
    parts = text.split(start)
    return len(parts) > 1 and parts[0] == ""


def has_one_link(issue: Issue) -> bool:
    return len(issue.links) == 1


def has_link_not_https(issue: Issue) -> bool:
    for link in issue.links:
        if not begins_with(link, "https://"):
            return True
    return False


def repeats_subject(issue: Issue) -> bool:
    if issue.subject is None or issue.preview is None:
        return False
    if issue.subject == "" or issue.preview == "":
        return False
    return begins_with(issue.preview.lower(), issue.subject.lower())


def is_reason_line(line: str) -> bool:
    parts = line.split("You're getting this because")
    return len(parts) > 1 and parts[0] == ""


def is_unsubscribe_line(line: str) -> bool:
    return count_text(line, "Unsubscribe: {{unsubscribe_url}}") > 0


def has_sign_off(issue: Issue) -> bool:
    second_last = ""
    last = ""
    for line in issue.body.split("\n"):
        if line.strip() != "" and not is_reason_line(line) and not is_unsubscribe_line(line):
            second_last = last
            last = line
    return second_last.strip() == "Talk soon," and last.strip() == "The Quaror team"


def has_footer(issue: Issue) -> bool:
    second_last = ""
    last = ""
    for line in issue.body.split("\n"):
        if line.strip() != "":
            second_last = last
            last = line
    return is_reason_line(second_last) and is_unsubscribe_line(last)


def has_problem(issue: Issue, problem: str) -> bool:
    if problem == "preview missing":
        return issue.preview is None
    if problem == "preview empty":
        return issue.preview == ""
    if problem == "preview too long":
        return issue.preview is not None and len(issue.preview) > 90
    if problem == "preview repeats subject":
        return repeats_subject(issue)
    if problem == "no greeting":
        return count_text(issue.body, "{{first_name}}") == 0
    if problem == "not exactly one link":
        return not has_one_link(issue)
    if problem == "link not https":
        return has_link_not_https(issue)
    if problem == "no sign-off":
        return not has_sign_off(issue)
    if problem == "no footer":
        return not has_footer(issue)
    return check_subject(issue) == [problem]


def check_issue(issue: Issue) -> list[str]:
    problems = ["missing", "empty", "too long", "preview missing", "preview empty", "preview too long", "preview repeats subject", "no greeting", "not exactly one link", "link not https", "no sign-off", "no footer"]
    return [problem for problem in problems if has_problem(issue, problem)]

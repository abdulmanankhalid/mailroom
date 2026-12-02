# Mailroom

Mailroom is a command-line tool for one newsletter: **Quaror Agent Notes**.
It reads the subscribers, checks an issue against the email rules, and sends it to a practice mail server.

It never mails a real person. It sends only to a server on `localhost`, and only to addresses at `@example.com` or `@resend.dev`.

## Setup

You need [uv](https://docs.astral.sh/uv/) and [git](https://git-scm.com/). uv installs the right Python (3.12 or newer) and every package for you, so you don't install Python yourself.

### 1. Install uv

On Windows, in PowerShell:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

On macOS or Linux:

```sh
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Close and reopen your terminal, then check it worked:

```powershell
uv --version
```

### 2. Get the code

```powershell
git clone https://github.com/abdulmanankhalid/mailroom.git
```

```powershell
cd mailroom
```

### 3. Install Mailroom

```powershell
uv sync
```

This makes a `.venv` folder inside the project and puts Python, Mailroom and its packages there. Nothing is installed for the rest of your computer.

### 4. Check it works

```text
> uv run mailroom subscribers
Total: 24
small-business: 8
online-stores: 8
agencies: 8
```

Run every `mailroom` command from inside the `mailroom` folder. It reads `data/`, `issues/` and `outbox/` from there.

## Commands

Every command runs with `uv run mailroom ...`. Commands that care about the date take `--run-date YYYY-MM-DD`. Without it they use today.

`subscribers`, `send` and `report` read `data/subscribers.csv`. Give `--subscribers PATH` to read another file.

### `subscribers`: count who is on the list

Reads `data/subscribers.csv`.

```text
> uv run mailroom subscribers
Total: 24
small-business: 8
online-stores: 8
agencies: 8

> uv run mailroom subscribers --since-days 30 --run-date 2026-12-03
Joined in the last 30 days: 5
```

### `next-send`: when the next issue goes out

The first Monday of next month.

```text
> uv run mailroom next-send --run-date 2026-12-03
2027-01-04
```

### `check`: does an issue follow the rules?

Checks an issue file against [docs/email-rules.md](docs/email-rules.md). Prints `OK`, or one line per problem.

```text
> uv run mailroom check issues/issue-01.md
OK

> uv run mailroom check test_issues/two-problems.md
subject too long
no greeting
```

### `import`: check a file of new signups

Accepts each good row and reports every bad row with its row number.

```text
> uv run mailroom import data/new-signups.csv --run-date 2026-12-03
accepted Maria
accepted Ines
row 3, email: is not an email address
row 4, consent: is empty
...
```

### `send`: send an issue to every subscriber

The issue must pass `check` first, or nothing is sent. **Always do a dry run first.** It writes the plan without sending anything.

```text
> uv run mailroom send issues/issue-01.md --dry-run --run-date 2026-12-03
Wrote outbox/plan.json: 24 emails for 2026-12-03
```

A real send needs the practice server running (see below). It writes a record of every email to `outbox/sent.json`.

| Option | What it does |
|---|---|
| `--dry-run` | Write `outbox/plan.json`, send nothing |
| `--at-once N` | Send up to N emails at the same time (N must be 1 or more) |
| `--latency SECONDS` | Wait this long before each email, to practice a slow server |

### `send-one`: send an issue to one address

```powershell
uv run mailroom send-one issues/issue-01.md --to delivered@resend.dev
```

It prints the status code, the email's id, and its status, such as `delivered`.

### `report`: what happened in the last send

Reads `outbox/sent.json`. Prints how many emails each group got, then `No failures` or one line per failure.

### `guard`: stop Claude Code from emailing a real person

A Claude Code hook runs `mailroom guard` and hands it the tool call as JSON on standard input. For the tools `send-email` and `send-batch-emails`, the guard checks every `to`, `cc` and `bcc` address. Each one must be at `@example.com` or `@resend.dev`.

- If any address fails, it prints why on standard error and exits `2`, which tells Claude Code to block the call.
- If the input is not JSON, it blocks the call too.
- Anything else exits `0`.

```text
> echo '{"tool_name": "mcp__resend__send-email", "tool_input": {"to": "sara.ali@gmail.com"}}' | uv run mailroom guard
Refusing to send: sara.ali@gmail.com is not at @example.com or @resend.dev
```

## The practice mail server

`practice_server.py` pretends to be a mail server on `http://localhost:4000`. It keeps the emails in memory and never really mails anyone. Start it in its own terminal and stop it with Ctrl+C.

```powershell
uv run python practice_server.py
```

Two environment variables choose the server. You don't need either one for practice.

| Variable | Default |
|---|---|
| `RESEND_API_URL` | `http://localhost:4000` |
| `RESEND_API_KEY` | `re_practice` |

## Exit codes

| Code | Meaning |
|---|---|
| `0` | All good |
| `1` | A problem in the content: a bad row, an issue that breaks a rule, or a failed email. Every problem is listed. |
| `2` | A problem with a whole file or with the server: missing, not UTF-8, wrong columns, a server that cannot be reached, or a send that is refused. Mailroom stops with one sentence. |

## Files

| Path | What it is |
|---|---|
| `data/subscribers.csv` | The subscribers. Columns: `first_name, last_name, email, group, joined_on, consent` |
| `data/new-signups.csv` | New signups to `import` |
| `issues/` | The newsletter issues |
| `docs/email-rules.md` | The rules every issue must follow |
| `outbox/` | What `send` writes: `plan.json` and `sent.json`. Not committed. |
| `src/mailroom/` | The code, one module per job. Only `commands.py` prints. |
| `test_mailroom.py` | The tests, one per behavior |

## Working on Mailroom

Run these three before every pull request, and paste their real output into it:

```powershell
uv run pytest
```

```powershell
uv run pyright
```

```powershell
uv run mailroom check issues/issue-01.md
```

The rules for working on this project are in [AGENTS.md](AGENTS.md). Changes to `src/mailroom/mailer.py` need approval from its code owner (see [.github/CODEOWNERS](.github/CODEOWNERS)).

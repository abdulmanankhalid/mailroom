# Mailroom

Mailroom is a command-line tool for one newsletter: **Quaror Agent Notes**.
It reads the subscribers, checks an issue against the email rules, and sends it to a practice mail server.

It never mails a real person. It sends only to a server on `localhost`, and only to addresses at `@example.com` or `@resend.dev`.

## Setup

You need [uv](https://docs.astral.sh/uv/). It installs Python and everything else for you.

```powershell
uv sync
```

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

If any address fails, the guard prints why on standard error and exits `2`, which tells Claude Code to block the call.

When the guard is not sure, it says no. It also blocks the call, with exit `2` and one sentence on standard error, when:

| What it gets | What it prints |
|---|---|
| Text that is not JSON | `Cannot read the tool call: it is not JSON` |
| JSON that is not an object, such as a list | `Cannot read the tool call: it is not a JSON object` |
| `to`, `cc` or `bcc` that is not text or a list | `Refusing to send: cannot read the recipients in to` |
| `send-batch-emails` whose `emails` is not a list | `Refusing to send: cannot read the emails in the batch` |
| A send tool it does not know, such as `send-email-v2` | `Refusing to send: mailroom guard does not know the tool send-email-v2` |

Any other tool, such as `Bash`, has nothing to check, so it exits `0`.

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

# AGENTS.md

## Rules

- Mailroom is a command-line tool for one newsletter: Quaror Agent Notes. It reads the subscribers, checks an issue, and sends it to a practice mail server.
- Use uv for everything.
- Never use a real person's email address. Use @example.com, and @resend.dev for practice sends.
- Commit and push after every step.
- Every change goes on a branch and arrives as a pull request.
- A pull request shows its evidence: the real output of `uv run pytest`, `uv run pyright` and `uv run mailroom check`, pasted in, not described.
- Before any send, show me the issue and the number of recipients, and wait for my yes.
- Behaviors first. I give the expected answers, you write them as tests, show them failing, then write the code.
- The checks are now tests, in test_mailroom.py: one test per behavior, each named for the behavior it checks. Run them with `uv run pytest`.
- I decide the test cases and their answers. Never change an expected answer to make a test pass.
- Count length as what Python's `len()` counts, for every limit in docs/email-rules.md. So 👍🏽 counts as 2, though a person sees 1.
- Never read today's date inside the logic. Pass the run date in. Only the command line may read today's date.
- One module per job. Only the commands module prints.
- Every function has type hints, and pyright must be clean. Run it with `uv run pyright`.
- Pass Subscriber and Issue objects around, never raw rows or raw text.
- Data from outside goes through the model before any code uses it.
- Report every problem with its row. No traceback for a user's mistake.
- A problem in a row (bad email, wrong date): report it with its row, keep checking the other rows, then exit 1. A problem with the whole file (missing, not UTF-8, wrong columns): stop right away with one sentence and exit 2.
- The key and the address come from the environment. Sending works only against localhost or https://api.resend.com.
- Handle each status on purpose. Never retry a 4xx.
- Retry only what can succeed later: no connection, a timeout, a 429 or a 5xx. At most 3 tries, with growing waits. Never a 4xx.
- Every send has an idempotency key, made from the issue and the recipient.
- Send with a limit on how many at once.
- When something breaks, show me the full error before changing anything.
- Undo a bad merge with a revert pull request, then add the test that would have caught it.

## How I learn

- I am new to Python. I have completed up to 15.1 of https://agentfactory.panaversity.org/building-ai-workers/programming-fundamentals/ and I update this number as I learn.
- Write only with what I have learned. If something new would really help, stop and tell me its name in one line. I decide.
- When the code uses something new, show me that piece first and ask me to predict what it does. Stay quiet while I guess. Then run it, and explain a line only when I ask.
- When I ask about a new topic or an error, explain it like I am 10, in baby steps.

# REVIEW.md

What a reviewer checks in a Mailroom pull request. Every rule comes from AGENTS.md.

## What GitHub already does

- **The `checks` workflow** (`.github/workflows/checks.yml`) runs `uv run --locked pytest`, `uv run --locked pyright` and `uv run --locked mailroom check issues/issue-01.md` on every pull request and every push to `main`.
- **`main` is protected.** A pull request merges only when:
  - the `checks` workflow passed, and
  - one person who is not the author approved it, and
  - if it changes `src/mailroom/mailer.py`, the sending code, that approval comes from its code owner, `adamskills` (see `.github/CODEOWNERS`).
- **Admins can still bypass all of this.** An admin can merge with a red ❌ or no approval. So the protection is a strong default, not a wall.

The workflow only runs the same tests the owner runs. It cannot see any rule in Part 1. Your approval is the one `main` waits for, so if you miss a Part 1 rule, nothing else will catch it.

Start with Part 1.

## Part 1: Rules no test can catch

Read the pull request, its commits and its diff. A green `uv run pytest` says nothing about any of these.

### How the work arrived

- [ ] **It is on a branch and arrives as a pull request.** Nothing was pushed straight to `main`.
- [ ] **The evidence is pasted, not described.** The pull request has the real output of `uv run pytest`, `uv run pyright` and `uv run mailroom check issues/issue-01.md`, each with its exit code. "All tests pass" with no output does not count.
- [ ] **The evidence is from the last commit.** The hash from `git log --oneline -1` in the evidence matches the pull request's last commit. Output from an older commit proves nothing about the new one.
- [ ] **The pasted evidence agrees with the `checks` workflow.** If the evidence says green but the workflow is red on the last commit, believe the workflow and send the pull request back.
- [ ] **Nobody went around the protection.** No admin bypass to merge, and no change to the workflow or `.github/CODEOWNERS` that weakens a check or removes an owner without the owner asking for it.
- [ ] **Commit and push after every step.** The commits are small steps, each with its own message, not one big commit at the end.

### The tests

- [ ] **Behaviors first.** A commit that adds the new tests, shown failing, comes *before* the commit with the code. Example: in pull request #2, `7f39c9a Add failing tests...` comes before `758c196 Check that the preview...`.
- [ ] **No expected answer was changed to make a test pass.** Look at every changed `assert` line in `test_mailroom.py`. If an expected answer is different, the owner must have asked for it. If not, send it back.
- [ ] **The owner decided the cases and their answers.** New tests match what the owner asked for, not cases the agent made up.
- [ ] **One test per behavior, named for that behavior.** You can tell what a test checks from its name alone, like `test_a_subject_of_51_characters_is_too_long`.

### Safety

- [ ] **No real person's email address, anywhere.** Check data files, test files, docs and the pull request text. Only `@example.com`, and `@resend.dev` for practice sends. The tests stop the code *sending* to other addresses, but nothing stops one being *written* into a file.
- [ ] **No send without a yes.** If anything was sent, the issue and the number of recipients were shown first, and the owner said yes before the send.
- [ ] **No key in the code.** The key and the address come from the environment. No key, token or `.env` file is committed.
- [ ] **When something broke, the full error was shown before anything changed.** No silent fixes.

### The shape of the code

The tests pass whether or not these hold, so read the code.

- [ ] **One module per job. Only the commands module prints.** This should find nothing:

  ```powershell
  git grep -n "print(" -- src/mailroom ":!src/mailroom/commands.py"
  ```

- [ ] **Today's date is never read inside the logic.** The run date is passed in. Only the command line reads today's date. This should find nothing:

  ```powershell
  git grep -n -e "today" -e "now(" -- src/mailroom ":!src/mailroom/commands.py"
  ```

- [ ] **Subscriber and Issue objects are passed around**, never raw rows or raw text.
- [ ] **Data from outside goes through the model first**, before any other code uses it.
- [ ] **Each status is handled on purpose.** No catch-all that hides a status the code did not plan for.
- [ ] **uv for everything.** No `pip install`, no bare `python`. Run things with `uv run`.

### Written for the learner

- [ ] **Only uses what the owner has learned**, up to the lesson number in AGENTS.md. Anything new was named in one line and the owner agreed to it before it was used.

## Part 2: Rules the checks already catch

The `checks` workflow runs every test below on each pull request, and `main` will not merge unless it passes. So for these, the reviewer only confirms the workflow and the pasted evidence are both green. But if the pull request adds new code for one of these rules **without a new test**, ask for the test. The workflow can only run tests that exist.

| Rule from AGENTS.md | Caught by |
|---|---|
| Every function has type hints, pyright is clean | `uv run pyright` shows `0 errors` |
| Length is what `len()` counts, so 👍🏽 is 2 | `test_subject_length_is_what_len_counts_so_this_emoji_is_2`, `test_preview_length_is_what_len_counts_so_this_emoji_is_2` |
| A row problem is reported with its row, the other rows are still checked, exit 1 | `test_new_signups_gives_6_problems_each_with_its_row_and_field`, `test_a_row_with_two_problems_reports_both`, `test_import_prints_accepted_then_every_problem_and_exits_1` |
| A whole-file problem stops with one sentence, exit 2 | `test_import_says_file_not_found_and_exits_2`, `test_import_with_wrong_columns_says_so_and_exits_2`, `test_import_of_a_file_that_is_not_utf_8_says_so_and_exits_2` |
| Send only to `@example.com` or `@resend.dev` | `test_send_email_refuses_a_recipient_not_at_example_com_or_resend_dev`, `test_send_with_resend_refuses_a_recipient_not_at_example_com_or_resend_dev` |
| Send only against localhost or `https://api.resend.com` | `test_send_email_refuses_an_address_that_is_not_localhost`, `test_send_with_resend_refuses_an_address_that_is_not_localhost` |
| The key and the address come from the environment | `test_the_address_and_key_come_from_the_environment` |
| Never retry a 4xx | `test_send_with_resend_never_retries_a_422`, `..._a_409`, `..._a_401` |
| Retry no connection, timeout, 429, 5xx: at most 3 tries, growing waits | `test_send_with_resend_tries_a_500_3_times_waiting_1_then_2_seconds`, `test_send_with_resend_retries_a_429_after_1_second`, `test_send_with_resend_tries_3_times_when_there_is_no_connection`, `test_send_with_resend_tries_3_times_when_it_times_out` |
| Every send has an idempotency key from the issue and the recipient | `test_the_idempotency_key_is_the_issue_file_name_and_the_recipient`, `test_send_with_resend_sends_the_idempotency_key_as_a_header` |
| A limit on how many at once | `test_send_plan_at_once_never_runs_more_than_5_at_once` |
| The issue follows docs/email-rules.md | `uv run mailroom check issues/issue-01.md` prints `OK`, exit 0 |

"No traceback for a user's mistake" is only checked for the mistakes the tests try. For any new way a user can get something wrong, ask for a test.

## Before you approve

- [ ] Every box in Part 1 is ticked, or the pull request says why not.
- [ ] The pasted evidence shows pytest passing, pyright with `0 errors`, and `mailroom check` printing `OK`, all from the last commit.
- [ ] The `checks` workflow is green on the last commit.
- [ ] If `src/mailroom/mailer.py` changed, `adamskills` is the one approving.
- [ ] The Risk section says what could break and who would notice.

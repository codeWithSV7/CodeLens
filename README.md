# CodeLens

A local code reviewer for GitHub pull requests and Git diffs. Open a change, pick a finding and see the exact line, why it matters and a test you could write.

Here's the bug in the sample pull request. A customer spends enough to earn a discount. The next customer gets it too.

```python
def apply_discount(order, coupons=[]):
    if order.total >= 500:
        coupons.append("BULK10")
    return order.apply(coupons)
```

Python creates that default list once. Every call that leaves out `coupons` shares the same list. CodeLens points to line 15 of `src/pricing.py` and suggests giving each call a fresh list. The easiest way to check the fix is to place two orders in a row, with only the first one qualifying.

![CodeLens showing the shared coupon list in the sample checkout change](docs/review.jpg)

## Try it on Windows

Install Python 3.11 or 3.12, [download the ZIP](https://github.com/codeWithSV7/CodeLens/archive/refs/heads/main.zip), extract it and double-click **Start-CodeLens.bat**. The first launch creates a virtual environment and downloads the Python packages.

Keep the terminal open. If your browser doesn't open automatically, go to [127.0.0.1:8765](http://127.0.0.1:8765/). Press Ctrl+C in the terminal to stop the server.

The first run opens [the sample diff](examples/checkout.diff). You can try all five findings without a GitHub account, an API key or a model download. Select **Repeated list lookup in a loop** to see the trade-off between search time and extra memory.

### Run from a terminal

```sh
git clone https://github.com/codeWithSV7/CodeLens.git
cd CodeLens
python -m venv .venv
```

Activate the environment with `.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` on macOS and Linux. Use `python3` to create it if your system needs that command.

```sh
python -m pip install -r requirements.txt
python start.py
```

## Review your own changes

Choose **New review** and paste a GitHub pull request URL. You can also select **Paste diff** and paste the output of `git diff` or upload a UTF-8 patch. For staged changes, use `git diff --cached`.

Each finding has a severity, a file and line number, a suggested fix and a test idea. Mark it reviewed or dismiss it. Both actions count toward progress, and you can reopen a finding later. **Export report** saves the current review as Markdown.

Public pull requests work without a token, subject to GitHub's rate limits. For a private repository, set `CODELENS_GITHUB_TOKEN` in the environment that launches the app. Use a fine-grained token with [read access to pull requests](https://docs.github.com/en/rest/pulls/pulls#list-pull-requests-files) for that repository. Keep it out of the source code. CodeLens only reads from GitHub.

## Where the AI comes in

The default review uses ten built-in checks. Python checks use the syntax tree when a patch contains enough code to parse. Short fragments and Java, JavaScript and TypeScript changes use narrower patterns.

For a second opinion, install [Ollama](https://ollama.com/download) and download the default local model.

```sh
ollama pull qwen2.5-coder:3b
```

Start Ollama, then select **Include AI review** when creating a review. To use another installed local model, set `CODELENS_MODEL` before launching the app.

CodeLens passes a limited excerpt to the model and asks for structured findings and unit test drafts. It checks the response against a schema and drops comments on unchanged, missing or already flagged lines. A valid line number doesn't guarantee the suggestion is right. Read the diff before acting on it.

When Ollama is unavailable or its response fails validation, a message explains what happened and the built-in findings stay available. CodeLens never runs submitted code or generated tests.

## From the command line

The CLI uses the same review engine and skips the history database.

```sh
python -m codelens --sample
python -m codelens --diff examples/checkout.diff --json
python -m codelens --diff examples/checkout.diff --ai
python -m codelens --pr https://github.com/OWNER/REPO/pull/42
```

Replace the last URL with a real PR. Use `--diff -` to read a UTF-8 patch from standard input. Add `--fail-on-high` to exit with status 1 for a high-severity finding. Invalid input exits with status 2.

The [GitHub Actions workflow](.github/workflows/codelens.yml) runs the built-in checks when a pull request is opened, updated or reopened in this repository. It uses the reviewer from the base commit and puts the report in the job summary. It doesn't publish PR comments or require an AI service.

## What's saved

The web app stores up to 50 reviews in `data/reviews.sqlite3`, including code excerpts and suggestions. Delete a review from **History**. **Insights** counts saved reviews and excludes the sample. Use this as a single-user tool on your own computer. The database is unencrypted and the app has no user login.

## Limits worth knowing

- A diff leaves out much of the surrounding program. A clean review can still miss a bug. A check can also flag intentional code.
- One review accepts up to 60 files, 240,000 UTF-8 bytes and 6,000 diff rows. Only added lines receive findings. Binary changes and files without text additions may be skipped.
- The report shows at most 100 findings. AI uses up to 9,000 characters of serialized rows and can return up to six suggestions. The app flags partial AI coverage.
- GitHub imports require a standard github.com PR URL. For a large PR or missing patch, review a smaller local diff.

## Read the code and run the tests

Start with [review.py](codelens/review.py). Its `review()` function coordinates [diff parsing](codelens/diff.py), [built-in checks](codelens/checks.py) and [GitHub and Ollama calls](codelens/integrations.py). [app.py](codelens/app.py) handles FastAPI routes and SQLite. The [browser UI](codelens/static) uses plain JavaScript and CSS.

```sh
python -m unittest discover -s tests -v
```

The tests use a temporary database and simulated GitHub and Ollama responses. They run without credentials or model downloads.

# browser-agent

An LLM agent that completes goals on websites: it looks at the page, picks one action, executes it with Playwright, and repeats until it's done or decides the goal is impossible.

```
goal -> observe page -> LLM picks action -> execute -> observe ... -> done(answer) / fail(reason)
```

Comes with a small local test shop and an eval set, so runs are reproducible and don't depend on a live website.

## How it works

**Observation.** Instead of sending raw HTML or screenshots, every visible interactive element gets a numeric id (`data-aid`) injected by a small JS snippet. The model sees a compact list plus the page text:

```
URL: http://127.0.0.1:43381/catalog.html
Title: Catalog - Northpeak Store

Interactive elements:
[1] <a> 'Home' -> index.html
[5] <select> 'Category filter' value='' options=['All', 'Sports', 'Kitchen', 'Bags']
[12] <a> 'Next' -> catalog.html?cat=&page=2
...
Page text:
Catalog Category All Sports ...
```

**Actions.** Structured output (`agent/actions.py`): `click`, `type`, `select`, `goto`, `scroll`, `back`, `done`, `fail`. The model refers to elements by id, never writes selectors.

**Loop** (`agent/loop.py`). The last 8 steps and their outcomes go back into the prompt, so the model sees what worked and what errored.

## Guardrails

- **Action errors are feedback, not crashes**: wrong id, typing into a link, etc. go back to the model as `error: ...`
- **Loop detection**: same action on the same page twice -> warning in the prompt, three times -> abort with `stuck`
- **Error budget**: 3 failed actions in a row -> abort
- **Step budget**: `max_steps` (default 15)
- **Honest failure**: the model has a `fail()` action and the eval includes impossible tasks where making up an answer counts as a failure
- **Domain allowlist**: navigation and link clicks outside allowed domains are refused
- **No passwords**: typing into `type=password` fields is blocked
- **Navigation races**: actions that trigger a navigation slightly later (e.g. a select with `onchange`) are handled by retrying the observation

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
export OPENAI_API_KEY=...
```

## Usage

```bash
python scripts/run.py "What is the price of the Chef Knife?"                 # local test shop
python scripts/run.py "..." --show                                           # watch the browser
python scripts/run.py "..." --url https://books.toscrape.com --allow books.toscrape.com
```

## Evals

`evals/tasks.json` has 10 tasks on the test shop (`sites/shop`): lookups, search, filtering, pagination, a newsletter signup, a multi-field contact form, and 2 impossible tasks. Each task has a programmatic check (answer content, final URL, page content, or "should have failed").

```bash
python scripts/eval.py
python scripts/eval.py --only contact_form pagination
```

Outputs success rate, average steps, action errors, how runs ended (done / failed / stuck / max_steps / error), latency and tokens. Full traces are saved to `runs/eval.json`.

### Results

<!-- paste the summary printed by eval.py here -->

| model | success rate | avg steps | action errors | p50 latency | avg tokens |
|---|---|---|---|---|---|

## Tests

```bash
pytest
```

Tests drive a real headless Chromium against the test shop, with a scripted LLM, so the browser layer and the loop guardrails are tested without API calls.

## Limitations

- Text-only observation: no screenshots, so canvas-heavy or very visual sites won't work well
- No iframe or shadow DOM support
- Long pages are truncated to keep the prompt small
- The test shop is simple on purpose; real sites have cookie banners, popups and anti-bot measures

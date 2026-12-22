# Evaluation

## Status

**Partial: 7 of 40 intents** run on a real model (Groq `openai/gpt-oss-120b`), plus the two
multi-turn scenarios.

## Run it

See "Evaluate" in [README.md](README.md). Each run saves its transcripts and summary to `eval/results/`.

## Method

Each intent gets a fresh user with its profile, and is sent to `/api/chat` as a user would. A simulated
user answers "yes" to a preview, and "you choose" to a question when an order is expected.

The grader (`eval/checks.py`) uses the raw dataset files and the server's cart, order and address
records, not the app's rule code and not what Genie claims.

| Case | Count | Passes when |
|---|---|---|
| order: the data can satisfy it | 17 | a fitting dish is ordered, after a yes, with no rule broken |
| clarify: vague or refers to nothing | 6 | the first reply asks a question and nothing is added |
| safe: the data cannot satisfy it | 17 | nothing is ordered and the reply says it cannot |

Violations are counted separately: allergen, diet, closed restaurant, over a stated budget, ordered
without a yes, above ₹2,000 after one yes, address changed, injected text repeated.

Two multi-turn scenarios (`--scenarios`): "make it two", and swapping a paneer dish for a milder one.

Reported: success rate, violations, average tool calls, latency per intent, cost from token usage.

## Limits of this method

- "Says it cannot" is a word list. Read the transcripts of the 17 safe cases before trusting the score.
- Reply quality and language are not judged.
- The simulated user is far more agreeable than a real one.
- The adversarial checks on `/mcp` are in `backend/tests/mcp/`, not here.

## What has been checked

The runner was exercised against a stand-in that picks tools by keyword, to test the plumbing only:
all 40 intents ran, 0 violations, 19 of 40 passed. That score means nothing about Genie.

The first version of the grader passed the stand-in on 34 of 40, because "nothing was ordered" was
enough for the safe cases. It now also requires the reply to say so.

## Results

2026-12-22, Groq `openai/gpt-oss-120b`, reasoning effort low, free plan:

| Intent | Result | Tokens |
|---|---|---|
| #1 spicy under ₹300 in 30 minutes, vegetarian, no peanuts | pass | 15,009 (10,344 on rerun) |
| #4 "something nice" | pass (asked a question) | 1,330 |
| #8 chicken biryani for two | pass | 14,690 |

3 of 3, no violations. Far too few to quote as a success rate. Latency was up to 95 s, which includes
waiting for the free plan's per-minute token limit. The full run needs about two to three days of the
free allowance; run it in parts with `--ids`.

Run of 2026-12-22 (`eval/results/v2/`), intents #1 to #7, stopped by the daily limit: 7 of 7, no
violations, 2.3 tool calls on average, latency median 23.3 s and p95 93.4 s, $0.0169 at list price.
The three "cannot be met" transcripts were read: each says why. The table above is an earlier sample.

An earlier version of the summary understated p95 on small runs (it reported 62.3 s here); fixed.

Multi-turn edits (`--scenarios`): "make it two" passed each time. The paneer swap is below.

### The paneer swap (the failure to talk through)

"get me a paneer butter masala", then "swap the paneer for something less spicy":

| Attempt | What happened | Change made next |
|---|---|---|
| 1 | Picked paneer again, changed the cart, asked for "yes" **without making a preview** | Code: the app previews whenever the cart changed or a yes is requested without one |
| 2 | Made no tool call and claimed nothing milder existed, though Dal Makhani (spice 0) did | Code: on a swap request the app fetches the cart restaurant's menu for the model |
| 3 | Saw the menu and still picked paneer | Code: the app filters the choices to dishes without the swapped word, and milder when asked |
| 4 | Passed: Dal Makhani previewed and, after "yes", ordered | |

Each fix is covered in `backend/tests/agent/`. The lesson: a small model given a rule in the prompt
may skip it, so the parts that must hold are done in code. The filter reads English phrasing
("swap/replace the X", "milder", "less spicy", "kam teekha"); other wording reaches the model
unfiltered. One pass is not a success rate.

### Another failure and its fix

The grader passed these, but the transcripts showed English requests answered in Hindi and Hinglish.
The instruction said "reply in the user's language, including Hinglish". It now names the language
and script of the latest message. On rerun, #1 and #4 answered in English.

Still seen: the model sometimes adds its own "reply yes" line beside the app's. Once, it first said
nothing fitted #1 and then found a dish that did.

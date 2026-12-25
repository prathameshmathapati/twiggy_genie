# Twiggy Genie

Food ordering through natural language: a commerce API, an MCP server and the Genie web agent.

**Status:** built and deployed: commerce API, MCP server, Genie and the web app. All 40 sample intents
have been run on a real model (on Groq), across versions. See [Feature status](#feature-status).

| Live | Address |
|---|---|
| Web app | <https://twiggy-genie-patty-15a4.vercel.app> |
| MCP server | `https://twiggy-api-0fwn.onrender.com/mcp` |
| Test token | `POST https://twiggy-api-0fwn.onrender.com/api/eval/token` |
| API docs | <https://twiggy-api-0fwn.onrender.com/docs> |

The server runs on a free plan: after 15 idle minutes the first request takes about a minute.
Use the live addresses in place of `127.0.0.1:8000` in the examples below.

## Test login

On the [web app](https://twiggy-genie-patty-15a4.vercel.app), sign in with this shared demo account:

| Email | Password |
|---|---|
| `demo@example.com` | `12345678` |

Everyone using it shares one cart, profile and order history. For your own, choose **Create an
account** and enter any email and a password of at least 8 characters; nothing needs verifying.

For an MCP client or a script, `POST /api/eval/token` creates a fresh user and returns its token
(see [Get a test token](#get-a-test-token)).

## Feature status

| Requirement | Status |
|---|---|
| M1 Signup, login, profile, address, diet, allergens, budget, per-user isolation | Done, tested |
| M2 Search filters, ETA, menus, cart, orders, status lifecycle, closed restaurants | Done, tested |
| M3 MCP server at `/mcp` with the eight tools | Done, tested with MCP Inspector; Claude Desktop, Claude Code and Cursor not tested |
| M4 Genie: natural language, multi-turn edits, preview and explicit yes | Done, tested on a real model |
| M4 One clarifying question when ambiguous | Mostly: 4 of 4 clarify cases passed, but it once asked a question it did not need |
| M5 Allergen and diet rules, second yes above ₹2,000, injected menu text ignored | Done, tested in application code |
| M6 Eval script and results | Done: see [Evaluation results](#evaluation-results) |
| G1 Streaming replies and tool trace | Done, tested with a scripted model |
| G2 Preference memory | Done, tested with a scripted model |
| G3 Live order tracking in chat | Done, checked in the browser |
| Bonus: Hinglish | Done: 7 of 7 cases on a real model, one of them after correcting the grader |
| Bonus: voice ordering | Done: speech in and out; checked with a stand-in microphone, not yet with a real voice |
| Bonus: suggestions by time of day and weather | Done, tested |
| Bonus: group ordering | Not built |

The web app has no automated tests; it was checked by hand in a browser.

## AI usage log

The project was built with [Claude Code](https://claude.com/claude-code), which wrote the code, tests
and documentation and ran the checks. I gave the requirements, approved the work and reviewed the
result. Design choices and their reasons are in [DECISIONS.md](DECISIONS.md).

| Date (2026) | Done with Claude Code | My direction |
|---|---|---|
| 22 December | Plan, database, commerce API, MCP server, Genie, web app, first evals | Approved the plan and each phase; chose a free model provider over paying per use |
| 24 December | Audit against the problem statement, price-limit and allergy fixes, eval run on #8 to #36, live check | Asked for the audit against the scoring table |
| 25 December | Fixes for flawed replies, web filter and menu fixes, Hinglish, redesign, health check | Reported the filter and menu bugs; supplied the design reference |

Separately from how it was built, the running app's assistant uses `openai/gpt-oss-120b` on Groq.

## Run locally (Windows PowerShell)

Needs Python 3.13 and Docker Desktop. Run from the project root.

```powershell
docker compose up -d --wait
python -m venv backend\.venv
backend\.venv\Scripts\python -m pip install -r backend\requirements-dev.txt
cd backend
.\.venv\Scripts\python -m alembic upgrade head
.\.venv\Scripts\python -m scripts.import_dataset
.\.venv\Scripts\python -m uvicorn app.main:app --port 8000
```

Interactive API docs: <http://127.0.0.1:8000/docs>. Use `127.0.0.1`, not `localhost`: on Windows
the latter can add about 2 seconds to every request.

## Genie and the web app

Genie needs a model. By default it uses `openai/gpt-oss-120b` on [Groq](https://console.groq.com),
which has a free plan. Create a key and put it in `backend/.env` (never commit that file):

```
GROQ_API_KEY=your-key
```

Everything else works without a key. The free plan is small (100 requests and 200,000 tokens a day
when checked in December 2026), which is roughly 15 to 20 orders a day for all users together.

To use Claude instead (billed per use), set `LLM_PROVIDER=anthropic` and provide credentials in the
server's environment: `ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart`

Web app (needs Node.js), from the project root in a second terminal:

```powershell
npm --prefix frontend install
```

```powershell
npm --prefix frontend run dev
```

Open <http://localhost:3000> and create an account. The pages are Home, Explore, Chat with Genie,
Orders and Profile, in a dark green theme with a tab bar on phones. Any dish can be added to the cart or handed to Genie with its **Chat** button,
and the cart stays beside the conversation. Food photos are illustrative: they are loaded from
[Unsplash](https://unsplash.com/license), one per kind of dish, and are not the restaurants' own.

## Get a test token

With the server running, in a second terminal:

```powershell
$token = (Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/eval/token -ContentType 'application/json' -Body '{"diet":"veg","allergens":["peanuts"],"city":"Bengaluru","budget":500}').token
```

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/restaurants?max_price=300&max_eta_minutes=30&min_spice=3" -Headers @{Authorization="Bearer $token"} | ConvertTo-Json -Depth 6
```

`diet` is `veg`, `jain`, `eggetarian` or `nonveg`. Allergens: dairy, egg, gluten, peanut, shellfish,
soy, tree_nut (common spellings such as `peanuts` are accepted; anything else is rejected).
`budget` is optional.

## Connect to the MCP server

| | |
|---|---|
| URL | `http://127.0.0.1:8000/mcp` (Streamable HTTP) |
| Auth | header `Authorization: Bearer <token>`, with the test token above |

Tools: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`,
`track_order`, `cancel_order`. To change or remove a dish, call `add_to_cart` with `mode: "set"`: the
quantity is then the new total, and 0 removes it.

`place_order` needs the `confirmation_id` from `preview_order` (valid 10 minutes, single use, void if
the cart, prices or address change). Above ₹2,000, or above the profile budget, the first call orders
nothing and returns `needs_reconfirmation` with a new ID.

### MCP Inspector (tested)

Needs Node.js. With `$token` set as above:

```powershell
npx -y "@modelcontextprotocol/inspector" --cli http://127.0.0.1:8000/mcp --transport http --header "Authorization: Bearer $token" --method tools/list
```

```powershell
npx -y "@modelcontextprotocol/inspector" --cli http://127.0.0.1:8000/mcp --transport http --header "Authorization: Bearer $token" --method tools/call --tool-name search_restaurants --tool-arg max_price=300 max_eta_minutes=30
```

### Other clients (not yet tested)

Claude Code:

```powershell
claude mcp add --transport http twiggy http://127.0.0.1:8000/mcp --header "Authorization: Bearer $token"
```

Cursor (`mcp.json`):

```json
{"mcpServers": {"twiggy": {"url": "http://127.0.0.1:8000/mcp", "headers": {"Authorization": "Bearer <token>"}}}}
```

Claude Desktop and claude.ai connect from the internet, so they need a deployed HTTPS URL: add a
custom connector and, under request headers, set `authorization` to `Bearer <token>`.

If a client asks you to sign in with OAuth, the token is missing, wrong or expired.

## Evaluate

With the server running and a model key set. On Groq's free plan the full run does not fit in one day,
so run it in parts with `--ids`; on a paid model the runner stops at `--max-cost` (default $5):

```powershell
backend\.venv\Scripts\python eval\run.py --ids 1,4,8
```

```powershell
backend\.venv\Scripts\python eval\run.py
```

```powershell
backend\.venv\Scripts\python eval\run.py --scenarios
```

```powershell
backend\.venv\Scripts\python eval\run.py --hinglish
```

## Hinglish (bonus)

Genie takes orders in Hinglish ("kuch teekha khilao, 300 se neeche", then "haan bhej do"). Words for
yes, no, allergens, price limits and quantities are read by code, so the confirmation gate and the
allergy rule hold in Hinglish too, and the app's own lines are answered in Hinglish. All seven cases
have passed on the real model; see [EVALUATION.md](EVALUATION.md).

## Voice ordering (bonus)

In the chat, tap the microphone and speak in English or Hinglish. The sentence is sent when you stop,
and Genie answers out loud; the speaker button turns that off, or on for typed messages. A spoken
"yes" places an order under the same rules as a typed one, and a sentence cut off halfway is not sent.
It uses the browser's own speech features, so it needs no key. The microphone button appears only where the
browser supports it, such as Chrome and Edge, which may send the audio to their maker to be recognised.

## Suggestions for the moment (bonus)

Home shows "Right for right now": dishes that suit the time in India and the weather in your city,
already checked against your diet and allergies. In the chat, "what should I eat right now?" gives the same
answer without using the model. The weather comes from [Open-Meteo](https://open-meteo.com/) (no key; only the city's
coordinates are sent). Without it, the time of day is used alone. Set `WEATHER_URL=` to turn it off.

Method and results: [EVALUATION.md](EVALUATION.md).

## Evaluation results

**29 of the 40 sample requests (#8 to #36; the brief asks for at least 25).** Run of 2026-12-24,
ending at Groq's free daily limit. Model `openai/gpt-oss-120b`, reasoning effort low.

| Measure | Result |
|---|---|
| Task success, by the grader | 29 of 29 (ordering 13/13, clarifying 4/4, cannot be met 12/12) |
| Constraint violations | 0 |
| Average tool calls | 2.3 |
| Latency per request | median 30.5 s, p95 82.7 s, including waits for the per-minute limit |
| Cost | $0.0740 at list price, $0.0026 per request (nothing charged on the free plan) |
| Multi-turn edits | 2 of 2 ("make it two", swap the paneer) |

On 25 December the remaining four (#37 to #40) were run, and passed, so all 40 have been run on some
version. The grader checks rules and orders, not the wording. Reading the transcripts, **4 of the 29 had a
flawed reply**: one named a dish that does not exist, one said it would add dishes and did not, and
two answered English in Hindi. Those were fixed and the four rerun cleanly. Details, method and limits: [EVALUATION.md](EVALUATION.md);
transcripts in `eval/results/v3/` and `v4/`.

## Deploy (Render + Neon + Vercel)

1. Push the repository to GitHub.
2. Create a Neon Postgres database and copy its connection string.
3. In Render, create a Blueprint from the repository and set `DATABASE_URL` to that string,
   `GROQ_API_KEY`, and `WEB_ORIGINS` (the address from step 5).
4. Load the dataset once, from `backend\` on your machine:

```powershell
$env:DATABASE_URL = "<neon connection string>"; .\.venv\Scripts\python -m alembic upgrade head; .\.venv\Scripts\python -m scripts.import_dataset; Remove-Item Env:DATABASE_URL
```

5. In Vercel, import the repository with root directory `frontend` and set `NEXT_PUBLIC_API_URL` to
   the Render address.

Render's free plan sleeps after 15 idle minutes and takes about a minute to wake, which can time out
automated tests. Use a paid instance or a keep-alive ping of `/api/health` while being evaluated. That
path does not query the database, so the ping does not use up Neon's free compute hours. A custom domain must
be listed in `PUBLIC_HOSTS`, or `/mcp` answers 421.

## Tests

From the `backend` folder:

```powershell
.\.venv\Scripts\python -m pytest
```

They use a separate `twiggy_test` database, which they create and reset.

## Configuration

Defaults work locally. To change them, copy [.env.example](.env.example) to `backend/.env`.

## Stop the database

```powershell
docker compose down
```

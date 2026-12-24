# Twiggy Genie

Food ordering through natural language: a commerce API, an MCP server and the Genie web agent.

**Status:** built and deployed: commerce API, MCP server, Genie and the web app. **Only a few sample
requests have been run against a real model** (on Groq). See [PROGRESS.md](PROGRESS.md).

| Live | Address |
|---|---|
| Web app | <https://twiggy-genie-patty-15a4.vercel.app> |
| MCP server | `https://twiggy-api-0fwn.onrender.com/mcp` |
| Test token | `POST https://twiggy-api-0fwn.onrender.com/api/eval/token` |
| API docs | <https://twiggy-api-0fwn.onrender.com/docs> |

The server runs on a free plan: after 15 idle minutes the first request takes about a minute.
Use the live addresses in place of `127.0.0.1:8000` in the examples below.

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
Orders and Profile. Any dish can be added to the cart or handed to Genie with its **Chat** button,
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
`track_order`, `cancel_order`, and `update_cart_item` (change or remove a dish).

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

Method and results: [EVALUATION.md](EVALUATION.md).

## Evaluation results

**Partial: 7 of the 40 sample requests (the brief asks for at least 25).** The run stopped at
Groq's free daily limit on 2026-12-22. Model `openai/gpt-oss-120b`, reasoning effort low.

| Measure | Result |
|---|---|
| Task success | 7 of 7 (ordering 3/3, clarifying 1/1, cannot be met 3/3) |
| Constraint violations | 0 |
| Average tool calls | 2.3 |
| Latency per request | median 23.3 s, p95 93.4 s, including waits for the per-minute limit |
| Cost | $0.0169 at list price, $0.0024 per request (nothing charged on the free plan) |

Seven requests in order (#1 to #7) are too few to quote as a success rate. Method, limits and the
transcripts: [EVALUATION.md](EVALUATION.md) and `eval/results/v2/`.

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
automated tests. Use a paid instance or a keep-alive ping while being evaluated. A custom domain must
be listed in `PUBLIC_HOSTS`, or `/mcp` answers 421.

## Tests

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

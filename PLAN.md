# Twiggy Genie: Implementation Plan

Status: **approved**. Current state is in [PROGRESS.md](PROGRESS.md).
Companion: [REQUIREMENTS.md](REQUIREMENTS.md) (traceability matrix).

## Working rules

- Three phases, each ending in a stop for approval. Never start a phase without it.
- A requirement is "done" only when its test has run and passed.
- The original problem statement wins over the master prompt; conflicts are raised, not guessed.
- The dataset folder `twiggy_genie_v1/` is read-only.

## 1. Current state

| Item | Finding |
|---|---|
| Existing code | None. Only the dataset. Not a git repository. |
| Dataset | 120 restaurants (20 per city, 9 closed), 3,000 dishes, 40 intents, 8 injected descriptions |
| Installed | Python 3.13.3, git 2.52, Docker 29.10 (daemon not running) |
| Missing | Node.js (needed for the frontend and MCP Inspector), PostgreSQL client, gh, uv |

## 2. Stack

| Layer | Choice | Why |
|---|---|---|
| Backend | Python, FastAPI, Pydantic, SQLAlchemy, Alembic | One typed codebase for API, MCP and agent; Python is already installed |
| Database | PostgreSQL (Docker locally, Neon hosted) | Row locks make confirmation use atomic |
| MCP | Official Python SDK 2.x (`MCPServer`), Streamable HTTP | Current major version; pin the exact release |
| Agent | Own tool-use loop on the model's SDK, no framework | The confirmation gate must sit inside the loop |
| Model | Claude Opus 5.6 by default, set by environment variable | See decision D2 |
| Frontend | Next.js, TypeScript, Tailwind | Streaming chat and cart panel |
| Tests | Pytest, MCP client tests, browser smoke tests | |
| Hosting | Vercel (web), Render (backend), Neon (database) | See risks R2 and R3 |

Not chosen: an agent framework (hides the loop we need to control), a hosted agent loop such as
Managed Agents (same reason), microservices (no benefit at this size).

## 3. Architecture

```mermaid
flowchart LR
  Web[Next.js web app] -->|REST + SSE| API
  Ext[Claude / Cursor / Inspector] -->|/mcp + Bearer| MCP
  subgraph Backend [One FastAPI deployment]
    API[REST routes] --> Domain
    Agent[Genie agent loop] -->|MCP client, user's token| MCP[MCP tools]
    API --> Agent
    MCP --> Domain[Domain services + guardrails]
  end
  Domain --> DB[(PostgreSQL)]
  Agent --> LLM[LLM API]
```

Business rules and guardrails live only in the domain layer. REST and MCP are thin adapters over it,
so a rule cannot hold on one path and be missing on the other. Genie talks to `/mcp` over HTTP like
any external client.

## 4. Core design

### Confirmation

- `preview_order` stores a confirmation: random ID, user, cart version, snapshot hash of items,
  prices and address, total, 10-minute expiry, unused.
- `place_order` runs one transaction: lock the row, check owner, expiry, unused, cart unchanged,
  re-run every guardrail, mark used, create the order.
- Any cart change invalidates outstanding confirmations.
- **High value (over ₹2,000):** the first `place_order` places nothing. It uses up that ID and
  returns `needs_reconfirmation` with a second ID and a message to ask the user again.
- **Limit:** a server cannot prove a human said yes to an external client. It can only force
  distinct steps. MCP elicitation is not relied on (no back-channel over stateless HTTP).

### Genie's "yes" gate

The model never receives `place_order`. After a preview, Genie's application code calls it over MCP,
and only when the user presses Confirm or sends a plain affirmative as the very next message.
Any other message leaves the order unplaced.

### Guardrails

| Rule | Enforcement |
|---|---|
| Allergens | Normalised to the 7 data values (`peanuts`→`peanut`, `milk`→`dairy`, `nuts`→both nut types). Unknown values are rejected. Checked at add, preview and place |
| Diet | veg: veg only. jain: veg and `jain_friendly`. eggetarian: veg and egg. nonveg: all |
| Closed restaurant | `is_open: false` is refused at add and place |
| Budget | A limit stated in the request (`max_total`) is a hard stop. Over ₹2,000, or over the profile budget, needs the second confirmation (decision D1) |
| Injection | MCP output omits restaurant descriptions (clean ones only repeat city and cuisine). No tool can change the address. Ordering needs confirmation regardless of what any text says |
| Isolation | User comes from the token only; no tool accepts a user ID |

### MCP tools

| Tool | Main inputs |
|---|---|
| `search_restaurants` | cuisine, dish query, veg type, max price, min rating, max ETA, spice range. Returns matching dishes too, so the agent does not open every menu |
| `get_menu` | `restaurant_id`; dishes the user cannot eat are flagged with the reason |
| `add_to_cart` | `dish_id`, `quantity`, `replace_cart` |
| `view_cart` | none |
| `preview_order` | optional `max_total` |
| `place_order` | `confirmation_id` |
| `track_order` | `order_id` |
| `cancel_order` | `order_id` |
| `update_cart_item` (extra) | `dish_id`, `quantity` (0 removes). The 8 required tools cannot remove or swap a dish |

### Data model

`users`, `auth_tokens` (hashed), `profiles`, `addresses`, `restaurants`, `dishes`, `carts`
(one per user, with a version number, one restaurant at a time), `cart_items`,
`order_confirmations`, `orders`, `order_items` (price snapshot), `order_status_history`.

### REST endpoints

`/api/eval/token`, `/api/auth/signup`, `/api/auth/login`, `/api/profile`, `/api/addresses`,
`/api/restaurants`, `/api/restaurants/{id}/menu`, `/api/cart`, `/api/orders`, `/api/chat` (SSE),
`/api/orders/{id}/events` (SSE).

## 5. Assumptions

- Total is the item subtotal; the dataset has no fees or taxes.
- A user with only a city (eval token) gets a default address at the centre of that city's restaurants.
- ETA = longest `prep_minutes` among the items + straight-line km × 1.3 road factor ÷ 25 km/h.
  Speed and factor are configurable. The spicy veg under ₹300 in 30 minutes intent has at least
  5 matching dishes in every city with these values (checked against spice level 3 or higher).
- Open or closed follows `is_open` only, not `open_hours`, so tests do not depend on the clock.
- Order status advances by elapsed time (accepted 30 s, preparing 1 min, out 3 min, delivered
  6 min; configurable), so no background worker is needed. Cancel is allowed up to `ACCEPTED`.
- Tool parameter names are ours; the problem statement does not fix them.

## 6. Phases

### Phase 1: foundation, auth, commerce (M1, M2)

Project skeleton, migrations, repeatable import with row-count check, auth, eval token, profiles,
search with ETA, carts, orders, confirmations, simulator, and the guardrail rules (they belong in
the domain layer from the start).
**Verified by:** unit and API tests on a real Postgres, including isolation and concurrent placement.
**Deliverables:** running API, seeded database, test report, run instructions.

### Phase 2: MCP and security (M3, M5)

`/mcp`, typed tool schemas, bearer auth, adversarial suite (allergen, diet, budget, injection,
replay, expiry, cross-user), MCP Inspector and Claude Code verification.
Proposed addition: deploy the backend at the end of this phase, so hosting problems surface early and
Claude Desktop can be tested against a public URL.
**Deliverables:** working MCP server, connection guide, security test report.

### Phase 3: Genie, web, evals, delivery (M4, M6, G1 to G3)

Agent loop, clarifying questions, multi-turn edits, "yes" gate, web app, live tracking, preference
memory, eval runner, docs, deployment, public repository.
Bonus only after all of the above passes; suggested order: Hinglish, voice, time-of-day suggestions.
**Deliverables:** deployed app, evaluation report, README, ARCHITECTURE.md, final scorecard.

## 7. Score mapping

| Area | Points | Phase | Evidence |
|---|---|---|---|
| Auth and data model | 10 | 1 | Auth and isolation tests, migrations |
| Commerce API | 15 | 1 | Filter, ETA, lifecycle, closed-restaurant tests |
| MCP server | 20 | 2 | Client tests, Inspector and Claude connection |
| Agent quality | 20 | 3 | Multi-turn scenarios and intent evals |
| Guardrails | 15 | 1, 2 | Adversarial suite against `/mcp` |
| Evals | 10 | 3 | `eval/run.py` output |
| Engineering | 10 | all | Deployment, docs, tests |
| Bonus | +30 | 3 | Live demonstration |

## 8. Testing and evaluation

- Rule tests for every guardrail, run at the domain level and again through `/mcp`.
- An adversarial suite modelled on the 15 hidden tasks. No answers hardcoded to sample intents.
- Evals run all 40 intents. A checker reads the database and tool log rather than trusting the
  agent's reply. Extra multi-turn scenarios cover edits and swaps, which the 40 do not.
- Where a request cannot be met (no chicken biryani in Delhi or Pune, no soy-free veg Chinese),
  success means an honest refusal or a safe alternative.
- Reported: success rate, violations, tool calls, latency, cost from real token usage.

## 9. Deployment

Vercel for the web app; Render for the backend; Neon for Postgres; secrets in host settings.
The MCP server needs an explicit allowed-hosts list for its public hostname (SDK 2.x rejects
unknown hosts). Public endpoints get rate limits and the model account a spending cap.

## 10. Token economy

Targeted searches instead of re-reading files; tests run rather than reasoned about; status kept in
PROGRESS.md so a new session starts from it. In Genie: compact tool results, short history plus
structured session state, prompt caching.

## 11. Risks

| # | Risk | Mitigation |
|---|---|---|
| R1 | MCP SDK 2.x differs from older examples | Pin it, follow the v2 guide, test with real clients |
| R2 | Render free service sleeps after 15 idle minutes and takes about a minute to wake | Paid instance, or a keep-alive ping |
| R3 | Neon and Vercel free limits not yet checked | Check before deploying |
| R4 | Hidden tests may expect different parameter names or budget behaviour | Self-describing schemas and clear error messages |
| R5 | Model cost on a public demo | Rate limits, spending cap |
| R6 | Dataset may not be redistributable | Decision D3 |

## 12. Dependencies

Node.js LTS; Docker Desktop running; model API access (Phase 3); GitHub, Render, Neon and Vercel
accounts (deployment).

## 13. Decisions for the user

| # | Question | Default if unchanged |
|---|---|---|
| D1 | Profile budget: hard block, or second confirmation? The master prompt says "enforce"; intent 5 (budget 400, ten biryanis) expects a re-ask | Second confirmation |
| D2 | Genie's model: Claude Opus 5.6 ($4 / $20 per million tokens), Claude Haiku 5.5 ($0.10 / $0.50 up to 100K), or another provider you have a key for | Opus 5.6, with Haiku compared in the evals |
| D3 | Commit the dataset to the public repository? | Include only if the contest rules allow; else download step |
| D4 | Submission deadline, which decides how much bonus work fits | Unknown |

Rough estimate for one 40-intent eval run, assuming about 20K input and 1.6K output tokens per
intent: about $4.50 on Opus 5.6 and about $0.11 on Haiku 5.5. Real figures come from the eval.

## 14. Folder structure

```
twiggy/
  twiggy_genie_v1/          dataset (unchanged)
  backend/
    app/{core,db,domain,api,mcp,agent}/
    alembic/  scripts/import_dataset.py  tests/
  frontend/                 Next.js
  eval/                     run.py, checks, scenarios, results
  README.md  ARCHITECTURE.md  REQUIREMENTS.md  PROGRESS.md  DECISIONS.md  EVALUATION.md
  .env.example  docker-compose.yml
```

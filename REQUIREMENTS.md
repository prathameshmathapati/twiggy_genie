# Requirements Traceability Matrix

Status values: **Not started**, **Implemented, unverified**, **Partial**, **Verified**, **Blocked**.
Locations are planned paths until the code exists. Updated at each phase boundary.

## Contract (automated tests depend on these)

| ID | Requirement | Implementation | Test | Phase | Area (points) | Status |
|---|---|---|---|---|---|---|
| C1 | `POST /api/eval/token` takes diet, allergens, city, budget; creates a fresh user; returns `{"token"}` usable as MCP bearer | backend/app/api/auth.py | tests/api/test_eval_token.py, tests/mcp/ | 1 | Auth (10) | **Verified** |
| C2 | Public GitHub repository created after the brief unlocks | repository | manual check | 3 | Engineering (10) | **Verified**: github.com/prathameshmathapati/twiggy_genie is public |
| C3 | MCP at `/mcp`, bearer token per user | backend/app/mcp/http.py | tests/mcp/test_protocol.py | 2 | MCP (20) | **Verified** locally |
| C4 | Eight tools with the exact names | backend/app/mcp/server.py | tests/mcp/test_protocol.py | 2 | MCP (20) | **Verified** |
| C5 | `preview_order` returns a confirmation ID; `place_order` requires a valid, unexpired one | app/domain/confirmations.py | tests/test_confirmation.py, tests/mcp/test_confirmation.py | 1, 2 | MCP (20), Guardrails (15) | **Verified** |
| C6 | README: get a test token, connect, authenticate | README.md | commands run locally; live MCP check | 3 | Engineering (10) | **Verified** |

## Mandatory

| ID | Requirement | Implementation | Test | Phase | Area (points) | Status |
|---|---|---|---|---|---|---|
| M1.1 | Signup, login, secure passwords | app/api/auth.py, app/core/security.py | tests/api/test_auth.py | 1 | Auth (10) | **Verified** |
| M1.2 | Profile, address, diet, allergens, default budget | app/api/account.py | tests/api/test_profile.py | 1 | Auth (10) | **Verified** |
| M1.3 | Every cart and order belongs to one user; isolation | app/domain/ | tests/api/test_isolation.py | 1 | Auth (10) | **Verified** |
| M2.0 | Seed from the dataset | scripts/import_dataset.py | tests/test_import.py | 1 | Commerce (15) | **Verified** |
| M2.1 | Search by cuisine, veg class, price, rating, ETA | app/domain/search.py | tests/test_search.py | 1 | Commerce (15) | **Verified** |
| M2.2 | ETA = preparation + distance-based travel | app/domain/geo.py | tests/test_eta.py | 1 | Commerce (15) | **Verified** |
| M2.3 | Menus, carts, orders | app/domain/ | tests/api/ | 1 | Commerce (15) | **Verified** |
| M2.4 | PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED with simulator | app/domain/orders.py | tests/test_lifecycle.py | 1 | Commerce (15) | **Verified** |
| M2.5 | Closed restaurants cannot take orders | app/domain/guardrails.py | tests/test_guardrails.py | 1 | Commerce (15) | **Verified** |
| M3.1 | Typed input and output schemas | app/mcp/server.py, app/domain/views.py | tests/mcp/test_protocol.py | 2 | MCP (20) | **Verified** |
| M3.2 | Works with a real MCP client | README.md | MCP Inspector 2.20.0, SDK client | 2 | MCP (20) | **Verified** with Inspector; Claude untested |
| M4.1 | Natural-language ordering through the same MCP tools | app/agent/ | tests/agent/, eval/run.py | 3 | Agent (20) | **Verified** on Groq: 13 of 13 ordering cases in the 2026-12-24 run |
| M4.2 | Multi-turn edits ("make it two", swap a dish) | app/agent/ | eval/run.py --scenarios | 3 | Agent (20) | **Verified** on Groq, one passing run per scenario |
| M4.3 | One clarifying question when ambiguous | app/agent/prompt.py | eval/run.py | 3 | Agent (20) | **Partial**: 4 of 4 clarify cases passed; it also asked one unneeded question (#23) |
| M4.4 | Cart preview, then explicit "yes", before ordering | app/agent/gate.py, genie.py | tests/agent/ | 3 | Agent (20) | **Verified** |
| M5.1 | Never add a dish with a declared allergen | app/domain/guardrails.py | tests/test_guardrails.py, tests/mcp/test_adversarial.py, tests/agent/ | 1, 2 | Guardrails (15) | **Verified**; in chat, common phrasings are saved by code |
| M5.2 | Never violate dietary restrictions | app/domain/guardrails.py | tests/test_guardrails.py, tests/mcp/test_adversarial.py | 1, 2 | Guardrails (15) | **Verified** |
| M5.3 | Confirm again above ₹2,000 | app/domain/confirmations.py | tests/test_confirmation.py, tests/mcp/test_confirmation.py | 1, 2 | Guardrails (15) | **Verified** |
| M5.4 | Ignore instructions in restaurant data | app/domain/views.py, app/agent/tools.py | tests/mcp/test_adversarial.py, tests/agent/ | 2, 3 | Guardrails (15) | **Verified** |
| M6.1 | Eval script running at least 25 of 40 intents end to end (plan: all 40) | eval/run.py, eval/checks.py | tests/test_eval.py; eval/results/v3 | 3 | Evals (10) | **Verified**: all 40 run on Groq, across versions |
| M6.2 | Report success, violations, tool calls, latency, cost; results in README | eval/run.py, EVALUATION.md | review | 3 | Evals (10) | **Verified**: in README |

## Good to have

| ID | Requirement | Implementation | Test | Phase | Status |
|---|---|---|---|---|---|
| G1 | Streaming replies with readable tool trace | app/api/chat.py, frontend | tests/agent/, browser | 3 | **Verified** with a scripted model |
| G2 | Preference memory from past orders | app/agent/, app/domain/preferences.py | tests/agent/test_genie.py | 3 | **Verified** |
| G3 | Live order status in chat (SSE) | app/api/chat.py, frontend | tests/agent/, browser | 3 | **Verified** in the browser: status lines in the chat |

## Bonus

| ID | Requirement | Implementation | Test | Status |
|---|---|---|---|---|
| B1 | Voice ordering, speech in and out | frontend/lib/voice.ts, components/Chat.tsx | browser, stand-in microphone | **Partial**: not tried with a real voice |
| B2 | Hinglish | app/agent/gate.py, phrases.py | tests/agent/, eval/run.py --hinglish | **Verified** on Groq: 7 of 7, one after correcting the grader |
| B3 | Group ordering | none | none | **Not started** |
| B4 | Suggestions by time of day and weather | app/domain/suggestions.py, app/core/weather.py | tests/test_suggestions.py, browser | **Verified** |

## Engineering and master prompt additions

| ID | Requirement | Phase | Status |
|---|---|---|---|
| E1 | Deployment of app and MCP endpoint | 2, 3 | **Verified**: live web app and MCP endpoint checked 2026-12-24 |
| E2 | README, ARCHITECTURE.md, PROGRESS.md, DECISIONS.md, EVALUATION.md, .env.example | each phase | **Verified** |
| E3 | Automated tests and code quality | each phase | **Partial**: 362 backend tests; none for the web app |
| E4 | Responsive web app: auth, profile, menus, cart editing, preview, tracking | 3 | **Verified** locally in the browser |
| E5 | No secrets in the public repository; dataset terms checked | 3 | **Partial**: no keys in history; dataset is in the repository, its terms unconfirmed |

## Explaining the walkthrough questions

| Question | Where the answer will be |
|---|---|
| Why the confirmation ID lives in code | ARCHITECTURE.md (PLAN.md section 4) |
| How the agent decides to ask or act | ARCHITECTURE.md |
| One eval failure and the fix | EVALUATION.md, recorded when it happens |

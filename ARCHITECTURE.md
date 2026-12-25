# Architecture

What is built. The original plan is in [PLAN.md](PLAN.md).

```mermaid
flowchart LR
  Web[Next.js web app] -->|REST + SSE| API
  Ext[Claude / Cursor / Inspector] -->|/mcp + Bearer| MCP
  subgraph Backend [One FastAPI process]
    API[REST routes] --> Domain
    API --> Agent[Genie]
    Agent -->|MCP over HTTP, the user's token| MCP[MCP tools]
    MCP --> Domain[Domain rules]
  end
  Domain --> DB[(PostgreSQL)]
  Agent --> LLM[Groq or Claude API]
```

## Layers

```
app/api      REST routes: authenticate, open one transaction, call the domain
app/mcp      MCP tools and bearer auth for /mcp; same pattern as app/api
app/agent    Genie: model interface, tool loop, the "yes" gate, chat storage
app/domain   every business rule; returns typed views
app/db       models and the transaction helper
app/core     config, clock, errors, hashing
```

Rules live only in `app/domain`, so REST and MCP cannot disagree.

## MCP server

- Official Python SDK 2.4, Streamable HTTP at `/mcp`, in the same process as the REST API.
- **Stateless:** no MCP session exists, so none can be taken over. Each request carries its token.
- `BearerAuth` answers 401 before the request reaches MCP. It puts the user id on that request, and
  tools read it from there. No tool has a user parameter.
- The SDK's OAuth layer is not used: tokens are issued by Twiggy and there is no authorization server
  to advertise.
- Unknown `Host` or `Origin` values are refused (DNS rebinding protection).
- Rule refusals are tool errors of the form `CODE: message`; unexpected failures reveal nothing.
- Outputs are the domain's typed views, which become each tool's output schema.

## Public endpoints

Token, signup and login are limited to 60 requests per minute per address. The counts are in memory
and the address can be forged behind a proxy, so this slows abuse rather than preventing it.

## Database

| Table | Notes |
|---|---|
| `users`, `auth_tokens` | argon2 password hashes; only SHA-256 hashes of tokens are stored |
| `profiles` | diet (checked), allergens, default budget |
| `addresses` | partial unique index: one default per user; the city comes from here |
| `restaurants`, `dishes` | keyed by the dataset's own ids |
| `carts`, `cart_items` | one cart per user, one restaurant at a time, with a version number |
| `order_confirmations` | random id, cart version, snapshot hash, total, limit, stage, expiry |
| `orders`, `order_items`, `order_status_history` | price and address snapshots; unique `confirmation_id` |
| `conversations` | the frozen system prompt, the message history and the pending confirmation |
| `preferences` | tastes the user asked Genie to remember |

## Why the confirmation ID lives in code

A model can be persuaded, confused or wrong, and external assistants are not under our control.
So `confirmations.place` is the only code that creates an order, and it requires all of:

1. the confirmation exists and belongs to the token's user;
2. it is unused, unreplaced and unexpired;
3. the cart version and a hash of items, prices and address still match;
4. every guardrail still passes, re-run at that moment.

The cart row is locked first and the confirmation row second, so parallel requests queue up. A
unique constraint on `orders.confirmation_id` backs this up in the database.

Orders above ₹2,000 or above the profile budget need two steps: the first `place` uses up the ID,
orders nothing and returns a second ID. The server can force two distinct calls; it cannot prove
that a human agreed between them. External assistants are asked to in the tool descriptions; Genie
enforces it in its own code, below.

## Guardrails

- Allergen and diet checks run at add, preview and place.
- Unknown allergen words are rejected, never silently dropped.
- Restaurant descriptions are stored but never returned, so injected text cannot reach an agent.
- The user is derived from the bearer token. No request accepts a user id.
- Another user's order or confirmation looks the same as one that does not exist.

## ETA and simulator

ETA = slowest dish's preparation time + straight-line distance × 1.3 ÷ 25 km/h, rounded up.
Order status is computed from elapsed time when the order is read, and each step is recorded in the
history. No background worker is needed.

## Search

A query is matched against dish, restaurant and cuisine names, singular or plural. Assistants tend to put
filters into it, so "spicy", "vegetarian" and "jain" become the filters they mean, and a cuisine or
restaurant named in full narrows where to look ("north indian paneer"). A search reads plain columns
for the city's dishes and builds full records only for those it returns.

## Suggestions and voice

`GET /api/suggestions` maps the hour in India and the weather (`app/core/weather.py`: cached for 30
minutes, 2.5 s timeout, any failure means "unknown") to kinds of dish, then finds them through the same `search`, so
diet, allergy and closed-restaurant rules apply. The chat answers "what should I eat now?" from the
same function, in code. An earlier version told the model the time and weather in every chat; on the
real model it then recommended dishes for "kuch khilao yaar" instead of asking its one question, so
that was dropped. Voice is only in the web app (`frontend/lib/voice.ts`): speech becomes an ordinary chat message.

## Genie

A short tool loop of our own, so the confirmation gate sits inside it. The model sits behind one
interface: Groq by default (`app/agent/groq.py`), Claude optionally (`llm.py`). The loop calls the same `/mcp` tools as any external assistant, with the signed-in user's token.

**What code decides, not the model**

| Decision | Rule (`app/agent/gate.py`, `genie.py`) |
|---|---|
| Placing an order | The model is never given `place_order`, and a call to it is refused. Code calls it when the very next message is a plain yes, or the Confirm button names the pending preview |
| What "yes" means | The whole message must match a short list (English and Hinglish). "yes but make it two", "ok" and "yes?" do not count |
| High value | The second yes is a separate message |
| A stated price limit | "under 300" is read from the user's words and applied as `max_total` to every preview until an order is placed or the limit is changed. Times ("within 30-40 minutes"), head counts and bare numbers under 50 are not prices |
| Cancelling | Refused unless the user's message asks to cancel |
| "What should I eat now?" | Answered by the app from `/api/suggestions`. With a limit, allergy or anything else in the message, the model gets it |
| Checkout and "Not now" | The cart's button and a plain no are handled by the app with no model call, so they work when the model is unavailable |
| Asking for the yes | Only the app asks, with the server's total. The model's own "reply yes" sentence is left out of the stream when a preview is waiting |
| Reply language | English, Hinglish or Hindi is read from the message and stated to the model each turn |
| Allergies and diet said in chat | Common English and Hinglish phrasings ("no peanuts", "I'm allergic to soy", "I am jain") are read by code and saved to the profile before the turn goes on, so the server enforces them. Other wording relies on the model calling `add_dietary_restriction`. Genie can only tighten, never relax |

**How it decides to ask or act.** This is the model's judgement, guided by the system prompt: act when
a sensible choice exists ("something spicy under 300"), ask one question when the request names no
food or constraint, or refers to something that is not there ("make it two" with an empty cart). The
eval's clarify and ordering cases measure it. Nothing irreversible depends on it.

**What the app does when the model does not.** If a turn changes the cart, or asks for a yes, and
made no preview, the app previews the cart itself, so a yes always refers to something real. For a
swap ("swap the paneer for something less spicy") the app fetches the cart restaurant's menu and
narrows it to the dishes that fit before the model answers. An empty search tells the model to search
again rather than guess. A reply that promises to add a dish when nothing was added, or quotes a rupee
amount the model was never given, gets a correction under it.

**Live tracking.** After an order is placed from the chat, the web app follows
`/api/orders/{id}/events` and posts each status change into the conversation. Those lines are not
part of the model's history.

**History.** Only appended to, with the system prompt fixed per chat (Claude requires this for its
thinking blocks). The Groq adapter translates the same stored history into its own message shape. A tool
call that was cut off is answered but not run. Profile changes reach the next chat; the server
enforces them immediately.

**Limits.** One turn at a time per user (in memory, so one server instance), 20 messages a minute, 10
model steps a turn. A turn finishes even if the browser disconnects.

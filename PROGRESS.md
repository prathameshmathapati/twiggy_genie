# Progress

**Current phase:** 3. Built and tested locally. Waiting on things only the owner can provide.

## Done

Phase 1: database, dataset import, auth and eval token, profiles, search and ETA, cart, orders,
status simulator, guardrails.

Phase 2: `/mcp` with the eight required tools, typed schemas, per-user bearer
auth, adversarial suite, rate limits, Dockerfile and `render.yaml`.

Phase 3: Genie (tool loop, code-enforced yes, price limit, preference and order memory), chat and
tracking streams, web app, eval runner with multi-turn scenarios, documentation.

Web app redesign: dark green theme, top bar (tab bar on phones), Home with dish photos, categories and restaurants,
Explore with filters and menus, chat with the cart beside it, orders and profile pages. A dish can
be sent to the chat from its card.

## Test results

- `python -m pytest`: 362 passed (scripted model; real server, MCP and database; Groq mocked)
- Real model (Groq), 2026-12-24: intents #8 to #36, 29 of 29 by the grader with no violations (4
  replies flawed on reading); both multi-turn scenarios passed
- `npm run build` in `frontend/`: compiles and type-checks
- Browser, local: sign up, ask, preview, confirm by typing yes, live status to delivered, menu
  browsing, add to cart, address change, phone width
- Redesign checked in the browser with a stand-in model: add to cart, send a dish to chat,
  preview, confirm, orders page, filters, menu, profile, sign-in screen, phone width
- Container built and run locally; chat without credentials says so
- Phase 2: MCP Inspector 2.20.0 checks

## Blocked or pending

| Item | Needs |
|---|---|
| Dataset in the public repository | The owner to confirm the contest allows it |
| Claude Desktop, Claude Code, Cursor checks | Those clients installed |

## Known issues and limits

- A server cannot prove an external assistant asked the user before calling `place_order`
- Rate limits and the one-turn-at-a-time lock are per instance
- The web app keeps its token in `localStorage`; a reload starts a new chat
- No "fish" allergen: the dataset does not tag it, so such a profile is rejected
- The web app has no automated tests
- Bonus: Hinglish, voice and suggestions built; group ordering not. Voice was checked with a stand-in
  microphone, not a real one
- Search changed after the last real-model run; rerun some intents when the model quota returns

## Next step

The flaws in EVALUATION.md are fixed and intents #37 to #40 run; commit and deploy when the owner says.

Deployed (Vercel, Render, Neon). Checked on the live server on 2026-12-24: 401 without a valid token,
test token, search, menu, diet and peanut refusals, cart, preview, place, reused confirmation refused,
track, another user blocked, cancel.

The 2026-12-24 fixes are deployed and were checked there signed in: `/mcp` lists exactly the eight
tools; `add_to_cart` sets and removes a quantity; "no peanuts" typed in chat was saved to the profile
and a peanut dish was then refused; "within 30-40 minutes" was not read as a price limit. No order
was placed.

2026-12-25, web app pass in a local browser (desktop and phone width): sign up, sign in and out,
home, filters, menus, cart, chat ordering, checkout, live status, cancel, profile and addresses.
Fixed: no veg or non-veg filter; filters could not be combined or applied inside a menu; categories
matched restaurant names; each menu dish repeated per size; "Add" jumped to the top; checkout gave no
Confirm button; no saved addresses; delivery time shown for an undeliverable cart; phone popup cut
off and city hidden.

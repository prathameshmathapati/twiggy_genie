# Decisions

| # | Decision | Alternative | Reason |
|---|---|---|---|
| 1 | Synchronous SQLAlchemy | async | Simpler; FastAPI and the MCP SDK run sync handlers on threads |
| 2 | Opaque tokens, hashed in the database | JWT | Revocable, nothing to sign or rotate |
| 3 | Over the profile budget: second confirmation | hard block | Intent 5 expects a re-ask. A limit stated for the order (`max_total`) is a hard stop |
| 4 | Only the latest preview's confirmation is valid; a refused `max_total` also retires it | several live confirmations | An older preview must not get round a newer limit |
| 5 | Dishes from another city are refused (`NOT_DELIVERABLE`) | allow | Cross-city delivery is impossible; not stated in the problem statement |
| 6 | Open or closed follows `is_open` only | also `open_hours` | Tests must not depend on the time of day |
| 7 | `spice_level` accepts 0 to 5 | 1 to 5 as the dataset README says | 430 dishes in the data have level 0 |
| 8 | A query's words must all appear in one field | across fields | "masala dosa" matched unrelated dishes |
| 9 | One transaction per request via `unit_of_work` | commits inside services | One place decides commit or rollback; REST and MCP share it |
| 10 | Own bearer check on `/mcp` | SDK `TokenVerifier` with `AuthSettings` | The SDK's settings describe an OAuth server that does not exist |
| 11 | Stateless MCP with JSON responses | sessions and SSE | Per-request identity, survives restarts; no server-initiated messages are needed |
| 12 | Quantities are changed and dishes removed by `add_to_cart` with `mode: "set"` | a ninth tool, `update_cart_item` (the first version) | The contract names eight tools; the default mode behaves as before |
| 13 | `track_order` without an id returns the latest order | require it | "Where is my order?" works |
| 14 | `search_restaurants` returns matching dishes | restaurants only | Saves opening every menu |
| 15 | Own tool loop on the Anthropic SDK | agent framework, tool runner, Managed Agents | The confirmation gate and per-turn state must sit inside the loop |
| 16 | Genie's code places the order, with no model call | let the model call `place_order` after "yes" | A persuaded or confused model cannot order; the reply also states the true total |
| 17 | A price limit is parsed from the user's words | trust the model to pass `max_total` | A forgotten argument must not break a stated limit. A false match only causes a refusal the user can lift |
| 18 | System prompt and history frozen and append-only | rebuild the prompt each turn | Replayed thinking blocks must follow the same history |
| 19 | Server-side refusal fallbacks on (Opus and Sonnet) | none | A wrongly declined request is retried instead of failing |
| 20 | No eager input streaming for tool calls | on | Inputs are tiny, and buffered inputs arrive already validated as JSON |
| 21 | Web app calls the API directly, with CORS | proxy through Next.js | Proxies may buffer event streams |
| 22 | Groq `gpt-oss-120b` by default, Claude opt-in | Claude by default; a local Ollama model | The owner does not want to pay per use; a hosted site cannot reach a laptop model. The free limits are tight |
| 23 | Groq called over plain HTTP | the Groq or OpenAI SDK | One endpoint, and no new dependency |
| 24 | The app previews when the model changed the cart or asked for a yes without one | trust the prompt | Seen on the real model: "reply yes" with nothing behind it |
| 25 | The app fetches and filters the menu for a swap | trust the model to look and to choose | Seen on the real model: it skipped the lookup, then picked the swapped ingredient again |
| 26 | Dish photos linked from Unsplash by dish name | copies in the repository; generated or no images | Free to use, keeps the repository small; a tile without a photo still works |

Defaults from the plan accepted at approval: Genie's model Claude Opus 5.6 (compare Haiku 5.5 in
evals); commit the dataset only if the contest rules allow. The deadline is still unknown.
| 27 | Allergies and diet typed in the chat are saved by code, permanently | leave it to the model; hold them for one chat only | A missed allergy is the worse error. A wrong match only tightens the profile, and the user can undo it there |

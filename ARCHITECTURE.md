# Architecture

## System Flow

```text
User / AI Client (Claude, Cursor, MCP Inspector, Genie UI)
        │
        ├──► FastAPI REST Endpoints (/api/*)
        └──► MCP Streamable HTTP Server (/mcp)
                    │
                    ▼
            Guardrails Layer (app/guardrails.py)
            - Diet & allergen checks
            - Prompt injection sanitization
            - Confirmation ID & >₹2,000 double-confirm
                    │
                    ▼
            In-Memory Store (app/db.py)
            - Users, Restaurants, Dishes
            - Carts, Confirmations, Orders + Status Simulator
```

## Data Model
- `USERS`: `token -> {diet, allergens, city, budget, address}`
- `RESTAURANTS`: `rest_id -> restaurant metadata` (seeded from `data/restaurants.json`)
- `DISHES`: `dish_id -> dish metadata` (seeded from `data/dishes.json`)
- `CARTS`: `token -> [{dish_id, name, price, qty}]`
- `CONFIRMATIONS`: `confirmation_id -> {token, items, total, expires_at, requires_extra_confirm}`
- `ORDERS`: `order_id -> {order_id, token, items, total, created_at, cancelled}`

Order statuses advance automatically every 20 seconds: `PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`.

## Key Trade-offs
1. **Guardrails in code, not just prompts:** Diet/allergen blocking, closed-restaurant rejection, and `confirmation_id` verification are enforced inside `app/guardrails.py` and the API/MCP handlers so an LLM cannot bypass them via prompt injection or hallucination.
2. **Expiring `confirmation_id` flow:** Separating `preview_order` and `place_order` ensures the user sees the final total (and re-confirms if over ₹2,000) before an order is created.
3. **In-memory store vs. persistent DB:** Chosen for fast setup and zero external DB failures during evaluation; can be swapped to Postgres/SQLite without changing the API or MCP layer.

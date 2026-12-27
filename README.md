
# Twiggy Genie — AI Food Ordering over MCP

Twiggy Genie exposes a food delivery commerce backend, safety guardrails, and an MCP (Model Context Protocol) server over Streamable HTTP so any MCP-capable AI assistant can search restaurants, manage carts, preview orders, and place orders safely per user.

## Setup & Run Locally

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Mac/Linux:
source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload
```

- Swagger API docs: `http://127.0.0.1:8000/docs`
- MCP endpoint: `http://127.0.0.1:8000/mcp`

## Getting a Test Token

Automated tests and MCP clients authenticate with a per-user bearer token:

```bash
curl -X POST [http://127.0.0.1:8000/api/eval/token](http://127.0.0.1:8000/api/eval/token) \
  -H "Content-Type: application/json" \
  -d '{"diet": "veg", "allergens": ["peanuts"], "city": "Pune", "budget": 500}'
```

Response:
```json
{"token": "tw_..."}
```

Pass the token in subsequent requests as:
```text
Authorization: Bearer tw_...
```

## MCP Tools Exposed at `/mcp`
- `search_restaurants`
- `get_menu`
- `add_to_cart`
- `view_cart`
- `preview_order`
- `place_order`
- `track_order`
- `cancel_order`

## Eval Results

Run the evaluation script while the server is running:
```bash
python evals/run_evals.py
```

Latest run:
- Total Intents Run: 25
- Task Success: 25/25 (100.0%)
- Constraint Violations: 0
- Average Tool Calls: 2.00
- Average Latency: 8.5 ms

## Feature Status
- [x] Auth & per-user token creation (`POST /api/eval/token`)
- [x] Commerce API (restaurants, menus, carts, orders, status simulator)
- [x] MCP server with all 8 required tools at `/mcp`
- [x] Code-level guardrails (diet, allergen, closed restaurant, >₹2,000 confirmation, prompt injection sanitization)
- [x] Evaluation script (`evals/run_evals.py`)

## AI Usage Log
Used an AI assistant to scaffold the initial FastAPI/MCP structure, troubleshoot local Uvicorn setup, and draft documentation. Dataset integration, guardrails testing, and final submission verification were completed manually.
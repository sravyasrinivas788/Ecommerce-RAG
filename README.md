# Ecommerce RAG

A production-style Retrieval-Augmented Generation system for an e-commerce store, built on the Olist, Amazon Reviews, and ABO product datasets. It answers product/policy/review questions via hybrid search (dense + BM25), and answers order/payment questions via identity-scoped commerce tools — all orchestrated by a LangGraph agent behind a single `/chat` endpoint.

## Architecture

- **PostgreSQL** is the single source of truth for everything: products, reviews, Olist orders/customers/payments, policy documents, customer credentials, sessions' escalation tickets, audit log, security events, and the LangGraph checkpointer's own state.
- **Qdrant** (dense vectors) and the **BM25 index** (`bm25_index.pkl`) are both derived/synced from Postgres — never a separate source of truth. A Postgres `LISTEN`/`NOTIFY` trigger + an always-on listener process re-embeds changed rows automatically.
- **Redis** holds ephemeral state only: per-session conversation history (TTL-based) and the semantic answer cache.
- **LangGraph** implements the router/orchestrator as a state graph (`agent/graph.py`) with a Postgres-backed checkpointer, which is what makes mid-conversation clarifying questions (`interrupt()`/resume) durable across server restarts.

## Prerequisites

- Docker Desktop (for Postgres, Qdrant, Redis)
- Python 3.10
- A [Groq](https://console.groq.com) API key (primary LLM)
- A [Google AI Studio](https://aistudio.google.com) API key (fallback LLM, Gemini)

## Setup

### 1. Install dependencies

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

### 2. Configure environment variables

Create a `.env` file in the project root:

```
DATABASE_URL=postgresql://Sravya:Sravya@localhost/Ecommerce
QDRANT_URL=http://localhost:6333
REDIS_URL=redis://localhost:6379
JWT_SECRET=<any long random string>
GROQ_API_KEY=<your Groq key>
GOOGLE_API_KEY=<your Google AI Studio key>
```

### 3. Start infrastructure

```powershell
docker compose up -d
```

This starts Postgres, Qdrant, Redis, and Redis Commander (a UI for inspecting Redis at `http://localhost:8081`).

### 4. Create the database schema

```powershell
Get-Content db/schema.sql | docker exec -i ecommerce-rag-postgres-1 psql -U Sravya -d Ecommerce
```

### 5. Apply migrations (in this order)

```powershell
Get-Content db/migrations/cdc_triggers.sql | docker exec -i ecommerce-rag-postgres-1 psql -U Sravya -d Ecommerce
Get-Content db/migrations/audit_log.sql | docker exec -i ecommerce-rag-postgres-1 psql -U Sravya -d Ecommerce
Get-Content db/migrations/customer_creds.sql | docker exec -i ecommerce-rag-postgres-1 psql -U Sravya -d Ecommerce
Get-Content db/migrations/admin_feedback.sql | docker exec -i ecommerce-rag-postgres-1 psql -U Sravya -d Ecommerce
Get-Content db/migrations/escalation_ticket.sql | docker exec -i ecommerce-rag-postgres-1 psql -U Sravya -d Ecommerce
Get-Content db/migrations/security_events.sql | docker exec -i ecommerce-rag-postgres-1 psql -U Sravya -d Ecommerce
```

(The LangGraph checkpointer's own tables are created automatically the first time the API starts — no manual step needed for those.)

### 6. Load and process the data

```powershell
.venv\Scripts\python scripts\load_data.py        # loads products, reviews, Olist orders, and the policy PDF into Postgres
.venv\Scripts\python ingestion\chunk_policy.py    # splits the policy PDF into sections
.venv\Scripts\python -m ingestion.embed           # embeds products, reviews, and policies into Qdrant
.venv\Scripts\python -m ingestion.bm25_index      # builds bm25_index.pkl for keyword search
```

### 7. Seed demo customer accounts

```powershell
.venv\Scripts\python scripts\customer_creds_seed.py
```

This creates 5 demo accounts (real `customer_unique_id`s from the Olist data) with password `demo1234`. To test the admin-only endpoints, flip one account to admin:

```powershell
docker exec -it ecommerce-rag-postgres-1 psql -U Sravya -d Ecommerce -c "UPDATE customer_creds SET is_admin = true WHERE customer_unique_id = '<one of the seeded ids>';"
```

### 8. Start the CDC refresh listener

```powershell
docker compose up -d --build refresh_listener
```

This watches Postgres for changes to `products`/`reviews`/`policies` and re-embeds them into Qdrant automatically — needed for `/upload/policy` to actually become searchable after upload.

### 9. Start the API

```powershell
uvicorn api.main:app --reload
```

Open `http://127.0.0.1:8000/docs` for the interactive Swagger UI.

> **Note:** if you run without `--reload`, you must manually restart the server after any code change — Python does not hot-reload.

## Using the API

### Authenticate

```
POST /auth/login
{"customer_unique_id": "<a seeded id>", "password": "demo1234"}
```

Returns a JWT `access_token`. Pass it as `Authorization: Bearer <token>` on every other request.

### Endpoints

| Endpoint | Auth | Purpose |
|---|---|---|
| `POST /auth/login` | — | Verify credentials, issue a JWT |
| `POST /chat` | customer | Main entry point — ask anything |
| `GET /current_user` | customer | Confirm who the token belongs to |
| `GET /sessions/{session_id}` | admin | Inspect a session's conversation history |
| `POST /upload/policy` | admin | Upload a new policy PDF (auto-chunked, auto-embedded) |
| `POST /feedback` | customer | Thumbs up/down on a chat turn |
| `GET /health` | — | Container healthcheck |

### `/chat`

```
POST /chat
{"session_id": null, "message": "What is the return policy for electronics?"}
```

- Omit `session_id` on the first message; reuse the one returned in every response to continue the same conversation.
- The agent classifies intent (product question, policy question, review summary, order status, order history, payment info) and routes accordingly — commerce questions are always scoped to the logged-in customer, never to an id the client supplies.
- If a product reference is ambiguous (e.g. several similarly-named matches for a review lookup), the response comes back as `{"needs_clarification": true, "question": "..."}` instead of an answer — reply with your choice in a follow-up `/chat` call using the **same** `session_id` to continue.
- Obvious prompt-injection attempts are rejected with a `400` and logged to `security_events`. PII typed into a message (email, phone, card-like numbers) is redacted before it reaches the model or gets stored in session history.
- Low-confidence or unanswerable questions get escalated to a ticket (`escalation_tickets`) instead of guessing.
- Repeated/similar public questions (product, policy, review) are served from a semantic cache instead of re-running retrieval + generation.

## Project structure

```
api/            FastAPI app, auth, routes
agent/          LangGraph router: graph, nodes, escalation, input guardrails, checkpointer
retrieval/      Hybrid (dense + BM25) search, product review lookup
commerce/       Identity-scoped order/payment tools
llm/            Model gateway (Groq primary, Gemini fallback)
app/            Session store, cache-version bump, semantic cache (all Redis-backed)
ingestion/      Normalization, chunking, embedding, and the CDC refresh listener
db/             Schema + migrations
scripts/        One-off data-loading and seeding scripts
data/           Source datasets (Amazon/ABO, Olist, policy PDF)
```

## Troubleshooting

- **A code change doesn't seem to take effect**: restart the server (`uvicorn` without `--reload` caches everything in memory).
- **An old test session behaves oddly after a fix**: conversation state is checkpointed in Postgres per `session_id`, so it survives restarts — start a fresh session (omit `session_id`) to rule out stale state from before a fix.
- **Qdrant client/server version warning on startup**: harmless for this project's scale; set `check_compatibility=False` only if it becomes an actual problem.

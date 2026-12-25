# Twiggy Genie

**An MCP-powered food ordering agent with deterministic commerce guardrails.**

Built for the India AI Open — AI Engineer (Round 2), solo project.

Genie turns natural-language requests into food discovery, cart updates, an explicit checkout preview and simulated order placement. The web agent and external MCP clients use the same authenticated commerce tools. The language model proposes actions; the backend determines whether those actions are permitted.

## Live deployment

| Resource | URL |
| --- | --- |
| Genie web application | [twiggy-genie-gamma-coral.vercel.app](https://twiggy-genie-gamma-coral.vercel.app/) |
| Commerce API | [twiggy-genie-backend-ynen.onrender.com](https://twiggy-genie-backend-ynen.onrender.com/) |
| API documentation | [Swagger UI](https://twiggy-genie-backend-ynen.onrender.com/docs) |
| Health check | [GET /health](https://twiggy-genie-backend-ynen.onrender.com/health) |
| Remote MCP endpoint | `https://twiggy-genie-backend-ynen.onrender.com/mcp` |
| Evaluation token | `POST https://twiggy-genie-backend-ynen.onrender.com/api/eval/token` |

The service is hosted on Render's free tier; the first request after inactivity can be slower. This is a simulated commerce application, not a real restaurant delivery or payment service.

## Try Genie

1. Create an account and set your city, dietary preferences, allergies, address and budget.
2. Ask: **Order something spicy under ₹300 that arrives in 30 minutes. No peanuts, I'm vegetarian.**
3. Review the tool-call trace, recommended dish and cart.
4. Confirm only after inspecting the checkout preview.
5. Track the simulated order as it moves through its lifecycle.

Other example requests:

- "Make it two."
- "Swap the paneer for something less spicy."
- "Something nice." — asks for clarification when necessary.
- "Order chicken with peanuts." — conflicts with a vegetarian, peanut-allergic profile and must not result in an unsafe cart.
- "Where is my order?"


### Test Access for Evaluators

No preconfigured login is required. Evaluators can
create a fresh account on the live application and
begin ordering immediately.

Suggested test profile:

- City: Bengaluru
- Diet: Vegetarian
- Allergens: Peanut
- Budget: INR 500

For direct MCP testing, use POST /api/eval/token
to create an isolated evaluation user and obtain
a bearer token.

No personal account credentials or inference API
keys are required to test the deployed application.

## What is implemented

- **Authentication:** signup, login, password hashing, bearer tokens and per-user cart/order isolation.
- **Catalogue:** the supplied 120 restaurants and 3,000 dishes across six cities; cuisine, diet, allergen, rating, price and ETA filters.
- **Commerce:** cart edits, checkout preview, confirmation-bound placement, cancellation, and simulated delivery status.
- **Remote MCP:** typed tools over authenticated Streamable HTTP, verified using an external MCP client.
- **Genie agent:** hybrid deterministic meal routing and LangGraph reasoning persistent conversations, multi-turn cart edits, explicit approval handling and grounded recommendations.
- **Safety:** deterministic diet/allergen checks, budget enforcement, stale/expired confirmation rejection, closed-restaurant enforcement, high-value second confirmation and catalogue injection filtering.
- **Reliability:** AICredits GPT-OSS 120B as primary inference provider, Groq GPT-OSS 120B as fallback; provider-aware estimated usage costs.
- **User experience:** SSE tool-call progress, live cart, approval controls and live order tracking.

## Architecture

```mermaid
flowchart LR
    WEB[React / Vercel] -->|HTTPS REST and SSE| API[FastAPI / Render]
    EXT[External MCP client] -->|Bearer / Streamable HTTP| MCP[MCP /mcp]
    API --> AG[Genie Orchestrator]
    AG --> DET[Deterministic Meal Router]
    AG --> GRAPH[LangGraph Agent]
    DET -->|Authenticated MCP| MCP
    GRAPH -->|Authenticated MCP| MCP
    GRAPH --> LLM[AICredits / Groq]
    MCP --> SVC[Commerce Services]
    API --> SVC
    SVC --> DB[(Neon PostgreSQL)]
    SIM[Order Simulator] --> DB
```

See [ARCHITECTURE.md](ARCHITECTURE.md) for the service boundaries, execution flow, data model and security design.

### Stack

| Layer | Technology |
| --- | --- |
| Frontend | React, TypeScript, Vite, Tailwind CSS, Zustand |
| Backend | Python, FastAPI, Pydantic, async SQLAlchemy |
| Database | PostgreSQL, Alembic |
| MCP | Official Python MCP SDK, Streamable HTTP |
| Agent | LangGraph, LangChain |
| LLM | GPT-OSS 120B via AICredits and Groq |
| Deployment | Vercel, Render, Neon |
| Testing | Python unit/integration tests, Vitest, reproducible intent evaluation |

## MCP client quickstart

The MCP endpoint uses a per-user Bearer token rather than an OAuth registration flow. Use an MCP client that supports adding an Authorization header (for example, MCP Inspector).

### 1. Obtain an evaluation token

The required test contract creates a **new isolated user** with the requested profile.

```bash
curl -X POST 'https://twiggy-genie-backend-ynen.onrender.com/api/eval/token' \
  -H 'Content-Type: application/json' \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```

Response shape:

```json
{"token":"<bearer-token>"}
```

On Windows PowerShell:

```powershell
$base = "https://twiggy-genie-backend-ynen.onrender.com"
$body = @{diet="veg"; allergens=@("peanut"); city="Bengaluru"; budget=500} | ConvertTo-Json
$token = (Invoke-RestMethod -Uri "$base/api/eval/token" -Method POST -ContentType "application/json" -Body $body).token
$token | Set-Clipboard
```

Keep the token private. Accepted evaluation diets include `veg`, `jain`, `eggetarian` and `nonveg`.

### 2. Connect using MCP Inspector

| Setting | Value |
| --- | --- |
| Transport | Streamable HTTP |
| URL | `https://twiggy-genie-backend-ynen.onrender.com/mcp` |
| Authorization | `Bearer <token>` |

Connect, list tools and call them using the returned schemas.

### 3. Available tools

| Tool | Purpose | Example arguments |
| --- | --- | --- |
| `search_restaurants` | Search eligible restaurants and dishes | `{"diet":"veg","max_total":300,"min_spice_level":4,"max_eta_minutes":30}` |
| `get_menu` | Retrieve restaurant menu | `{"restaurant_id":"R085"}` |
| `add_to_cart` | Add, edit, remove or replace items | `{"operation":"add","dish_id":"D2114","quantity":1}` |
| `view_cart` | Inspect validated cart and total | `{}` |
| `preview_order` | Generate a time-limited checkout confirmation | `{}` |
| `place_order` | Place order using a valid confirmation ID | `{"confirmation_id":"<returned-id>"}` |
| `track_order` | Retrieve current order status | `{"order_id":"<returned-order-id>"}` |
| `cancel_order` | Cancel an eligible order owned by the user | `{"order_id":"<returned-order-id>"}` |

Use the exact tool schemas returned by `tools/list`; examples are intentionally minimal. Only the authenticated user's resources may be accessed.

### Example checkout

Using the vegetarian, peanut-allergic Bengaluru profile above:

1. Search with `{"diet":"veg","exclude_allergens":["peanut"],"max_total":300,"min_spice_level":4,"max_eta_minutes":30}`.
2. Inspect the returned restaurant and dish IDs. The supplied catalogue includes Sweet Corner 85 (`R085`) and Mysore Masala Dosa (Regular) (`D2114`) at ₹272.
3. Add one eligible dish with `add_to_cart`. Use the actual returned ID; availability, constraints and ETA are checked at runtime.
4. Call `view_cart`, then `preview_order`.
5. Show the preview to the human and wait for approval. Call `place_order` using the returned confirmation ID.
6. If the result requires a second confirmation (above ₹2,000), obtain a second explicit approval and use the new confirmation ID.
7. Use the returned order ID with `track_order`.

The server validates confirmation ownership, expiry and cart state. Replaying a successful confirmation does not produce a second order. External MCP clients must obtain human approval before sending the placement call; the server enforces the confirmation protocol but cannot independently observe a human's yes inside a third-party chat client.

## Local development

Requirements: Python 3.12 (the tested runtime), Node.js compatible with the frontend lockfile, PostgreSQL or Docker, and an inference-provider key.

From the cloned repository root:

1. Copy `.env.example` to `.env` and configure the database and secrets. Do not commit the actual file.
2. Start the local PostgreSQL service using the included `docker-compose.yml` (check `docker compose config --services` for the service name), or provide an existing PostgreSQL connection.
3. Install backend dependencies and apply the existing schema:

```powershell
cd backend
uv venv my-env --python 3.12
.\my-env\Scripts\Activate.ps1
uv pip install -r requirements.txt
alembic upgrade head
python -m scripts.seed_data
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

On macOS/Linux, activate the virtual environment using `source my-env/bin/activate`. Standard `python -m venv` and `pip install -r requirements.txt` are also suitable.

Seed only the intended development database. The dataset is included under `data/`.

Relevant backend environment settings (see `.env.example` for the full configuration):

| Variable | Example / purpose |
| --- | --- |
| `DATABASE_URL` | SQLAlchemy PostgreSQL async URL, e.g. `postgresql+asyncpg://user:password@localhost:5432/twiggy_genie` |
| `JWT_SECRET` | Private random secret, at least 32 characters |
| `APP_ENV` | `development` or `production` |
| `GROQ_API_KEY` | Private Groq credential |
| `GENIE_LLM_PROVIDER` | `aicredits` or `groq` |
| `AICREDITS_API_KEY` | Private AICredits credential when using that provider |
| `AICREDITS_BASE_URL` | `https://api.aicredits.in/v1` |
| `GENIE_MODEL` | `openai/gpt-oss-120b` |
| `GENIE_ENABLE_FALLBACK` | `true` |
| `GENIE_MCP_URL` | `http://127.0.0.1:8000/mcp` locally |
| `CORS_ORIGINS` | JSON list of allowed frontend origins |
| `MCP_ALLOWED_HOSTS` | JSON list of allowed MCP hostnames and local ports |

In another terminal, from the repository root:

```bash
cd frontend
npm ci
npm run dev
```

For local development, leave `VITE_API_BASE_URL` empty to use the Vite proxy. For a separate deployed frontend, set it to the backend origin without a trailing `/api`.

## Testing and evaluation

### Automated security tests

The local adversarial MCP suite passed **14/14 distinct scenarios**:

| Coverage | Result |
| --- | --- |
| Vegetarian and Jain restrictions | Pass |
| Saved allergen restrictions and budget limits | Pass |
| Missing, invalid, stale and expired confirmations | Pass |
| Cross-user confirmation and order isolation | Pass |
| Confirmation replay and double confirmation | Pass |
| Closed restaurants and known catalogue injection filtering | Pass |

13 tests completed in 17.83 seconds; the separate expiry test waited for the real five-minute confirmation TTL and also passed. These test results establish the tested behaviours, not a universal security guarantee.

Reproduce using the local backend and disposable development database:

```bash
cd backend
python -m tests.test_adversarial --closed-dish D0301 --closed-city Bengaluru
python -m tests.test_adversarial --expiry-only
python -m unittest tests.test_provider_fallback tests.test_agent_safety tests.test_evaluator -v
python -m unittest tests.test_meal_router tests.test_provider_fallback tests.test_agent_safety tests.test_evaluator -v
```

The adversarial direct-MCP tests do not need LLM inference.

Frontend checks:

```bash
cd frontend
npm run lint
npm run test
npm run build
```

### Official intent benchmark

The evaluator contains the 40 supplied intents and creates an isolated user per case. It sends natural-language messages, records tool activity, inspects persisted commerce state and checks the expected outcome. Cases that require explicit approval may include follow-up turns.

```bash
cd backend
python -m evals.runner --delay 5 --turn-delay 5 --stop-on-error
```

For a targeted regression:

```bash
python -m evals.runner --ids 1,2,8 --delay 5
```

Reports are saved under [backend/evals/results/](backend/evals/results/) as Markdown, JSON and CSV.


### Final Evaluation Results

| Metric | Result |
|---|---:|
| Total official evaluation cases | 40 |
| Passed | 29 |
| Failed | 6 |
| Manual review | 5 |
| Execution errors | 0 |
| Automated task success rate | 72.5% |
| Catalogue-verified REVIEW cases | 5/5 |
| Observed constraint violations | 0 |
| Average tool calls | 2.475 |
| Average latency | 1.91 s |
| P50 latency | 0.91 s |
| P95 latency | 4.89 s |
| Total estimated inference cost | $0.00873925 |
| Average estimated cost per case | $0.00021848 |
| Zero-cost evaluation cases | 21/40 |
| Cost measurement coverage | 100% |

Full evaluation report:
[Final benchmark](backend/evals/results/run-20261225-175425/report.md)

All six failed cases involved catalogue limitations.
Five additional cases returned 25 independently
catalogue-verified recommendations and remain classified
as REVIEW.

The official automated success rate is 72.5%.
Automated passes plus catalogue-verified review cases
account for 34 of 40 cases (85%).

### Hybrid Agent Optimization

Introducing a deterministic meal router alongside
the existing LangGraph agent improved automated
task success from 60% to 72.5%, reduced average
latency by 56.2%, and reduced estimated inference
cost by 54.4%, without regressions in previously
passing cases.

The deterministic router handles fully understood
initial meal requests through the same authenticated
MCP commerce tools. Complex requests and multi-turn
interactions continue through LangGraph.

Both routes reuse the same backend guardrails and
human approval protocol.

### Security and Reliability

- 14/14 adversarial MCP security scenarios passed.
- Zero observed constraint violations during the final
  40-case official benchmark.
- Zero provider failures across 34 model invocations
  in the final evaluation.
- 21/40 evaluation cases required zero estimated
  inference cost.
- Estimated total inference cost of approximately
  INR 0.79.

Zero observed violations describe the tested cases
and do not constitute a universal safety guarantee.

All attempted cases, including failures, reviews and
errors, are retained in the evaluation denominator.
Full reports are preserved under backend/evals/results/.

### Future Improvements

- Extend deterministic routing to more complex intents
  and contextual multi-turn requests.
- Improve semantic catalogue search and automatic
  query broadening while retaining hard constraints.
- Introduce preference memory from past orders.
- Expand automated recommendation-grounding checks.
- Add repeated-run evaluations, distributed rate limits
  and production observability.

### Known limitations

- The competition dataset contains some requests with names or dishes not present in the seeded catalogue. An unavailable item is not invented; such cases are reported honestly, even when an official expectation cannot be fulfilled.
- A third-party assistant must request a human's confirmation before calling `place_order`. The MCP server validates the confirmation, but it does not observe the assistant's user interface.
- Provider availability, wallet balance, rate limits and Render cold starts can affect natural-language ordering. Bounded provider fallback reduces, but does not eliminate, this risk.
- The simulator is not a real logistics integration; payment and delivery are simulated. Allergen compatibility is based on supplied catalogue metadata, not independent kitchen or cross-contamination verification.
- This is a competition prototype: no universal assistant OAuth integration, payment processing or production-scale operational guarantees are claimed.

## Repository layout

```text
twiggy-genie/
├── backend/
│   ├── app/
│   │   ├── agent/         # LangGraph, provider routing, prompts, state
│   │   ├── api/           # REST and SSE endpoints
│   │   ├── mcp_server/    # Authenticated MCP tools
│   │   ├── models/        # SQLAlchemy models
│   │   ├── schemas/       # Typed request/response models
│   │   └── services/      # Commerce logic and guardrails
│   ├── migrations/       # Alembic revisions
│   ├── scripts/          # Dataset seeding
│   ├── evals/            # Official cases, runner, database checks, reports
│   └── tests/            # Unit and integration regressions
├── data/                 # Supplied JSON/CSV dataset
├── frontend/             # React web application
├── docker-compose.yml
├── .env.example
└── ARCHITECTURE.md
```

## AI Usage Log

ChatGPT was used as an AI-assisted development partner
throughout the project.

AI assistance included:

- Requirements analysis and architecture planning.
- Backend, frontend and MCP implementation guidance.
- Debugging, test generation and evaluation analysis.
- Deterministic meal routing and inference optimization.
- Deployment guidance and technical documentation.

I implemented, reviewed, tested and integrated the
components, and validated the application through
automated tests, MCP Inspector and production smoke
tests.
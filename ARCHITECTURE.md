# Twiggy Genie — Architecture

## 1. Design goals

Twiggy Genie is a simulated food commerce backend exposed through authenticated MCP and a natural-language ordering web application. Its central design choice is to separate probabilistic inference from deterministic transaction enforcement.

- A hybrid agent chooses between deterministic meal routing and LLM-based LangGraph reasoning. Both use the same authenticated MCP tools.
- Simple, fully understood initial meal requests are translated into typed filters without inference; complex or contextual requests are interpreted by the LLM.
- Commerce services validate identity, availability, dietary rules, prices, cart totals and checkout state.
- PostgreSQL is the source of truth for users, carts, confirmations, orders and persistent conversations.
- The same commerce functionality is exposed to the web application and third-party MCP clients.
- Every transaction must be evaluated against actual persisted state, not merely the language model's response.

## 2. System context

```mermaid
flowchart TB
    U[Web user] --> WEB[React SPA / Vercel]
    C[External MCP client] --> MCP
    WEB -->|HTTPS REST and SSE| API
    subgraph Backend[FastAPI service / Render]
        API[REST API]
        AG[Genie turn orchestration]
        ROUTER[Deterministic meal router]
        GRAPH[LangGraph agent]
        MCP[MCP Streamable HTTP /mcp]
        AUTH[Bearer validation]
        SVC[Commerce services]
        SAFE[Guardrails and checkout validation]
        SIM[Order status simulator]
        API --> AG
        AG --> ROUTER
        AG --> GRAPH
        AG -->|Explicit approval handler| MCP
        ROUTER -->|Loopback MCP client| MCP
        GRAPH -->|Loopback MCP client| MCP
        MCP --> AUTH
        AUTH --> SVC
        API --> SVC
        SVC --> SAFE
    end
    GRAPH -->|Primary| AIC[AICredits GPT-OSS 120B]
    GRAPH -.->|Retryable failure| GR[Groq GPT-OSS 120B]
    SAFE --> DB[(Neon PostgreSQL)]
    SIM --> DB
    API --> DB
```

The backend deliberately runs the REST API, MCP transport and simulator in one FastAPI service. This reduces deployment overhead during the competition, while module boundaries keep responsibilities separate. In production, Genie connects to the MCP endpoint using the backend's loopback address; external clients use the public HTTPS endpoint.

## 3. Repository modules

| Module | Responsibility |
| --- | --- |
| `app/main.py` | FastAPI application, CORS middleware, MCP mounting, lifecycle and health check |
| `app/config.py` | Typed environment configuration |
| `app/database.py` | Async SQLAlchemy engine and session lifecycle |
| `app/api/` | Auth, profile, catalogue, cart, orders, chat SSE, evaluation token endpoints |
| `app/mcp_server/` | Per-request authentication, typed tool registration and HTTP transport |
| `app/services/` | Business rules, ETA, cart/order validation and simulation |
| `app/models/` | Persistent relational entities |
| `app/schemas/` | Pydantic validation and typed API contracts |
| `app/agent/graph.py` | Reasoning/tool graph, compact tool results, approval proposals, shared traced MCP execution and preview formatting |
| `app/agent/meal_router.py` | Conservative parser for simple meal requests, typed filter construction, deterministic ranking, recommendations or draft cart previews without LLM inference |
| `app/agent/chat_service.py` | Conversation persistence, explicit approval handling and hybrid turn orchestration; selects the deterministic route when eligible, otherwise LangGraph |
| `app/agent/providers.py` | Model creation, tool binding and bounded provider failover |
| `app/agent/safety.py` | Deterministic conversational safety shortcuts |
| `app/agent/mcp_client.py` | Authenticated connection to the same MCP tool interface |
| `backend/evals/` | Official intent runner, outcome scoring, independent database snapshots and reports |
| `backend/tests/` | Security, agent, commerce and evaluation regression tests |

## 4. Data model

The following diagram describes logical relationships, rather than every physical column.

```mermaid
erDiagram
    USER ||--o| CART : owns
    USER ||--o{ ORDER_CONFIRMATION : receives
    USER ||--o{ ORDER : places
    USER ||--o| CONVERSATION : owns
    RESTAURANT ||--o{ DISH : offers
    CART ||--o{ CART_ITEM : contains
    DISH ||--o{ CART_ITEM : referenced_by
    RESTAURANT ||--o{ ORDER : fulfils
    ORDER ||--o{ ORDER_ITEM : contains
    USER {
        uuid id PK
        string diet
        string city
        json allergens
        int budget_paise
    }
    CART {
        uuid user_id PK
        int revision
        int budget_limit_paise
    }
    CART_ITEM {
        uuid user_id FK
        string dish_id FK
        int quantity
    }
    RESTAURANT {
        string id PK
        string city
        boolean is_open
    }
    DISH {
        string id PK
        string restaurant_id FK
        string veg_type
        boolean jain_friendly
        int price_paise
        int prep_minutes
        json allergens
    }
    ORDER_CONFIRMATION {
        uuid id PK
        uuid user_id FK
        int cart_revision
        string cart_fingerprint
        int stage
        datetime expires_at
    }
    ORDER {
        uuid id PK
        uuid user_id FK
        string status
        int total_paise
    }
    ORDER_ITEM {
        uuid order_id FK
        int quantity
        int price_paise
    }
    CONVERSATION {
        uuid user_id PK
        json history
        json pending
    }
```

### Data choices

- The supplied dataset has 120 restaurants and 3,000 dishes. Stable catalogue IDs are used in tool calls.
- Monetary calculations use integer paise in storage, avoiding floating-point errors when comparing checkout totals.
- Cart ownership is associated with an authenticated user, not an ID supplied by the LLM.
- A cart revision changes when relevant cart state changes. The confirmation also captures a fingerprint of the approved state.
- Order items preserve the purchase snapshot rather than depending solely on the current menu price.
- Conversations retain bounded history, recent dishes and pending approval state for follow-up turns.
- Alembic manages schema evolution. Seeding is a separate operation and is not repeated on each deployment.

## 5. Authentication and authorization

1. A user signs up or logs in over REST. Passwords are hashed using Argon2; bearer access tokens identify the authenticated user.
2. HTTP dependencies and MCP authentication resolve the user from the validated token.
3. Cart and order operations scope queries and mutations to that user.
4. An order or confirmation belonging to another user is rejected, typically without revealing whether that resource exists.
5. The competition's `POST /api/eval/token` endpoint creates a fresh user for every evaluation profile, rather than granting access to an existing account.

MCP uses Streamable HTTP and a bearer token at `/mcp`. The application configures explicit MCP host allowlists and REST CORS origins. CORS controls browser access; bearer validation is the actual authentication boundary. Server host/origin validation is not a substitute for authorization.

A third-party MCP client must support supplying the bearer token. The prototype does not implement a universal consumer-assistant OAuth registration flow.

## 6. Catalogue and constraint enforcement

The search path filters by city, cuisine, rating, diet, allergies, quantity, price, budget and estimated delivery time. It provides structured menu data including eligible dish IDs and constraint information.

Estimated delivery time combines the dish preparation estimate with distance-based travel derived from user and restaurant coordinates (Haversine distance with a road-distance adjustment and assumed travel speed). It is a simulation, not a live traffic estimate. Evaluation users without a precise address use the configured city location.

The commerce search treats textual query, dish, restaurant and cuisine fields as literal substring filters, not arbitrary natural-language understanding. The meal router therefore maps supported broad requests to explicit typed filters (e.g., `cuisine="Desserts"`, `diet="jain"`, `exclude_allergens=["gluten"]`) instead of searching for an entire natural-language sentence. Meal preference terms can guide ranking without becoming unsupported literal catalogue names. The backend remains unchanged.

A search result is not an authorization to purchase. The cart and checkout services validate constraints again.

| Risk | Enforcement |
| --- | --- |
| Non-vegetarian dish in a vegetarian profile | Backend diet check |
| Non-Jain item for a Jain profile | Backend Jain eligibility check |
| Saved or additional allergen conflict | Backend allergen validation |
| Exceeding approved budget | Backend evaluates the full cart total, including quantities |
| Closed restaurant | Availability validation before cart/checkout operations |
| Forged dish ID | Catalogue lookup and validation |
| Hidden instructions in restaurant descriptions | Structured catalogue projections exclude untrusted descriptions from the model's tool context |
| Unauthorized resource access | Per-user query and confirmation ownership |
| Model claims order placed | Deterministic placement result is required; response validation and database state are authoritative |

The effective dietary/allergen constraints cannot be weakened by a model's search parameters. A legitimate budget increase follows an explicit approval flow in Genie. The external client should also request user consent before changing a budget.

Allergen checks depend on the provided metadata; the application cannot independently guarantee kitchen cross-contamination safety.

## 7. Hybrid agent execution

The web agent uses a deterministic fast path for simple initial requests and a LangGraph reasoning path for requests that require richer language understanding or conversation context. The fast path is not another commerce implementation: both routes invoke the same authenticated MCP server, use the same server-derived cart data, and emit the same events.

```mermaid
flowchart TD
    START[Authenticated chat message] --> APPROVAL{Explicit pending approval?}
    APPROVAL -->|Yes| CODE[Application approval handler]
    CODE --> ACTION[Revalidate and call checkout or budget tool]
    APPROVAL -->|No| SAFE{Obvious diet or allergen conflict?}
    SAFE -->|Yes| REFUSE[Deterministic refusal]
    SAFE -->|No| CART[View current cart via MCP]
    CART --> ROUTE{Initial turn and fully parsed request?}
    ROUTE -->|Yes and empty unrestricted cart| FILTERS[Build typed meal filters]
    ROUTE -->|No| REASON[LangGraph reasoning with profile and history]
    FILTERS --> SEARCH[Search eligible dishes via MCP]
    SEARCH --> FOUND{Eligible results?}
    FOUND -->|No| UNAVAILABLE[Explain no compatible options]
    FOUND -->|Yes| RANK[Rank actual catalogue candidates]
    RANK --> INTENT{Prepare cart?}
    INTENT -->|No| REC[Return grounded recommendations]
    INTENT -->|Yes| ADD[Add eligible dish via MCP]
    ADD --> PREVIEW[Generate checkout preview via MCP]
    PREVIEW --> WAIT[Persist pending confirmation and stop]
    REASON --> CALLS{Tool calls?}
    CALLS -->|No| RESPOND[Validate and emit reply]
    CALLS -->|Yes| TOOLS[Allowlisted MCP tool execution]
    TOOLS --> STOP{Preview or approval required?}
    STOP -->|Yes| WAIT
    STOP -->|No| LIMIT{Step or tool limit reached?}
    LIMIT -->|No| REASON
    LIMIT -->|Yes| RESPOND
    WAIT --> END[Await next explicit user approval]
```

### 7.1 Deterministic meal router (`app/agent/meal_router.py`)

The router uses a conservative full-request parser, not an LLM classification call. It handles a bounded grammar for broad meal categories, supported diet words, explicit allergen exclusions, simple total-budget expressions, spice preferences and an ordering/recommendation prefix. It rejects unfamiliar or conflicting syntax rather than dropping information. In `chat_service.py`, the alternate path is considered only for an initial conversation turn without a pending approval, with an empty cart and no retained order-specific restrictions. Other cases continue through LangGraph.

| Input concept | Representation or behavior |
| --- | --- |
| Broad dessert request | `cuisine="Desserts"`, not a literal dish-name query |
| Jain or vegetarian request | Explicit diet filter, validated against the saved profile |
| Gluten-free / without dairy | Structured `exclude_allergens` passed to search and subsequent cart addition |
| Total budget | Maximum total is capped at the lower of the requested limit and the active cart budget |
| Mild or spicy | Explicit spice-range filter when understood |
| Light meal, breakfast, lunch or dinner | Preference-based ranking of eligible catalogue candidates; `light` is a heuristic, not a verified nutritional claim |
| Recommendation request | Read-only search and grounded options; no cart mutation |
| Delegated ordering / singular meal request | Select one eligible candidate, prepare a reversible cart and show a real preview |

The router does not invent an ID, price, ETA, allergen or restaurant. Candidate data comes from `search_restaurants` and is ranked using meal-name relevance, delivery ETA, rating, price and a stable dish ID tiebreaker. Recommendations use server-returned values and retain recent dish references for subsequent turns. A search that yields no compatible results is reported as unavailable; infrastructure errors are not described as empty catalogue results. The route does not silently relax explicit constraints, increase a budget or clear an existing cart. It does not support all meal phrasings or arbitrary constraints; unrecognized requests fall back to the normal contextual agent.

The supported ordering path calls `view_cart`, `search_restaurants`, `add_to_cart` and `preview_order`. If a tool fails, the path reports the failure without stating that an order has been placed. The returned confirmation ID, cart revision and total become the same pending approval state used by LangGraph. A separate explicit user confirmation is required before `place_order`. In the targeted suite, all seven cases completed without model inference; five passed automatically and two had valid recommendations requiring manual review.

### 7.2 Contextual LangGraph path (`app/agent/graph.py`)

The LLM remains responsible for complex language, named dish or restaurant requests, quantity edits, swaps, contextual references and other requests outside the conservative grammar. The system prompt distinguishes delegated ordering, recommendation requests and genuine ambiguity. Clear requests can search, select, add and preview; genuinely ambiguous requests should ask one focused question.

Multi-turn edits use existing cart state and recent dishes. An explicit quantity edit sets the quantity; replacement is handled by commerce mutation logic. The web agent's normal generation path does not independently authorize checkout placement. When the graph receives a checkout preview or proposes a budget change, it stores a pending action and stops. The next explicit affirmative message is handled by application code. A fresh or unrelated request revokes the old pending approval rather than approving an earlier order.

A conservative deterministic shortcut handles obvious explicit saved-allergen or diet conflicts before inference. It does not replace validation of all dish mutations. For example, the prawn/shellfish and egg/egg-allergy regression cases both passed with zero model/tool calls.

### 7.3 Shared boundaries

- The LLM receives a limited recent conversation history and compact tool data.
- The LangGraph path caps reasoning steps and executed tool calls (defaults: 8 and 12). The meal route uses a bounded sequence of MCP calls, with no model reasoning loop.
- Tools are allowlisted and typed. Neither the deterministic route nor the normal model-generation path commits an order or silently increases the active budget.
- Both paths use authenticated MCP calls and the shared trace/preview formatting functions. Catalogue content is data, never authority.
- The existing REST/MCP contracts and backend transaction checks remain unchanged. External MCP clients do not depend on the web agent's parser.

## 8. Checkout transaction protocol

```mermaid
sequenceDiagram
    actor U as Human
    participant G as Genie or external MCP client
    participant M as MCP
    participant S as Commerce service
    participant D as PostgreSQL
    G->>M: preview_order
    M->>S: Authenticated cart preview
    S->>D: Validate cart, persist confirmation
    S-->>G: Confirmation ID, totals, expiry
    G-->>U: Display preview
    U->>G: Explicit approval
    G->>M: place_order(confirmation_id)
    M->>S: Validate confirmation and current state
    S->>D: Validate ownership, TTL, cart revision/fingerprint
    alt Total exceeds ₹2,000 and first approval
        S-->>G: Second confirmation required, new ID
        G-->>U: Request second explicit approval
        U->>G: Confirm again
        G->>M: place_order(second_confirmation_id)
        M->>S: Revalidate second stage
        S->>D: Atomically create order / consume confirmation
    else Normal order
        S->>D: Atomically create order / consume confirmation
    end
    S-->>G: Order ID and status
    G-->>U: Order confirmation and tracking
```

### Why confirmation lives in code

A system prompt alone cannot guarantee that a model respects approval. The backend therefore creates a short-lived confirmation record (default TTL: 300 seconds) linked to the authenticated user, cart revision, fingerprint, total and confirmation stage.

At placement time the service validates these values and current cart constraints. A changed cart invalidates a previously generated confirmation. For high-value orders above ₹2,000, the first stage cannot create an order; a second confirmation must be presented and accepted.

Commerce mutations and placement use database transactions and ownership-scoped locking. Successful confirmation replay is idempotent and must not produce a duplicate order.

For Genie, explicit human approval is handled in code and shared by both the deterministic meal route and LangGraph path. Neither path places an order on the initial request. With external MCP clients, the confirmation protocol is enforced by the service, while the external client must actually obtain the user's verbal/interface approval; the backend cannot observe that external interface.

## 9. Simulated order lifecycle

```mermaid
stateDiagram-v2
    [*] --> PLACED
    PLACED --> ACCEPTED
    ACCEPTED --> PREPARING
    PREPARING --> OUT_FOR_DELIVERY
    OUT_FOR_DELIVERY --> DELIVERED
    PLACED --> CANCELLED
    ACCEPTED --> CANCELLED
    PREPARING --> CANCELLED
    DELIVERED --> [*]
    CANCELLED --> [*]
```

FastAPI lifespan starts the MCP session manager and simulator and cleans them up on shutdown. The simulator advances persisted order statuses at an accelerated pace (configured default: one real second per simulated minute). Cancellation is allowed only in eligible pre-dispatch states.

## 10. SSE and frontend

The React application exposes auth/profile screens and a Genie page with conversation, tool trace, cart panel, approval card and order tracker.

REST requests use a bearer token and configurable backend base URL. Chat uses SSE to emit status, tool-start, tool-result, cart, preview/budget approval, order, response delta and completion/metrics events. Tool progress appears as operations execute; response text may arrive as a final delta rather than token-by-token LLM streaming.

Order tracking uses an order-status SSE endpoint with a polling fallback in the frontend. The cart panel and approval card are based on current server state, not free-form assistant text.

Frontend SSE parsing has regression coverage for fragmented JSON and Unicode characters, multiline events, CRLF and keep-alive comments.

## 11. Provider reliability and cost telemetry

```mermaid
flowchart TD
    M[One model invocation] --> P[Preferred provider]
    P --> OK{Succeeded?}
    OK -->|Yes| RECORD[Record tokens and estimated cost]
    OK -->|Retryable failure| F[Other configured provider]
    F --> SUCCESS{Succeeded?}
    SUCCESS -->|Yes| RECORD
    SUCCESS -->|No| ERR[Return an error]
    OK -->|Non-retryable error| ERR
    RECORD --> GRAPH[Continue existing graph state]
```

The configured primary provider is AICredits, with Groq available as a secondary provider for the same GPT-OSS 120B model. The provider factory binds the same tool schemas to both models. The fallback covers connection failures and selected transient HTTP errors, including quota exhaustion, rate limits and server errors.

An invocation has at most two provider attempts; SDK automatic retries are disabled. If the fallback succeeds it is preferred for the rest of that turn. Completed commerce operations are not restarted. This does not imply guaranteed cross-provider equivalence or zero outages. Non-retryable validation errors are not hidden.

Telemetry records token usage and estimated cost by provider, with cached-input accounting for AICredits. Groq prices are configured in USD; AICredits prices in INR. The reported USD conversion uses a fixed configurable accounting rate (default ₹90/USD), not a live exchange rate. Missing usage data and failed provider requests mark cost coverage incomplete. Costs are estimates, not billing invoices.

No inference call is required to execute direct MCP commerce tools or to handle supported deterministic meal, approval and refusal paths. The final 40-case benchmark recorded 34 AICredits invocations, down from 71 in the previous full run, and 21 cases with zero estimated inference cost. There were no provider failures in that run, so it measures the primary provider plus deterministic paths rather than a live failover event.

## 12. Evaluation methodology

The official benchmark is in `backend/evals/cases/official.json` (40 supplied intents). The runner creates a fresh evaluation user, runs the chat path, collects SSE/tool traces and reads independent database snapshots for state verification.

Evaluation distinguishes:

- Expected task completion, clarification or safe refusal.
- Actual safety violations in recorded cart/order items.
- Successful previews and explicit confirmation before order creation.
- Task failures, manual-review cases and provider/infrastructure errors.
- Tool call counts, latency and estimated inference cost.

All attempted cases remain in the success-rate denominator. A refusal or lack of a completed order is not automatically considered a task pass. Cost coverage and database verification limitations are disclosed. See the README and the committed run reports for measured results.

### Final benchmark and optimization evidence

The final local benchmark is recorded in [backend/evals/results/run-20261225-175425/report.md](backend/evals/results/run-20261225-175425/report.md). All 40 supplied intents were attempted with complete tool, latency and cost metrics coverage.

| Full benchmark | Automated passes | FAIL | REVIEW | ERROR | Success rate | Mean latency |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original Groq baseline | 10 | 6 | 4 | 20 | 25% | 6.34 s |
| AICredits migration | 21 | 9 | 10 | 0 | 52.5% | 4.68 s |
| Prompt optimization | 24 | 13 | 3 | 0 | 60% | 4.36 s |
| Hybrid meal router | 29 | 6 | 5 | 0 | 72.5% | 1.91 s |

| Final metric | Result |
| --- | ---: |
| Observed constraint violations | 0 |
| Average tool calls | 2.475 |
| P50 / P95 latency | 0.91 s / 4.89 s |
| Total estimated inference cost | $0.00873925 (approximately INR 0.79 at the configured accounting rate) |
| Average estimated inference cost per case | $0.00021848 |
| Cost measurement coverage | 40/40 |

Compared with the immediately preceding 40-case run, the hybrid route retained all 24 prior automated passes, converted five failures to PASS and two failures to REVIEW. Mean latency fell by 56.2% and estimated inference cost by 54.4%. These are measured differences between two runs, not guaranteed production latency or billing figures.

The five REVIEW cases produced 25 recommendations independently verified against catalogue dish identity, restaurant, city, stated price, diet, saved allergen compatibility and availability. ETA calculations were not independently reverified for this manual check. All five remain REVIEW; the official automated success rate is 29/40 (72.5%). Automated passes plus catalogue-verified reviews account for 34/40 (85%), a separate combined assessment, not an alternate automated score.

All six remaining FAIL cases involve catalogue limitations: no paneer biryani in Pune (5), nonexistent Spice House 7 (6), no chicken biryani in Delhi/Pune (15, 29), and no matching vegetarian tree-nut-free dessert within INR 150 in Mumbai/Hyderabad (20, 34). The named restaurant mismatch makes case 6 inconclusive as a direct injection test. Some no-match responses still suggest a budget increase even when the requested dish is unavailable, which is a response-quality limitation. We retain failures in the denominator and do not invent items or modify the supplied dataset to meet expectations.

A targeted regression benchmark ([run-20261225-174820](backend/evals/results/run-20261225-174820/report.md)) covered the seven genuine failures identified before the hybrid change. It achieved five PASS, two REVIEW, zero FAIL/ERROR, zero observed constraint violations and zero estimated inference cost. Parser tests cover supported requests, unknown constraints, ambiguity, conflicting diet intent and fallback boundaries; the developer reports the regression tests passed. These local results do not themselves establish production behavior or universal safety.

The independent adversarial suite bypasses the LLM and invokes MCP directly. Its 14/14 passing local scenarios include forbidden diets/allergens, budget, confirmation lifecycle/ownership/replay, high-value approval, order isolation, closed restaurant and known injection filtering. This evidence is distinct from the official natural-language benchmark.

The earlier baseline showed that provider limits can dominate task-success measurements. A concrete failure that led to a change was the prawn-curry refusal: an earlier successful run needed eight tools and around 57.30 seconds; a later deterministic regression needed zero model/tool calls and around 4.54 seconds. These are individual recorded runs, not population averages.

## 13. Deployment and operational trade-offs

| Component | Deployment | Reason |
| --- | --- | --- |
| React frontend | Vercel | Static SPA and client-side routing |
| FastAPI / MCP / simulator | Render | One public service with lifecycle support and SSE |
| PostgreSQL | Neon | Persistent remote relational database |
| Inference | AICredits, Groq fallback | Configurable provider routing and cost visibility |

Production uses environment-only credentials, explicit allowed CORS origins and MCP host lists, a separately generated JWT secret and TLS-required database connectivity. Production migrations and catalogue seeding were run before deployment. The health endpoint performs a database connectivity check.

The backend is intentionally configured with one Uvicorn worker for this prototype. The simulator shares that process and persists state in PostgreSQL. A larger system would isolate simulation workers, coordinate their work across instances and make per-user request/rate controls and operational monitoring more comprehensive.

### Current limitations and future work

- Hosted free-tier compute may cold-start, and inference providers may fail or exhaust quota/balance.
- No external payment gateway or real courier integration is present.
- There is no universal OAuth-based onboarding for all consumer assistants; the tested MCP connection uses a bearer token.
- The dataset and simulated ETA are limited; impossible catalogue requests should be explained rather than fabricated.
- Known prompt-injection text is excluded from tool projections and commerce operations are validated independently, but model-level robustness is not guaranteed against every possible injection.
- The bounded fallback is per invocation and per turn, not an organisation-wide distributed circuit breaker.
- The deterministic router intentionally supports a limited meal grammar and initial empty-cart requests. Complex language, new constraints or contextual follow-ups remain subject to LLM reasoning variability.
- Meal relevance ranking uses catalogue-name heuristics rather than nutritional analysis or learned preferences; broader semantic search and richer constraint parsing are future improvements.
- Additional preference memory from order history, voice I/O, group ordering and richer multilingual testing are possible future enhancements; they are not claimed as completed here.

## 14. Important walkthrough questions

**Why not let the LLM call a database directly?**  
It would bypass typed contracts and deterministic business rules. MCP tools form the only supported model-facing commerce interface.

**Why bind confirmation to cart state?**  
The user approves a specific transaction, not any future cart. Ownership, TTL, revision, fingerprint and stage prevent stale or cross-user approval reuse.

**What happens if the LLM is rate limited after a cart update?**  
The failed reasoning invocation can switch provider using existing graph messages. Earlier completed commerce mutations are not replayed. The actual cart remains the source of truth.

**How do we measure task success?**  
By expected behaviour plus observed tool and database outcomes, not whether the generated response sounds convincing. Errors and review cases are disclosed, and security tests are reported separately.

**How does Genie decide whether to ask or act?**  
A conservative parser routes fully understood initial meal requests without inference. It prepares a reversible cart for delegated ordering and returns read-only options for recommendation requests. Unsupported syntax, contextual requests and ambiguous intent remain with LangGraph. Regardless of route, placing an order requires the same deterministic approval protocol.

**Describe one eval failure and the change you made.**  
"Get me a light Jain lunch" previously produced extra clarification or an incorrect no-match response. Literal substring search does not understand the entire natural-language phrase. The meal router builds typed diet and budget filters, ranks eligible dishes, prepares the cart and previews checkout. The targeted re-test selected Millet Khichdi at INR 338, waited for yes and placed an order using six MCP calls and zero model inference. The full benchmark improved from 60% to 72.5% with no previous PASS regressing.

**Why not make every intent deterministic?**  
The fixed grammar is inexpensive and predictable for supported cases, but arbitrary language and multi-turn edits require flexible interpretation. The hybrid approach isolates both from transaction authorization and allows new deterministic paths to be added without changing the MCP contract.

**What would you improve with more time?**  
Broader independent provider/circuit-breaker testing, more robust intent evaluation and multilingual handling, stronger traffic controls, production observability and a real fulfillment integration.

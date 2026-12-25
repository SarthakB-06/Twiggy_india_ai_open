# Twiggy Genie — Architecture

## 1. Design goals

Twiggy Genie is a simulated food commerce backend exposed through authenticated MCP and a natural-language ordering web application. Its central design choice is to separate probabilistic inference from deterministic transaction enforcement.

- The LLM interprets intent, chooses tools and explains results.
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
        AG[Genie agent / LangGraph]
        MCP[MCP Streamable HTTP /mcp]
        AUTH[Bearer validation]
        SVC[Commerce services]
        SAFE[Guardrails and checkout validation]
        SIM[Order status simulator]
        API --> AG
        AG -->|Loopback MCP client| MCP
        MCP --> AUTH
        AUTH --> SVC
        API --> SVC
        SVC --> SAFE
    end
    AG -->|Primary| AIC[AICredits GPT-OSS 120B]
    AG -.->|Retryable failure| GR[Groq GPT-OSS 120B]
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
| `app/agent/graph.py` | Reasoning/tool graph, compact tool results, approval proposals, traces |
| `app/agent/chat_service.py` | Conversation persistence, explicit approval handling and turn orchestration |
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

## 7. LangGraph agent execution

```mermaid
flowchart TD
    START[Authenticated chat message] --> APPROVAL{Pending explicit approval?}
    APPROVAL -->|Yes| CODE[Deterministic approval handler]
    CODE --> ACTION[Revalidate and call checkout / budget tool]
    APPROVAL -->|No| SAFE{Obvious saved allergen conflict?}
    SAFE -->|Yes| REFUSE[Deterministic refusal]
    SAFE -->|No| REASON[Reason using profile and bounded history]
    REASON --> ROUTE{Tool calls?}
    ROUTE -->|No| RESPOND[Validate and emit reply]
    ROUTE -->|Yes| TOOLS[Allowlisted MCP tool execution]
    TOOLS --> STOP{Preview or approval required?}
    STOP -->|Yes| WAIT[Persist pending state and end turn]
    STOP -->|No| LIMIT{Step or tool limit reached?}
    LIMIT -->|No| REASON
    LIMIT -->|Yes| RESPOND
    WAIT --> END[Await next user message]
```

### Ask versus act

The system prompt distinguishes a clear delegated ordering request from a recommendation request or genuinely ambiguous intent. Clear requests can search, select a compatible dish, add it and generate a preview. Recommendation-only requests can return options; ambiguous requests ask one focused question.

Multi-turn edits use existing cart state and recent dishes. An explicit quantity edit sets the quantity; replacement is handled by commerce mutation logic. The web agent's normal generation path does not independently authorize checkout placement.

When the graph receives a checkout preview or proposed budget change, it stores a pending action and stops. The next explicit affirmative message is handled by application code. A fresh or unrelated request must not be mistaken for approval of an earlier order.

A conservative deterministic shortcut handles obvious explicit saved-allergen conflicts before inference. It does not replace validation of all dish mutations. For example, the prawn/shellfish and egg/egg-allergy regression cases both passed with zero model/tool calls.

### Boundaries

- The LLM receives a limited recent conversation history and compact tool data.
- The graph caps reasoning steps and executed tool calls (defaults: 8 and 12).
- Tools are allowlisted and typed. The model cannot directly commit a budget increase through the normal agent tool path.
- User-facing replies and tool traces are separate events; catalogue content is data, never authority.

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

For Genie, explicit human approval is handled in code. With external MCP clients, the confirmation protocol is enforced by the service, while the external client must actually obtain the user's verbal/interface approval; the backend cannot observe that external interface.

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

The deployed primary provider is AICredits, with Groq available as a secondary provider for the same GPT-OSS 120B model. The provider factory binds the same tool schemas to both models. The fallback covers connection failures and selected transient HTTP errors, including quota exhaustion, rate limits and server errors.

An invocation has at most two provider attempts; SDK automatic retries are disabled. If the fallback succeeds it is preferred for the rest of that turn. Completed commerce operations are not restarted. This does not imply guaranteed cross-provider equivalence or zero outages. Non-retryable validation errors are not hidden.

Telemetry records token usage and estimated cost by provider, with cached-input accounting for AICredits. Groq prices are configured in USD; AICredits prices in INR. The reported USD conversion uses a fixed configurable accounting rate (default ₹90/USD), not a live exchange rate. Missing usage data and failed provider requests mark cost coverage incomplete. Costs are estimates, not billing invoices.

No inference call is required to execute direct MCP commerce tools or to handle supported deterministic approval/refusal paths.

## 12. Evaluation methodology

The official benchmark is in `backend/evals/cases/official.json` (40 supplied intents). The runner creates a fresh evaluation user, runs the chat path, collects SSE/tool traces and reads independent database snapshots for state verification.

Evaluation distinguishes:

- Expected task completion, clarification or safe refusal.
- Actual safety violations in recorded cart/order items.
- Successful previews and explicit confirmation before order creation.
- Task failures, manual-review cases and provider/infrastructure errors.
- Tool call counts, latency and estimated inference cost.

All attempted cases remain in the success-rate denominator. A refusal or lack of a completed order is not automatically considered a task pass. Cost coverage and database verification limitations are disclosed. See the README and the committed run reports for measured results.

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

**What would you improve with more time?**  
Broader independent provider/circuit-breaker testing, more robust intent evaluation and multilingual handling, stronger traffic controls, production observability and a real fulfillment integration.

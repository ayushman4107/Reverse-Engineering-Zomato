# How one order moves through Tiffin Lane

The design is a modular Python service with three authenticated web origins. Two background workers maintain preparation forecasts. The Android apps share the same interfaces and business rules as the browsers. Follow [the walkthrough](Testing.md) to see the transitions.

## 1. System boundary

![Tiffin Lane application and storage architecture](images/architecture.png)

[Dispatch experiment and worked example](../benchmarks/Dispatch.md)

```mermaid
flowchart LR
  C[Customer 8711] --> S[Role-bound HTTP handlers]
  K[Kitchen 8712] --> S
  R[Rider 8713] --> S
  S --> P[(PostgreSQL 16)]
  S --> M[(Redis 7)]
  W[Two prep workers] <--> P
  P --> Q[Refresh relay]
  Q --> S
```

Start at [service.py](../backend/service.py) and [compose.yaml](../infrastructure/compose.yaml). Local Docker volumes preserve the shop and account data. Use fictional identities. A device sees only its own port over USB. The backend checks role and ownership on requests.

## 2. Request boundaries

```mermaid
flowchart TD
  Session[Session and role] --> Buyer[Customer view]
  Session --> Staff[Restaurant view]
  Session --> Courier[Partner view]
  Buyer --> Basket[Cart revision and quote]
  Staff --> Ticket[Kitchen ticket revision]
  Courier --> Job[Assignment generation]
  Basket --> Store[Shared transaction adapter]
  Ticket --> Store
  Job --> Store
```

[Accounts](../backend/auth/accounts.py) bind a request to an identity. [Portals](../backend/api/portals.py) construct role-specific views. A cart revision protects an edit. A ticket revision protects a transition. A generation invalidates old rider actions even if the same partner returns.

## 3. Persistent relationships

```mermaid
erDiagram
  OUTLETS ||--o{ DISHES : offers
  CARTS ||--o{ CART_ITEMS : contains
  QUOTES ||--o| SALES : authorizes
  QUOTES ||--o| DESTINATIONS : locates
  SALES ||--o{ SALE_LINES : records
  SALES ||--o{ LEDGER : settles
  SALES ||--o{ TASKS : schedules
  SALES ||--o| ORDERS : activates
  ORDERS ||--o{ ARRIVALS : records
  ORDERS ||--o| PREP_TIMES : measures
  ORDERS ||--o| DELIVERY_LOG : completes
```

This is a selected logical view. [Commerce schema](../database/postgres/commerce.sql), [preparation triggers](../database/postgres/prep.sql) and [completion log](../database/postgres/operations.sql) define the physical model. A sale can exist before successful capture. A receipt records the purchased options and price even if the menu changes later.

## 4. Ticket lifecycle

```mermaid
stateDiagram-v2
  [*] --> placed : captured
  placed --> refused : kitchen declines
  placed --> cancelled
  placed --> cooking : accepts
  cooking --> cancelled
  cooking --> ready
  ready --> cancelled
  ready --> en_route : assigned rider arrived and collected
  en_route --> delivered
```

[Transition guards](../backend/orders/orders.py) reject stale decisions. Assignment is separate from cooking. A ready meal can wait for a replacement rider. Cancelling after cooking starts refunds the simulated payment but consumes the portion.

## 5. Checkout sequence

```mermaid
sequenceDiagram
  participant C as Customer
  participant A as API
  participant P as PostgreSQL
  participant K as Kitchen
  participant R as Rider
  C->>A: Review basket revision
  A-->>C: Priced quote
  C->>A: Confirm quote
  A->>P: Recheck owner, offer and stock
  A->>P: Record sale and settle simulated capture
  P-->>A: Committed ticket and pending refresh
  A-->>K: Change hint
  K->>A: Read queue and accept
  A->>P: Match eligible partner if available
  A-->>R: Change hint
  R->>A: Read assigned work
```

The buyer and restaurant read the same ticket. Refresh timing depends on delivery of the change hint. A device can reconnect and read the committed state. There is no guarantee that screens repaint in the same millisecond.

## 6. Events and recovery

```mermaid
flowchart LR
  A[Write transaction] --> B[Order change]
  A --> C[Refresh queue record]
  C --> D[Relay]
  D --> E[Authenticated event stream]
  E --> F[Read current role view]
  D --> G[Retry pending records]
  G --> D
```

The [relay](../backend/events/relay.py) sends invalidations. The [browser](../apps/shared/stream.js) also checks for changes after interruptions. Redelivery can cause an extra read. It must never execute checkout a second time.

## 7. Caching

```mermaid
flowchart LR
  Q[Eligible kitchens] --> V[Read menu versions]
  V --> H{Versioned cache hit}
  H -->|yes| View[Display menu]
  H -->|no or offline| DB[(Read dishes)]
  DB --> View
  View --> Buy[Validate against PostgreSQL]
```

[Redis](../backend/storage/menus_cache.py) accelerates menu reads. Stock validation stays in the purchase path. This is why simultaneous buyers can see a dish that sells out before confirmation.

## 8. Recommendations

```mermaid
flowchart LR
  A[Eligible menus] --> B[Ingredient overlap]
  C[Last ten receipts] --> D[Repeat and rating weights]
  E[512 recent deliveries] --> F[Distinct peer support]
  B --> G[Hybrid ordering]
  D --> G
  F --> G
  G --> H[Temporary visit bonuses and filters]
```

See the [scoring rules and comparison](../benchmarks/Study.md). Only the customer's own page holds the temporary interaction flags. In a small market a popularity threshold can leave the nearest kitchen first.

## 9. Assignment

```mermaid
flowchart LR
  Q[Oldest waiting tickets] --> P[Pair costs]
  S[Free active riders] --> P
  T[Road time and prep slack] --> P
  P --> M[Minimum cost matching]
  M --> A[Save assignment generation]
```

The [transaction](../backend/dispatch/dispatch.py) serializes matching. The [solver](../backend/dispatch/allocation.py) chooses distinct partners for a batch. The demo has two partners. It does not hold a ticket waiting for a larger batch. With no recent locations, the longest idle partner is chosen first.

## 10. Location and time

```mermaid
flowchart TD
  A[Foreground location] --> B{Recent valid fix}
  B -->|yes| C[Estimate time to pickup]
  C --> D[Longer of prep and approach]
  D --> E[Add handoff and delivery]
  B -->|after pickup with order scope| F[Customer tracking map]
  B -->|expired| G[Withdraw location]
```

[Tracking](../backend/tracking/tracking.py) checks order and location scope. Before pickup the customer can receive a time window without rider coordinates. The [road model](../backend/tracking/roads.py) uses a limited [OpenStreetMap extract](../apps/customer/map/Attribution.md). It has no live traffic information.

## 11. Recovery decisions

```mermaid
flowchart LR
  A[Uncertain checkout] --> B[Resolve original quote]
  B --> C[Existing receipt]
  B --> D[Withdraw unused offer]
  E[Partner released before pickup] --> F[Invalidate arrival]
  F --> G[Match again]
  H[Lost contact after pickup] --> I[Flag connection loss]
```

A rider who already holds a meal cannot safely be replaced by updating a row. The interface flags lost contact. Physical recovery would need an operator.

## 12. Scaling boundary

```mermaid
flowchart LR
  Buyers --> Proxy[Optional local proxy]
  Proxy --> Primary[Primary app]
  Proxy --> Reader[Second buyer node]
  Primary --> PG[(Shared PostgreSQL)]
  Reader --> PG
  Primary --> Cache[(Redis)]
  Reader --> Cache
  Staff --> Primary
```

The [optional lab](../infrastructure/lab.yaml) separates the customer traffic experiment from staff handling. Local position memory, a database lock around matching, one database and a small fixed catalogue remain scaling constraints. The 64-buyer exercise is a correctness test on one machine. It does not establish production capacity.

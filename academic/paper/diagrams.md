# Trading system diagrams

## Order lifecycle

```mermaid
stateDiagram-v2
    [*] --> Submitted
    Submitted --> Rejected: Pre-trade risk rejection
    Submitted --> Accepted: Pre-trade risk approval
    Accepted --> PartiallyFilled: Eligible fill leaves a remainder
    Accepted --> Filled: Eligible fill completes the order
    Accepted --> Rejected: Fill-time risk rejection
    Accepted --> Cancelled: Manual cancellation or kill switch
    Accepted --> Expired: Day order reaches its eligible bar
    PartiallyFilled --> PartiallyFilled: Fill leaves a remainder
    PartiallyFilled --> Filled: Final fill
    PartiallyFilled --> Cancelled: Manual cancellation or renewed risk failure
    PartiallyFilled --> Expired: Day order remainder expires
    Filled --> [*]
    Rejected --> [*]
    Cancelled --> [*]
    Expired --> [*]
```

Submission is an audit event. A validated request persists with an accepted or rejected status. A triggered stop can remain active. A day order can expire with a filled quantity.

## Risk decisions and execution

```mermaid
flowchart TD
    A[Validate order terms] --> B[Read current marks and risk policy]
    B --> C{Acceptance checks pass}
    C -->|Yes| D[Accept and reserve resources]
    C -->|No| E[Write rejection event]
    D --> F[Process next eligible bar]
    F --> G{Price and liquidity permit a fill}
    G -->|No| H[Keep active or expire day order]
    G -->|Yes| I{Fill-time risk checks pass}
    I -->|No| J[Reject or cancel remainder]
    I -->|Yes| K[Commit fill, ledger, position and audit event]
    K --> L[Mark equity and evaluate drawdown]
    L --> M{Kill threshold reached}
    M -->|Yes| N[Halt new orders and cancel active orders]
    M -->|No| O[Advance the replay]
```

Pre-trade checks examine instrument marks, liquidity-related order terms, holdings and reserved resources as applicable. A gap can move a proposed fill outside an accepted policy boundary. Fill and accounting writes share a SQLite transaction.

## SQLite trading book

```mermaid
erDiagram
    BARS ||--o| MARKS : references
    MARKS ||--o| POSITIONS : prices
    BARS ||--o{ FILLS : timestamps
    ORDERS ||--o{ FILLS : receives
    ORDERS o|--o{ EVENTS : records
    FILLS o|--|| CASH_LEDGER : posts

    BOOK {
        int id PK
        int cash_paise
        int peak_equity_paise
        int realized_pnl_paise
        bool kill_switch
    }
    BARS {
        string symbol PK
        datetime timestamp PK
        int close_paise
        int volume
    }
    MARKS {
        string symbol PK
        datetime timestamp FK
        int price_paise
    }
    POSITIONS {
        string symbol PK
        int quantity
        int cost_paise
    }
    ORDERS {
        int id PK
        string client_order_id UK
        string status
        int quantity
        int filled_quantity
    }
    FILLS {
        int id PK
        int order_id FK
        string symbol FK
        datetime timestamp FK
        int quantity
        int price_paise
        int fee_paise
    }
    CASH_LEDGER {
        int id PK
        int fill_id FK
        int amount_paise
        int balance_paise
    }
    EVENTS {
        int id PK
        int order_id FK
        string kind
        string detail
    }
```

The book stores one account and its default policies in the local database. Each processed bar uses a unique symbol and timestamp pair. Each fill has a unique order and bar timestamp. The opening-capital ledger row has no fill identifier.

See [system architecture](../../docs/02-system-architecture/contracts.md), [trading implementation](../../packages/quant/trading.py), and [database migration](../../apps/api/migrations/001_trading.sql).

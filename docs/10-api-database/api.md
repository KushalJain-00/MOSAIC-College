# API and storage

The running app serves the generated OpenAPI contract at /openapi.json. All data and state-changing actions are local. The host allowlist and origin checks protect the loopback service in a browser. Use one worker and an isolated runtime directory per instance.

| Workflow | HTTP interface |
| --- | --- |
| Dataset provenance | GET /api/datasets |
| Open or restore a replay | POST /api/sessions, GET /api/sessions, GET /api/sessions/{id} |
| Start, pause or single-step | POST /api/sessions/{id}/replay |
| Set causal strategy | POST /api/sessions/{id}/strategy |
| Submit or cancel orders | POST /api/sessions/{id}/orders, POST /api/sessions/{id}/orders/{order_id}/cancel |
| Risk and audit | POST /api/sessions/{id}/kill-switch, GET /api/sessions/{id}/stress, GET /api/sessions/{id}/ledger |
| Explore observable bars | GET /api/sessions/{id}/indicators |
| Run research | POST /api/backtests, POST /api/labs/options, POST /api/labs/monte-carlo, POST /api/labs/portfolio, POST /api/labs/ml/{dataset_id} |
| Export run | GET /api/runs/{id} |

Monetary accounting fields ending in _paise use integers. OHLC values and inbound limit or stop prices are decimal INR. Risk and execution fields ending in _bps are basis points. The stress endpoint takes percentage points, so −15 means a 15% price decline. Each accepted order is eligible beginning at the next replay bar. A submitted order can return an audited rejection with HTTP 201. Invalid inputs return a validation error.

The catalog database holds dataset provenance, session history, current strategy settings and recorded research results. Each replay session owns a trading database with ordered bars, marks, order state, events, fills, positions and cash ledger. Journal entries and the effective market and fill changes are committed transactionally. Recovery uses the last committed trading mark. [Architecture contracts](../02-system-architecture/contracts.md) and [schema diagram](../../academic/paper/diagrams.md)

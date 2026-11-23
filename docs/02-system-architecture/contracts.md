# System contracts

MOSAIC College is a modular monolith. The React desk consumes same-origin FastAPI JSON. The market-data module validates immutable datasets. The replay controller reveals a chronological prefix and advances a simulated trading book once per bar. The statistical and pricing labs receive explicit inputs and return versionable results.

```mermaid
flowchart LR
    files[CSV or seeded generator] --> dataset[Validated dataset and content hash]
    dataset --> clock[Replay controller]
    dataset --> research[Research and backtest]
    browser[React desk] --> api[FastAPI]
    api --> clock
    api --> research
    api --> labs[Quantitative models]
    api --> risk[Pre-trade risk]
    clock --> execution[Next-bar execution]
    risk --> execution
    execution --> check[Fill-time risk]
    check --> db[(SQLite ledger and order events)]
    db --> api
```

- Market data consists of timezone-aware daily OHLCV, positive INR prices, whole-share volume, increasing timestamps and versioned provenance.
- Trading is long-only with integer paise in SQLite. An order is eligible starting at the first bar after the observed decision. It passes risk at submission and before each fill. The ledger and audit are written in the fill transaction.
- A replay session pins a dataset hash. A reopened session reconstructs its cursor from the last committed bar and starts paused. A fresh session preserves the previous ledger.
- The research API exposes aligned chronological strategy and benchmark curves. Undefined statistics use JSON null. Exploratory runs expose the evidence type and configuration.
- Equity equals cash plus marked positions. Reservations protect against spending cash on concurrent pending orders. Every effective fill, rejection, cancellation and kill-switch action is auditable.

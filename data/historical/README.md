# Local historical datasets

This directory holds separately authorized daily Indian equity data for offline replay and evaluation. No historical observations are bundled. Git ignores local data files and provenance records here.

1. Obtain a licensed export with permission for local storage, coursework and the intended simulated replay or backtest. Check whether the permission also allows showing charts or derived results in the college submission.
2. Record the original provider and export URL, exchange, currency, ticker and share series, retrieval date, covered sessions, adjustment policy and terms of use. Preserve the original files locally.
3. Normalize the daily candles and write a local manifest. Supply that manifest through `MOSAIC_HISTORICAL_MANIFEST` when starting the API. The historical backtest protocol documents both the normalization command and the evidence to retain. [Historical evaluation protocol](../../docs/07-strategy-backtesting/historical-protocol.md)

The canonical CSV header is `timestamp,open,high,low,close,volume`. Each row contains an ISO 8601 timestamp with explicit offset for bar availability, four positive INR prices and integer traded-share volume. Use one candle per Asia/Kolkata session in increasing date order. Use provider publication timestamps where supplied. If the source gives dates only, record how the availability cut-off was chosen.

An example manifest shape for a separately authorized source follows. Substitute actual provenance and terms before use.

```json
[
  {
    "path": "equity.csv",
    "symbol": "TICKER",
    "provider": "Provider named on the export",
    "exchange": "NSE or BSE",
    "url": "https://provider.example/documented-export",
    "adjustment": "Document the actual treatment of splits, dividends and symbol changes",
    "rights": "Record the actual grant and permitted uses",
    "version": "Dataset release identifier"
  }
]
```

# Developer guide

Start with the [README](../../README.md) and [domain contracts](../02-system-architecture/contracts.md).

- `packages/quant/market_data.py` normalizes daily OHLCV, hashes candles, and supplies seeded markets. `research.py` computes causal signals, chronological splits, indicators and performance statistics.
- `packages/quant/trading.py` applies order transitions, reservations, risk limits, fills, accounting and audit events in SQLite. The trading migration defines the shared schema for replay and backtest books.
- `packages/quant/backtest.py` evaluates the frozen strategy and a constrained buy-and-hold benchmark through the same order and risk code. `labs.py` contains pricing, allocation, simulation, inference and ML experiments.
- `apps/api/service.py` coordinates datasets, replay and a SQLite catalog of session and run records. `apps/api/main.py` exposes the application and serves the bundled React files.
- `apps/web/src/` contains the API contract, routes, workspaces, chart views and theme tokens. State-changing requests use the same origin as the API.

Run tests from the project root with `python -m pytest -q`. `npm --prefix apps/web run typecheck` validates TypeScript. The CI workflow runs both suites and builds the client. Test harnesses and the demo use distinct SQLite directories. Use `MOSAIC_DB_DIR` when running a second local instance. Restore a production-size dataset and its JSON manifest together so existing sessions can resolve their pinned source version.

A trading book is single-currency, long-only, daily OHLCV and integer-share. It uses market/limit/stop/stop-limit approximations under explicit cost and liquidity constraints. A sequence of intraday trades cannot be reconstructed from one bar. The app stores a replay's most recent committed mark and rolls the session forward one bar at a time. The server starts paused after restart. A signal evaluation performed after a committed bar can be interrupted before its order is recorded. Treat resumed sessions with known outages as operational experiments and retain their event trail.

Research reports disclose segmentation, benchmark and execution assumptions. The interactive labs generate model results under specified inputs. Live trading performance and financial suitability are outside the scope of the prototype.

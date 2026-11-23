# Independent browser and execution verification

Run on 24 November 2026 against the local MOSAIC College build. Browser checks used agent-browser 0.41.2 with Chrome for Testing 157 and a private replay database at `data/runtime/browser-qa`. The recorded sessions and screenshots use generated market data. The run validates application behavior and accounting on the specified fixtures.

## Setup

Run `npm --prefix apps/web run build`, then `MOSAIC_DB_DIR=data/runtime/browser-qa python -m uvicorn apps.api.main:app --host 127.0.0.1 --port 8765`. Use a dedicated agent-browser session and begin at `http://127.0.0.1:8765` with a fresh database to reproduce the initial order IDs. Wait for a workspace's data-dependent controls before interacting.

## Observed workflows

| Workflow | Browser observations | Evidence |
| --- | --- | --- |
| Command Center | Fresh seed-based MOS-50 session opened paused at bar 64, with ₹1 crore in simulated cash. | [Desktop Command Center](../../artifacts/screenshots/browser-qa/desktop-command.png) |
| Trading and replay | A 25-share market buy appeared as accepted. A single bar step filled the order at ₹113.36 with a ₹1.50 fee and displayed 25 shares in Positions. Replay start advanced the cursor from 65 to 66. It remained at 66 for an additional 1.3 seconds after pausing. | [Filled order](../../artifacts/screenshots/browser-qa/desktop-trade-filled.png) |
| Risk and halt | A −15% scenario displayed equity and modeled loss. The operator halt canceled pending order #2, preserved the existing 25-share position and rejected a subsequent buy request with the kill-switch reason. The gate could then be re-enabled. | [Risk halt and stress result](../../artifacts/screenshots/browser-qa/desktop-kill-switch.png) |
| Market Explorer | Changed line/candle style and chart range. Indicator calculation rendered SMA, momentum, RSI, MACD, rolling volatility and drawdown from visible bars. | [Indicator result](../../artifacts/screenshots/browser-qa/desktop-market-indicators.png) |
| Backtest | The default run rendered a holdout equity curve and paired hypothesis panel. Exported JSON contained 191 train, 63 validation, and 63 holdout return pairs and retained the synthetic source label. | [Backtest result](../../artifacts/screenshots/browser-qa/desktop-backtest.png) |
| Quant labs | Monte Carlo rendered a mean terminal value. European option pricing rendered valuation and spot sensitivities. Portfolio analysis rendered the stress return, and the ML classifier rendered chronological results, coefficients and recent holdout predictions. | [Monte Carlo result](../../artifacts/screenshots/browser-qa/desktop-monte-carlo.png) |
| Strategy Lab and Data Operations | Buys from the applied buy-and-hold rule used the same next-bar order gate. Order #4 was accepted after one step and filled after the next. Switching the replay dataset opened a fresh MOS-STRESS session. Searching the catalog for its symbol showed one matching dataset. | [Dataset and experiment records](../../artifacts/screenshots/browser-qa/desktop-data-operations.png) |
| System and exports | Scientific White changed the theme and survived reload. The ledger exported as JSON with account, orders, fills, ledger and events. Its cash entry sum equaled reported account cash. | [Scientific White](../../artifacts/screenshots/browser-qa/desktop-scientific-white.png) |
| Keyboard and mobile navigation | From a fresh Trading Desk load, Tab focused the skip link, and Enter focused the workspace while preserving the trading route. At mobile size, the navigation expanded, opened Market Explorer and closed again. | [Mobile trading](../../artifacts/screenshots/browser-qa/mobile-trading.png) |

The Trading Desk rendered at 1440×1000, 820×1180 and 390×844. The document width matched the viewport at both smaller sizes. Tables with more columns scroll within their panels. The revised build retained these layouts with an open position and populated trade journal. [Tablet capture](../../artifacts/screenshots/browser-qa/tablet-final.png) · [Mobile capture](../../artifacts/screenshots/browser-qa/mobile-final.png)

Axe-core 4.12.1 reported zero WCAG 2 A/AA violations for the Trading Desk in Institutional Midnight and Scientific White, and for System in Scientific White. It marked ten SVG axis text nodes for manual contrast review in the Trading Desk. The axis foreground and panel background colors measured 7.67:1 in Institutional Midnight and 7.02:1 in Scientific White. The initial workflow and final Scientific White check reported no JavaScript exceptions.

## Findings and retests

- **Medium, hypothesis status.** The default synthetic moving-average run had identical strategy and benchmark returns in the holdout. The exported JSON retained `degenerate_sample` and null inference fields. The original screen displayed dashes without conveying why. After rebuilding and restarting, the browser showed that the paired excess returns had no measurable variation and that the p-value and interval were unavailable. [Initial capture](../../artifacts/screenshots/browser-qa/desktop-backtest.png) · [Retest](../../artifacts/screenshots/browser-qa/desktop-backtest-final.png)
- **Medium, offline API reference.** With external HTTPS requests blocked, the original Swagger page displayed an empty body because its script and stylesheet were served by an external CDN. After rebuilding, the System link opened the local OpenAPI schema with external requests still blocked. The schema parsed and identified the MOSAIC College API. [Initial capture](../../artifacts/screenshots/browser-qa/desktop-offline-api-reference.png)
- **Low, favicon.** The initial page requested `/favicon.ico`, which returned 404. The rebuilt page's declared icon at `/assets/favicon.ico` returned HTTP 200.
- **Canceled order filter.** The final build retained the freshly canceled market order when the filter was switched to `cancelled`. [Retest](../../artifacts/screenshots/browser-qa/desktop-cancel-filter-final.png)
- **Development database compatibility.** Reopening a replay created before the switch from a candle-only hash to a lineage hash returned HTTP 422. The startup view fell back to an available session. New-format sessions reopened successfully in the browser. The final API integration test exercises reopening an old-format record after restart with matching provenance and confirms that its fills, cursor and risk state are restored.

## Defensive source review

The local startup binds to loopback. Host checks restrict requests to local hostnames. The API verifies origins when provided on mutation requests and constrains payloads with typed models and ranges. Catalog operations and trading use parameterized SQLite queries. The historical loader resolves files under the configured manifest directory. Order/risk logic shares the execution path and records the position, fill, cash entry and audit event in one transaction. This was a focused read-only source review of the local prototype.

Independent accounting review identified a case where commission on a new instrument could bring an existing position above the concentration limit. The regression now checks the whole portfolio against fee-adjusted equity before buys. Automated trading and backtest tests passed 19 checks with `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q tests/test_trading.py tests/test_backtest.py`.

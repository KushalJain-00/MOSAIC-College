# MOSAIC terminal redesign

The next MOSAIC interface is a desktop-first research and paper-trading terminal. The primary reference is Fincept's public desktop terminal and the sixteen screenshots supplied by the project owner. The desktop shell is organized around a selected replay session and instrument. A user should be able to see the price, place an order, advance the simulation, and explain the result from one workspace.

## Desk layout

Fincept's strongest separation is by task. Global navigation switches modules, a compact toolbar acts on the current context, and aligned panes keep related evidence within sight. Its trading screen joins the chart, watchlist, quote, order ticket and lower blotter around one selected symbol. MOSAIC's current `Trading Desk` spreads these across stacked panels and places its order history and fills below the main workspace. The first build makes those controls and results visible together. [Fincept screen and source review](../14-reference-research/fincept-terminal.md) · [MOSAIC shell](../../apps/web/src/index.tsx) · [MOSAIC desk components](../../apps/web/src/desk.tsx)

Proposed organization for a 1440 × 900 viewport. Panel proportions are starting points for responsive testing.

```text
┌─────────────────────────────────────────────────────────────────────────────────────┐
│ MOSAIC   Overview  Markets  Trade  Risk  Backtest  Research  Data  System            │
├─────────────────────────────────────────────────────────────────────────────────────┤
│ Trade    MOS-50 · INR · Daily   Synthetic replay    30 Mar 2020   [Start] [Step] [×] │
├────────────────────┬──────────────────────────────────────┬─────────────────────────┤
│ Instruments        │ Price and volume                     │ Quote at replay close   │
│ Search / open      │ Time range · candle/line · crosshair │ O/H/L/C · volume        │
│ replay sessions    │                                      ├─────────────────────────┤
│                    │                                      │ Simulated order         │
│ Active instrument │      Price chart                      │ Buy / Sell · type       │
│ Recent sessions    │                                      │ Quantity · time in force│
│                    │      Volume                          │ Buying power · reserved │
├────────────────────┴──────────────────────────────────────┤ [Submit order]          │
│ Positions │ Orders │ Fills │ Events                        │ Decision / order ID     │
│ Selected table                                  [Export]  │                         │
├───────────────────────────────────────────────────────────┴─────────────────────────┤
│ Paused · 64/320 bars    Order gate enabled    SQLite ledger    Source · Dataset hash │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

### Visual rules

- Use flat, dark surfaces, thin dividers and compact, consistently aligned panel headers. Start with a subdued amber accent for active navigation and commands. Use tabular numbers in the blotter and chart readouts, with a readable interface face for descriptions and controls. Start with 12–13 px data text, 24–28 px desktop rows and 30–36 px toolbars. Use internal pane scrolling for the wide trading layout and comfortable touch targets in the narrow layout.
- Assign up/down colors to price movement and explicit status colors to order and risk states. Keep textual status labels so color is never the sole indicator. A technically healthy connection and a rising asset carry different meanings.
- Keep global navigation shallow. Preserve direct URLs for all twelve workspaces. Group Strategy, Derivatives, Monte Carlo, Portfolio and ML under the Research destination while exposing them as visible secondary tabs inside Research.
- On tablet, collapse the instruments rail into a drawer and keep the chart, ticket and blotter accessible. On phone, group Chart, Ticket and Journal into distinct views with a reachable replay control. Keep tables scrollable inside their panels and keep keyboard focus visible.
- Use MOSAIC's own identity, copy and components. The visual signature is the replay timestamp and instrument flowing through the command bar, chart, ticket and order trace. Give the active module and selected row the same restrained accent line.

### Data and state contracts

| UI region | Current local source | Rule for the design |
| --- | --- | --- |
| Instrument picker | `GET /api/datasets`, `GET /api/sessions` | List symbols, source type and available sessions. Changing instruments selects an existing replay or explicitly opens one. A different session has its own account, orders and ledger. |
| Quote and chart | Session view and visible `candles` | Take the last observable close and the prior visible close from the current session. Leave inactive symbols unquoted until a future synchronized, causal quote contract exists. Show price and volume from completed daily bars. |
| Shared replay bar | `POST /api/sessions/{sid}/replay` and `view.replay` | Keep start, pause, step and speed in reach across replay-related workspaces. Show session timestamp, progress, paused/active/error state and historical/synthetic provenance. A halted order gate and a paused replay are independent. |
| Order ticket | `POST /api/sessions/{sid}/orders`, returned order, account snapshot | Present backend decisions, reservations and last observable price. A transport success can carry an order with status rejected and a recorded reason. Format money in INR and quantities as integer shares. A submitted market order becomes eligible at the next bar. Keep the existing engine responsible for validation, risk and fills. |
| Blotter and order inspector | `view.orders`, `view.fills`, `view.events`, full ledger endpoint | Link decisions, fills and audit events by order ID. Label the live snapshot panes as recent because they contain at most 200 rows per list. Use the full session ledger export for older evidence. |
| Risk and exposure | Account snapshot, kill-switch and stress endpoints | Display current policy, modeled scenario inputs and shock results. Distinguish a stress estimate from actual replay P&L. Preserve the explicit halt and re-enable actions. |
| Backtest and labs | `POST /api/backtests`, `POST /api/labs/*`, recorded runs | Pin run identity, units, source, configuration, seed and as-of or segment where meaningful. Use a distinct research data path. A full backtest dataset is not an input to live replay views. |

The session response already binds quote, candle, account and recent activity to the same replay. Build the first desk using the existing typed contract. Open questions that need new server evidence include synchronized quotes, realized and unrealized P&L history, and a filtered historical event query. [Client contract](../../apps/web/src/api.ts) · [Replay view](../../apps/api/service.py) · [API routes](../../apps/api/main.py)

## Applying the workspace pattern elsewhere

| Workspace | Structure | Shared behavior |
| --- | --- | --- |
| Overview | Compact account strip over price, risk and recent session decisions. Place positions and activity in the lower pane. | Link risk and order rows to their detailed workspaces without changing the selected replay. Use available account snapshot fields. |
| Markets | Searchable dataset/session rail, selected instrument chart, indicator panel, and an observable bar table. | Keep the selected symbol and last observation time visible. The bar table and chart use the same observed slice. An inactive instrument row shows dataset identity until opened. |
| Backtesting | Pinned strategy inputs at left. In the center, compare strategy and benchmark equity on the same time axis with drawdown aligned underneath. Put key statistics and run provenance at right. Group fills, assumptions and inference as lower tabs. | Changing the train, validation or holdout tab selects a segment within the recorded result. Run identifiers and frozen inputs stay visible. A new run creates a separate record. |
| Derivatives and model labs | Parameter rail, model and scenario output in the main pane, lighter run/diagnostic inspector at right. Use a table alongside any sensitivity or distribution chart. | Show declared inputs, units and model identity. A user-supplied option premium is identified by its source. Empty, degenerate, unavailable and failed results have separate descriptions. |

## Screenshot-to-build map

| Reference | Useful interaction | MOSAIC interpretation |
| --- | --- | --- |
| 1. Dashboard | Tiled panels and a persistent status line | Overview with replay summary, account metrics, visible-price context, risk and recent activity. |
| 2. Markets | Scan rows, select one, open a linked chart | Dataset/session navigator plus selected market and indicators. Cross-symbol returns and heatmaps require a synchronized source. |
| 3. Equity research | Fixed instrument header and related analytical panes | Consistent instrument context for market and quantitative views. Company fundamentals require a real source and are a separate feature. |
| 4. Equity trading | Watchlist, chart, quote and order ticket in one surface | First implementation slice, with the current simulator and a tabbed blotter. |
| 5. Portfolio | Link summary, positions and transactions | Use account snapshots, existing positions and fills. Add a performance chart only after recording actual account history. Keep model allocation in Portfolio Lab. |
| 6. News | Dense chronology with filters and source labels | Apply the event list pattern to the local replay and order audit. News ingestion requires licensed sources. |
| 7. Economics | Source selector, time-series chart and raw observations | Apply to Market Explorer's indicators and source details. External macro coverage needs provider and release-time metadata. |
| 8. Backtest | Workflow inputs, KPI strip, linked equity and drawdown, trades | Second priority after Trade. Use existing strategy and benchmark curves, chronological windows, trades, assumptions and hypothesis status. |
| 9. Algo | Constrained strategy configuration and result preview | Compact typed parameters for the existing Strategy Lab. Keep replay deployment an explicit simulated action. Visual rule editing depends on a versioned strategy schema. |
| 10. Nodes | Inspectable steps and parameter panel | A possible future declarative workflow view. A fixed data → signal → risk → fill trace is more useful now because those stages already exist. |
| 11. Code | Research notebook with inputs and results | Start with stored run inputs, methods and outputs. Any later code execution has separate application and isolation requirements. |
| 12. Relationship map | Link selection to a facts pane | Source pattern for the order/event inspector now. Ownership and supply-chain graphs require licensed relationship data. |
| 13. Screener | Incremental filters, sortable results and export | Implement filtering of known datasets and audit rows first. A real screen across securities requires a normalized universe and point-in-time attributes. |
| 14. Derivatives | Compact instrument inputs and strike/sensitivity visualization | Adapt to the existing European options model and displayed sensitivities. A chain requires eligible quotes. Label any modeled strike grid as theoretical. |
| 15. Surface | Confidence in chart axes, filters and provenance | Investigate a theoretical sensitivity surface only for real model inputs. Observed implied-volatility surfaces need a sufficiently complete quote grid. |
| 16. Geopolitics | Filters, map/list coordination and detail | The coordination pattern transfers to source-backed local lists. Geospatial and external news integration has no current use in the academic execution workflow. |

## First implementation slices

| Slice | Change | Acceptance condition |
| --- | --- | --- |
| 1. Shell and Trade | Horizontal module bar, shared session toolbar, instrument navigator, chart region, ticket and tabbed blotter | From one workspace, submit a 25-share synthetic market order, see acceptance, step once, see its server fill and new position, and open the linked audit event. Show an explicit rejected decision when risk blocks a second order. |
| 2. Overview and market detail | Data-backed overview at terminal density, linked instrument selection and responsive chart interactions | Switch between two synthetic sessions and confirm quote, chart, instrument, positions, ledger and provenance all reflect the active session. Preserve focus and useful controls at 1440, 1024 and 390 px. |
| 3. Backtest and model workspaces | Parameter sidebar, run results with stacked equity/drawdown, export, inference and model provenance | Verify matching segment dates, units, benchmark, seed and status in browser and exported result. Degenerate inference and model failures display their explanations. |

The existing MOS-50 fixture provides a concrete first-slice check. With the seed-42 session paused at bar 64, a 25-share market buy is accepted with zero filled. One step records a 25-share fill at ₹113.36 per share, a ₹1.50 fee, and cash of ₹99,97,164.50. Match the order, fill and cash movement by their returned IDs. [Synthetic baseline evidence](../../artifacts/evidence/demo.json)

For each slice, capture the browser at desktop, tablet and phone widths, verify keyboard routes and tables, and run the project build and validation commands. The main visual comparison should be the path from an accepted order through a next-bar fill and the matching ledger. [MOSAIC browser evidence](../11-testing-validation/browser-qa.md) · [Academic traceability](../00-project-management/requirements-matrix.md)


## Academic evidence for the terminal

| Subject | Evidence to capture during implementation |
| --- | --- |
| Design Thinking | Count interactions and record time or observable steps from opening the desk to identifying a simulated fill and a rejected order. Compare the current and redesigned layouts with the same dataset and replay state. |
| Web Technology | Verify the shared context, direct routes, responsive layouts, device and keyboard controls, snapshot refresh and transport failures. |
| Python | Confirm displayed instrument, submitted quantity, risk reason, fill price, fees and balances against the API and reconciled ledger. |
| Probability & Statistics | Verify that strategy and benchmark curves, costs, windows, sample size, effect estimates and uncertainty match the saved run. Preserve visible reasons when an inference result is unavailable. |

# Agent handoffs

- DATA-01 assigned to market_research. Write ownership covers packages/quant/market_data.py, packages/quant/research.py and tests/test_market_research.py. Accept on validation, reproducibility and chronology tests.
- TRD-01 assigned to execution_risk. Owns trading and backtest modules, trading migration and their tests. Accept on pre-trade and fill-time risk, reconciliation and matched backtest output.
- LAB-01 assigned to quant_labs. Owns pricing, allocation and statistical model code, reference tests and model specification. Accept on financial identities, seeded simulation and inference tests.

Completion reports follow executed tests.

## Completion handoffs

| Task | Status and outputs | Executed evidence | Integration notes |
| --- | --- | --- | --- |
| DATA-01 | Market data, synthetic regimes, research metrics and causal signals integrated | Market tests in the full pytest run | Immutable timezone-aware Candle, Dataset and Source contracts |
| DATA-02 | Authorized historical CSV normalization and evaluation protocol implemented | 271 generated export rows round-tripped to the manifest loader, with malformed inputs rejected | Authorized observations still required |
| TRD-01 | SQLite execution, accounting, risk and backtest integrated | 19 targeted execution/backtest tests at handoff; independent execution reproduction recorded | Long-only, modeled daily next-bar fills |
| LAB-01 | Options, Monte Carlo, portfolio, inference and ML integrated | Tested with numerical fixtures and independent quadrature/binomial reproduction | Seeded results and model assumptions accompany outputs |
| WEB-01 and REL-01 | FastAPI and twelve React workspaces integrated | TypeScript and build, full Python suite, three-viewport browser workflow, 12-check offline demo | Runtime remains local; historical API import needs a manifest |
| AC-02 | Editable paper, 25-page PDF, editable deck and viva guide delivered | Poppler and LibreOffice rendering, native PPTX chart and table inspection | Scope and data claims follow the approval record |
| ORCH-02 | Created 13 reusable role profiles and a validation skill | In-place TOML parse and bundled skill validation | Runtime named-role discovery was unavailable in the protected CLI inspection |

## Reference source reviews

The project owner selected Fincept as the primary terminal reference and requested one reviewer for each of five repositories. The session allowed three concurrent specialist turns. The remaining two reviews started as slots became available. Each reviewer owned one report and inspected their pinned public source tree without executing upstream software.

| Task | Reviewer | Output | Integration decision |
| --- | --- | --- | --- |
| REF-01 | fincept_research | [Fincept Terminal source and screen mapping](../14-reference-research/fincept-terminal.md) | Use the terminal workspace pattern with project-authored components. |
| REF-02 | nautilus_research | [NautilusTrader source review](../14-reference-research/nautilus-trader.md) | Use event identity and an explainable order history. Preserve MOSAIC timing and risk. |
| REF-03 | gs_quant_research | [GS Quant source review](../14-reference-research/gs-quant.md) | Carry method, inputs, units and observed time through each research result. |
| REF-04 | hummingbot_research | [Hummingbot source review](../14-reference-research/hummingbot.md) | Distinguish strategy intent, order state and cumulative fills. |
| REF-05 | lean_research | [LEAN source review](../14-reference-research/lean.md) | Make the replay observation cutoff and simulation assumptions explicit. |

The orchestrator checked 293 pinned source URLs and 93 local links against the repository and local clones, then mapped recommendations to the existing React and FastAPI contracts. Baseline validation ran `python -m pytest -q -W ignore::DeprecationWarning` (72 passed), `npm --prefix apps/web run typecheck`, `npm --prefix apps/web run build`, and `python scripts/demo.py --output data/runtime/reference-repos/mosaic-baseline-demo.json` (12 checks passed). The output is synthetic. [Synthesis](../14-reference-research/README.md) · [Terminal redesign and acceptance criteria](../03-web-technology/terminal-redesign.md)

## Terminal shell and Trading Desk implementation

The orchestrator implemented the first Fincept-referenced slice in the React client. The core Trading Desk fits the active instrument, observed price and volume, simulated order ticket, and tabbed blotter into one desktop viewport. The mobile layout separates the chart, ticket, and blotter into reachable views. The Live Markets route has a disconnected-feed state with no quoted or charted replay data.

- Ran `python -m pytest -q -W ignore::DeprecationWarning` (72 passed), `npm --prefix apps/web run typecheck`, `npm --prefix apps/web run build`, and the offline demo (12 of 12 checks passed). The demo used the seed-42 synthetic fixture.
- In Chromium from a fresh MOS-50 session, the ticket returned an accepted 25-share order at bar 64 with zero filled. Stepping once filled 25 shares at ₹113.36 and booked a ₹1.50 fee. The linked event view showed submission, acceptance, and fill. The downloaded JSON ledger reconciled cash and preserved a second order's kill-switch rejection.
- Checked the dedicated Trading Desk at 1440 × 900 and 1024 × 768 with chart, ticket, and blotter in the viewport. Checked pane switching, fill columns, and keyboard menu focus at 390 × 844. Verified keyboard chart inspection, session switching and reopen, and all 13 routes including empty Live Markets. No browser errors were reported in this run.
- The app-screen inspector reported zero failures and three dashboard-style warnings for compact labels, independently sized panels, and empty space. The dedicated terminal reserves room for instrument and blotter rows as they arrive and uses separate heights for the quote, ticket, and policy panels. Detailed controls and table data remain legible at the tested viewport sizes.

The simulation rules, two risk checks, and integer-paice accounting continue to run under the existing server contracts. [Web desk](../03-web-technology/desk.md)

## Obsidian shell and desk follow-up

The orchestrator traced the official Fincept Community v4.5.3 Linux binary with REA and checked the exact source tag. The shared shell uses the release’s color roles, compact navigation, and JetBrains Mono. The Trading Desk uses the native screen’s watchlist, chart and blotter, and quote and ticket layout. Browser workflow and source review used separate project-local runtime directories. [Release and source verification](../14-reference-research/fincept-terminal.md#release-and-rea-verification)

- Ran `python -m pytest -q` with 72 passes, `npm --prefix apps/web run typecheck`, `npm --prefix apps/web run build`, and `python scripts/demo.py --output data/runtime/obsidian-review/demo.json` with 12 checks passing on synthetic data.
- Checked all 13 routes in Chromium. At 1440 × 900 and 1024 × 768, the chart, ticket and blotter fit the viewport. At 390 × 844, the Chart, Ticket and Blotter controls opened their respective panes and Escape returned focus to the mobile navigation control. Ctrl+K opened workspace search and Enter navigated to Risk.
- In a fresh synthetic replay, the browser switched between stop-limit and market ticket fields. A 25-share order remained accepted and unfilled at bar 64. One step filled it at bar 65 at ₹113.36 per share with a ₹1.50 fee. The next order returned a `kill_switch` rejection and left the fill count at one. Live Markets showed the disconnected state without quote or chart content.

Accepted the shared web shell and Trading Desk under the existing simulation contract. The native workspace suite remains outside the integrated release.

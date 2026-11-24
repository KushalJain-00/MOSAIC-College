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

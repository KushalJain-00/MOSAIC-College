---
name: mosaic-validation
description: Verify MOSAIC College changes and academic claims involving market data, backtests, simulated execution, risk, numerical models, terminal workflows, or submitted artifacts.
---

# Validate MOSAIC College

Read `AGENTS.md` and the active task acceptance criteria. Run the routes relevant to the change or claim. Keep dataset fingerprints, configuration versions and seeds with the results. Record commands, actual output, unresolved failures and the reviewer in `docs/00-project-management/agent-handoffs.md`. Critical math, trading, risk and accounting need a reviewer separate from implementation.

| Route | Procedure and evidence | Exit criteria |
| --- | --- | --- |
| Market data | Run `python -m pytest -q tests/test_market_research.py`. Check OHLCV validation, availability timestamp and visible-prefix behavior. For historical data, inspect the local provenance manifest against `data/historical/README.md`. | Seeded data reproduces and replay exposes only available bars. Historical evidence carries source, rights and fingerprint. |
| Backtests and statistics | Run `python -m pytest -q tests/test_backtest.py tests/test_labs.py`. Follow `docs/07-strategy-backtesting/historical-protocol.md` for a frozen holdout. Inspect fresh segment accounts, later-bar fills, matching benchmark costs and aligned net returns. | No future data affects a prior result. The test, effect, uncertainty, data source and limitations are present when inference is applicable. |
| Execution, ledger and risk | Run `python -m pytest -q tests/test_trading.py tests/test_api.py`. Trace accepted, rejected, partial and terminal orders. Check reservations, fill constraints, position and cash reconciliation, drawdown and kill-switch behavior. | Every fill passes risk and its effects reconcile to immutable events and cash entries. Relevant failure paths give the expected state. |
| Mathematical models and derivatives | Follow `docs/05-probability-statistics/model-specification.md`. Use `python -m scripts.reproduce_model_review` separately from `tests/test_labs.py`. Check numerical references, units, tolerance, deterministic limits and confidence-interval interpretation. | Independent calculations agree within the stated tolerance. Assumptions and numerical limitations accompany the outputs. |
| Terminal | Run `npm --prefix apps/web run build`. Check relevant actions in a running browser on desktop and narrow viewports. Capture responsive layout, keyboard focus and returned API states, including a failure. | The action completes with real server state and results remain readable and correctly labeled. |
| Academic evidence and artifact QA | Read `academic/assignment-brief/faculty-approval.md` and `docs/01-design-thinking/academic-methodology.md`. Trace figures and conclusions to stored evidence. Render the paper and deck and inspect counts, links, captions, legibility and clipping. Use `docs/13-viva-preparation/guide.md` for a walkthrough with equations and one reproducible demonstration case. | All four subject areas have traceable evidence. Artifacts render, cited results reproduce, and a walkthrough explains limitations and negative cases. |

For an integration or release decision, also run `python -m pytest -q`, build the web app and run the offline demo command in `README.md`. Use generated fixtures if historical rights or data are pending and retain that evidence label. Authorize acceptance only for the tested claims and record the remaining evidence gaps.

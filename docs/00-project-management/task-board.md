# Task board

| Task | Owner | Dependencies | Scope | Status at kickoff |
| --- | --- | --- | --- | --- |
| ORCH-01 | Orchestrator | Owner direction | Approval, boundaries, contracts and integration | Active |
| DATA-01 | Market data and quant research | Candle/dataset contract | Data validation, replay, indicators and metrics | Delegated |
| TRD-01 | Execution and risk | Candle and SQLite contract | Order states, accounting, risk and backtesting | Delegated |
| LAB-01 | Derivatives and math | Lab request contract | Reference calculations and inference | Delegated |
| WEB-01 | Orchestrator | Stable API contracts | Desk and workspace integration | Active |
| EVID-01 | QA and academic | Implementation | Independent verification and experiment record | Queued |
| AC-02 | Academic and release | Methodology and evidence | Editable paper, PDF, deck and demo | Queued |

## Acceptance decisions

| Task | Status | Evidence | Decision |
| --- | --- | --- | --- |
| ORCH-01, ORCH-02 | Verified with runtime limits recorded | [Tooling](tooling.md) and [handoffs](agent-handoffs.md) | Accept project-local configuration and native prompt dispatch |
| DATA-01, TRD-01, LAB-01 | Implemented and verified | Domain tests plus independent model and execution reviews | Accept local simulation scope |
| DATA-02 | Adapter verified; evaluation pending | [Historical protocol](../07-strategy-backtesting/historical-protocol.md) | Accept import capability, await authorized observations |
| WEB-01, REL-01 | Implemented and verified locally | [Browser QA](../11-testing-validation/browser-qa.md), [demo](../../artifacts/evidence/demo.json) | Accept loopback prototype |
| AC-01, AC-02 | Delivered | [Approval](../../academic/assignment-brief/faculty-approval.md), [artifact verification](../../artifacts/academic/verification.md) | Accept methodology and rendered artifacts |

## Terminal research and redesign

| Task | Dependency | Acceptance |
| --- | --- | --- |
| REF-01 through REF-05 | Five public source snapshots and project owner screenshots | [Accepted static source reviews](../14-reference-research/README.md) with pinned source and MOSAIC decisions. |
| Terminal shell and trading desk | Existing session, replay, order and ledger contracts | [Implemented and verified](agent-handoffs.md#terminal-shell-and-trading-desk-implementation). The chart, ticket, and order trace share one desktop viewport. |
| Backtest and research workspaces | Terminal controls and existing recorded-run contracts | [Specified](../03-web-technology/terminal-redesign.md#applying-the-workspace-pattern-elsewhere). Verify that displayed assumptions and outputs match saved runs. |

# Engineering roster

Codex native subagents implement bounded tasks dispatched by the orchestrator. The principal orchestrator owns integration, release decisions and cross-domain contracts. A role is active when assigned.

| Agent | Role | Contract ownership |
| --- | --- | --- |
| 00 | Principal Orchestrator | Boundaries, dependencies, integration and acceptance |
| 01 | Systems Architect | Architecture and event/data contracts |
| 02 | Market Data Engineer | OHLCV validation, provenance and replay |
| 03 | Quantitative Researcher | Signals, out-of-sample evaluation and metrics |
| 04 | Execution Engineer | Order lifecycle, fills and ledger |
| 05 | Risk Engineer | Reservations, limits, stress and kill switch |
| 06 | Derivatives and Mathematics Engineer | Pricing, scenarios and statistical verification |
| 07 | Python Backend Engineer | API, persistence and request coordination |
| 08 | Frontend Engineer | Client workspaces, typed APIs and interaction |
| 09 | UI/UX Design Director | Hierarchy, themes and accessibility |
| 10 | QA, Security and Reliability Engineer | Independent verification and release gates |
| 11 | Academic Researcher | Traceability, methodology and evidence |
| 12 | Presentation and Release Engineer | Rendered documents, demo and packaging |

Each task specifies ownership, writable files, dependencies, interfaces, acceptance tests and assumptions. Assign independent review of critical calculations and accounting. Record evidence in [handoffs](agent-handoffs.md).

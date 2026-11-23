# Academic methodology

The [owner's confirmation of faculty approval](../../academic/assignment-brief/faculty-approval.md) governs this case study of a proprietary quantitative trading firm. The prototype investigates whether the desk can make a research decision, route an order through risk, and explain the resulting exposure and cash movement.

## Design Thinking for a proprietary desk

| Stage | Work | Evaluation |
| --- | --- | --- |
| Empathize | Walk through researcher, operator and risk-review workflows using price files, signal definitions, order decisions and fill records. | Identify when each piece of information becomes available and how a decision can be traced. |
| Define | Translate look-ahead, ambiguous fills, unexplained risk rejections, and ledger discrepancies into testable failure modes. | Each problem has an input, expected behavior and measurable acceptance condition. |
| Ideate | Compare frozen signals against buy-and-hold, and allowed orders against explicit policy boundaries. | Compare matched dates, starting capital, assumptions and available information. |
| Prototype | Build a replay clock, research tools, a transactional trading and risk engine, and web workspaces. | Start replay, submit a simulated order, and trace its decision to the resulting account state. |
| Test and iterate | Run chronological experiments, statistical inference, adverse execution scenarios, risk boundary cases and ledger reconciliation. | Record fixtures, commands, hashes, outputs and review scope. Re-run affected checks after a change. |

The role names describe responsibilities in the case study. The evidence comes from observable system behavior and artifacts.

## Four-subject coverage

| Subject | Contribution | Evidence |
| --- | --- | --- |
| Design Thinking | Define operational, analytical and risk problems; prototype and iterate against measurable failure modes. | Workflow walkthroughs, failure-to-test mapping, desk and risk scenarios. |
| Web Technology | Connect typed inputs, a React interface and FastAPI endpoints. | HTTP integration tests, browser tests and accessible controls. |
| Python | Normalize market data, replay events, price options and process simulated orders. | Seeded fixtures, reference tests, SQLite invariants and repeatable scripts. |
| Probability & Statistics | Estimate returns, volatility and scenario tails; test a strategy against a matched control. | Chronological splits, effect sizes, resampling uncertainty and assumptions. |

## Evaluation protocol

1. Record the dataset source, symbol, exchange, currency, adjustment policy, timestamp conventions, rights, version and content hash. Check real session gaps and corporate actions against source records.
2. Declare a primary historical study when the sample is accepted. Prespecify the chronology, candidate strategy, benchmark, capital, fill model, costs, exposure limits, statistic and seed before inspecting the historical holdout. Preserve that configuration and execution output.
3. For the default study, use chronological 60/20/20 windows, a 10/30-bar moving-average crossover and a buy-and-hold control subject to the same simulated capital, limits and fill model. Compare paired net daily returns. Test the one-sided null of nonpositive mean excess return using a centered circular block bootstrap, five-bar blocks, 4,000 draws, seed 42 and a 5% significance level. Record the effect size, confidence interval, p-value and sample size. Discuss serial dependence, market selection, costs, turnover and the distance between simulated fills and historical execution. Runs with settings selected after viewing the window are exploratory.
4. Verify operational behavior separately with reproducible adverse cases. Exercise allowance and rejection, missing marks, reservations, cancellation and partial fills, duplicate events, gap behavior, stress and kill-switch cancellation. Reconcile cash, quantities, fees, average cost and equity against hand calculations.
5. Tie each claim to a run or test identifier, data provenance, assumptions and procedure. Independent verification records who reproduced a specific calculation or behavior, how they did it, and what remained outside review.

## Evidence

| Evidence type | Supported claim |
| --- | --- |
| Synthetic simulation | A result for a generated market or model, under a specified seed and assumptions. |
| Historical backtest | A counterfactual for a named, versioned historical dataset under a stated execution model. |
| Independent verification | A reviewer reproduced specific numerical, historical or operational results from documented inputs and procedures. |

Historical conclusions depend on source quality and the frozen evaluation protocol. The academic prototype makes no claims of live performance.

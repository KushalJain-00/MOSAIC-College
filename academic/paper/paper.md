# MOSAIC College

## Engineering a simulated proprietary trading desk

Integrated academic case study in Design Thinking, Web Technology, Python, and Probability & Statistics

Academic prototype | November 2026

The project follows a research decision from a timestamped price observation to an order, a risk decision and an auditable cash movement. It then asks whether a strategy's simulated performance survives chronological evaluation and whether the principal numerical models reproduce reference cases.

---PAGE---

# Abstract

A proprietary trading desk needs to explain why a signal fired, which controls permitted the resulting order, and whether positions and cash reconcile after a fill. MOSAIC College models these questions locally with a browser interface, a Python research engine, deterministic market replay, and transactional simulation in SQLite. Research workflows compare a frozen strategy to a buy-and-hold control under a common execution model.

The project owner confirmed that faculty approved an engineering and statistical validation methodology. This study uses operational walkthroughs to define testable problems, chronological experiments to evaluate research, and failure scenarios to test the execution and risk system. Four areas of the integrated assignment remain visible throughout the case study. Design Thinking describes problem framing and iteration. Web Technology describes how the desk interacts with the API. Python describes the simulation and accounting system. Probability & Statistics describes model assumptions, sampling uncertainty and inference.

The paper distinguishes analytical reference cases, synthetic simulations, historical backtests and independent reproduction. Each type answers a different question. This distinction matters because a correct formula, a reproducible simulation and a historical result support separate claims about the system.

## Keywords

Market replay, order simulation, portfolio reconciliation, pre-trade risk, chronological holdout, circular block bootstrap

---PAGE---

# Contents

@contents

---PAGE---

# Operational research question

The case study follows a research analyst evaluating a simple price-based signal, a desk operator submitting a simulated order, and a risk reviewer reconciling the account. These responsibilities surface three different operational problems. The analyst needs each signal to depend only on information available at decision time. The operator needs a clear order state when liquidity permits partial execution. The risk reviewer needs each cash movement to have a corresponding fill and reason.

The primary system question asks whether a price observation can lead to a valid simulated order whose lifecycle and financial effects can be reproduced from its recorded inputs. A separate statistical question asks whether the mean paired net return of a frozen strategy relative to the benchmark is positive over a specified holdout. The performance question can be inconclusive even when the system question has strong supporting evidence.

The account begins with INR 10,000,000 in simulated cash. Instruments and marks come from registered data. The risk engine applies policy at order acceptance and execution. The study follows cash, available buying power, position valuation and policy breaches as observed application states. The scope is long-only cash equity simulation under stated model assumptions.

## Acceptance conditions

A replay prefix cannot contain future bars. An invalid order cannot change account balances. Each accepted fill must reconcile cash and quantity in one transaction. A reported strategy result must identify the data version, chronological split, configuration and benchmark assumptions.

---PAGE---

# Approved academic methodology

The project owner confirmed on 24 November 2026 that faculty granted permission to adapt the integrated assignment to the proprietary trading firm concept. The project records that statement as the owner's confirmation. The project materials consist of the master directive and the approval update. A separate university brief or signed faculty letter was unavailable for inspection.

The approved adaptation uses quantitative experiments, statistical hypothesis testing, chronological historical out-of-sample evaluation, risk-engine verification and execution-system testing in place of customer-centered validation activities. The four academic subjects remain deliberate parts of the methodology.

| Subject | Evidence in the prototype |
| Design Thinking | Desk workflow mapping, failure modes, measurable acceptance criteria and redesign after failed cases |
| Web Technology | React and TypeScript controls, FastAPI schemas, HTTP behavior, browser verification |
| Python | Data validation, virtual replay, transaction boundaries, numerical routines and executable reference tests |
| Probability & Statistics | Return construction, chronological splits, resampling intervals, tail risk and model sensitivity |

Approval determines the validation method. A result still requires suitable data, a recorded procedure and available evidence. The repository carries a separate methodology record and requirement matrix that link academic goals to implemented work and checks.

---PAGE---

# Design Thinking at the desk

**Empathize.** Walk through the work that a researcher, a desk operator and a risk reviewer would perform. Trace which information is available at each decision and how it changes visibility across screens. A useful work artifact is a decision record linking input timestamp, signal, order, risk outcome and account state.

**Define.** Convert workflow friction into a specific failure that can be observed. A stale mark can invalidate a risk decision. Reprocessing the same bar can duplicate an accounting event. A signal calculated after a future close can inflate a historical result. Each case has a reproducible fixture and an expected state.

**Ideate.** Compare alternative treatments of timing, order reservations and missing data. For example, an execution model can accept a market order after the close while making it eligible only on the next bar. That rule prevents same-bar information from receiving the opening price on the observed bar.

**Prototype and test.** Expose a vertical slice through replay, order acceptance and ledger display. Create both a permitted path and deliberate failures. Evaluate signal timing, state transitions, adverse price gaps and cash reconciliation, then rerun neighboring scenarios after a design change.

The viewpoints describe duties and decisions. Evidence comes from the inputs, event stream, observable interfaces and measured outcomes used in the walkthrough. The study adapts the five design modes to operational controls and reproducible measurement. [Stanford d.school](https://dschool.stanford.edu/tools/design-thinking-bootleg)

---PAGE---

# System architecture

The simulation runs as a modular monolith. The front end renders server-owned state and sends commands to FastAPI. Market-data validation produces an immutable dataset. The replay controller exposes bars incrementally. The trading book owns risk decisions, open orders and accounting mutations. Research and numerical calculations have explicit interfaces to the dataset and the trading engine.

@architecture

Replay updates are committed with their trading consequences. A restarted session can associate its cursor with the last committed bar and recover its audit history. The same design keeps trade simulation and account valuation in a single process and database while preserving module boundaries.

A browser controls replay and submits orders through HTTP. Response schemas distinguish missing values from zero. A valuation of INR 0 is a known number. A risk statistic that cannot be estimated from the supplied data is unavailable and appears as JSON null.

The simulation runs on a local machine and uses local files, standard Python processes and an embedded database. All trades and allocations concern the academic case study.

---PAGE---

# Data provenance and validation

An OHLCV record describes an open, high, low, close and volume for an instrument and interval. The input contract checks whether prices are finite and positive, whether the high and low enclose both open and close, and whether volume is valid for a whole-share replay model. Timestamps use an explicit timezone and arrive in strict ascending order. Duplicate timestamps could otherwise overwrite marks or execute a bar twice.

Dataset metadata identifies source, exchange, currency, adjustment practice, time convention and provenance. Content fingerprints make a replay or analysis refer to specific inputs. Corporate actions matter because a split can create a price discontinuity without producing the same economic loss for a holder. Imported calendar exceptions and adjustments need source-specific interpretation before the resulting return series supports a historical claim.

The synthetic generator uses recorded model parameters and a fixed seed. A smooth market is useful for deterministic replay. A shock or volatility regime tests adverse behavior. An equity symbol and rupee-denominated price by themselves confer no historical provenance.

## Data checks

Record the dataset's identity and rights with each study. Retain chronological order, preserve the input hash and establish the session calendar. Re-ingest a corrupted or altered input as a deliberate failure case.

---PAGE---

# Replay and information boundaries

The replay cursor determines the latest observation the desk can see. A user can advance the clock, pause it or continue it through the eligible sessions. A completed bar updates the visible series and can serve as a decision input. Any order formed after the bar is eligible from the following bar. This ordering makes fill timing a system property that can be tested.

Consider three bars indexed 0, 1 and 2. A decision formed after close 1 can depend on the closes and volumes for bars 0 and 1. The actual open, high and low for bar 2 are unknown at decision time. The execution engine can evaluate bar 2 when replay reaches it. This example separates an information timestamp from an execution timestamp.

Replay and historical experiments share chronological rules. An independent review can alter the future suffix while holding the prefix constant. Decisions before the alteration must stay the same. An additional check replays the same validated event stream twice and compares orders, fills and resulting account states.

Restart and EOF are explicit states. The last completed event can be inspected. A bar at the end of the dataset can generate a signal whose order has no subsequent observed bar; the study records that timing when interpreting performance.

---PAGE---

# Web technology

React stores the current workspace and renders HTTP results from FastAPI. TypeScript describes data flowing to browser controls. FastAPI validates payloads and routes requests to replay, trading or research functions. The application exposes the values the user needs for the next decision, including the active instrument, latest visible mark, order state and available cash.

A single control can involve several distinct outcomes. Order entry checks its form locally, communicates a request, and displays the server's acceptance or policy rejection. Browser state must refresh from persisted account data after a mutation. That sequence prevents a stale chart or portfolio table from being mistaken for the committed account state.

A reproducible browser evaluation starts on the command workspace, inspects available markets, advances replay, submits an order, inspects open orders, and moves to risk and research. Server and browser checks complement each other. The integration test can assert exact API fields and changes in cash. The browser can find navigation, focus behavior, overflowing content and controls that fail to refresh.

## User interface evidence

Capture actual states and the actions required to reproduce them. Include an accepted order, a rejected order and a period when a calculation or dataset is unavailable. Treat the server response as the source of truth for display.

---PAGE---

# Order state and fill timing

The order book distinguishes accepted, partially filled, filled, cancelled and rejected outcomes. An order reserves resources when acceptance places future execution at risk of contention. Its remaining quantity controls subsequent fill eligibility. Terminal states cannot acquire new fills. Cancellation releases the remaining reservation after the relevant audit event.

@execution

Buy and sell fill candidates depend on order type, the eligible bar, the liquidity cap and the configured price adjustment. A market order uses the applicable next-bar execution price. A limit bounds the price if its condition is executable. A stop converts after crossing the trigger. A stop-limit adds a price bound to the triggered order. Daily OHLCV bars aggregate a period and leave intrabar event order ambiguous. A rule for same-bar trigger and execution must preserve that ambiguity in reported assumptions.

Check whether buy fills respect the limit after slippage and whether sell fills respect it in the opposite direction. A partially filled order can remain open. Use explicit state transitions and append events when acceptance, trigger, fill, cancellation or an execution rejection affects the order.

---PAGE---

# Accounting and reconciliation

The financial ledger uses integer paise. Whole-share quantities and execution prices define the rounded fill notional. Fees affect the debit or credit. A buy decreases cash and increases positions. A sell increases cash by proceeds net of fees and reduces the holding. Open positions are marked using the latest visible closing price.

A hand calculation provides an independently checkable reference case. Assume initial cash of INR 100,000, one buy of 10 shares at INR 100, and an INR 2 fee. Cash becomes INR 98,998 and the cost basis becomes INR 1,002 when the buy fee is capitalized. A mark of INR 105 gives a position value of INR 1,050, equity of INR 100,048, and unrealized profit of INR 48. Selling all shares at INR 105 with a fee of INR 2 leaves INR 100,046 and realized profit of INR 46. This is an arithmetic illustration with explicitly supplied prices and fees.

Partial sales prorate the available basis and keep the residual position coherent after currency rounding. Holdings, cash movement, order quantities, transaction history and available buying power are checked together after each relevant event.

The accounting invariant is equity equals cash plus marked positions. The simulation also checks that available cash accounts for active reservations and that duplicated bar processing leaves the ledger unchanged.

---PAGE---

# Risk policy and intervention

A pre-trade decision answers whether the order may enter the simulated book under current marks, positions, reservations and policy. A fill-time decision answers whether the planned execution still satisfies controls at the actual modeled price. A gap between the decision mark and a later fill can change concentration, exposure and the cash required.

Policy boundaries express constraints such as a long-only account, maximum order value, position concentration, gross exposure and leverage. Pending orders reserve cash or quantity. Missing or invalid information requires a safe outcome with diagnostic context. Risk checks need fixture cases just below, at and above relevant boundaries.

The kill switch halts new orders and cancels eligible open orders. Existing holdings stay in the account and remain subject to mark changes. A reset is an explicit subsequent action recorded in the audit trail. A stress scenario can show that exposure remains after intervention, which makes stopping new orders and disposing of holdings separate operational decisions.

## Adverse scenarios

Use varied price gaps, low volume, missing marks, exhausted buying power and large orders. For each case record the input event, policy state, expected acceptance or rejection and cash outcome. Repeat after changes to order sizing, pricing or ledger rules.

---PAGE---

# Return measurement and benchmark

A simple return is current equity divided by previous equity minus one. The equity series should incorporate simulated fees, exposure and cash. A log return is the logarithm of the gross simple return when the argument is positive. Compounding simple returns reconstructs cumulative return over the simulated horizon.

A valid comparison aligns dates and start capital and states the benchmark's execution constraints. The benchmark for this study is buy-and-hold executed through the same modeled risk and trading path. If the risk policy limits the benchmark's position size, the resulting control carries that exposure constraint. Report the assumption so a reader can distinguish it from a fully invested published index.

Sharpe, Sortino and Calmar express different relationships between returns and risk. They require adequate denominators, data and declared sampling assumptions. A single Sharpe estimate can be sensitive to serial dependence and sample size. Drawdown describes a peak-to-trough loss as a fraction of an earlier equity peak. Turnover and fees help diagnose net performance differences when gross signals are similar.

## Units

Daily returns are dimensionless fractions. Annualized quantities require a declared convention such as 252 sessions. Report return as a percentage for presentation and preserve numeric fractions at the computational boundary.

---PAGE---

# Chronological out-of-sample protocol

The first 60 percent of the dated observations provides development context, the next 20 percent provides validation, and the final 20 percent is the designated holdout. Parameter selection, simulation assumptions and the test rule are frozen before holdout evaluation. Preliminary indicators can use earlier data available at the split boundary. A fresh trading account at the start of a holdout keeps earlier account outcomes outside the held-out performance measure.

The default experiment fixes a 10/30-bar moving-average crossover, buy-and-hold control, simulated capital, risk policy and fill rules. The primary effect is the mean paired daily net excess return. A benchmark and strategy that cannot be aligned on the same sessions are ineligible for the paired test. Preserve the selected dataset hash, dates, strategy inputs, exposure controls and random seed with the study record.

A changed strategy after viewing the designated holdout is exploratory. Any future confirmatory test needs a newly designated evaluation sample. Hypothesis choice, interval selection and repeated testing affect interpretation even when executable code is unchanged.

## Interpretation

A positive estimate summarizes the simulated sample. The interval and p-value quantify uncertainty under explicitly stated assumptions. The effect can be statistically detectable and operationally immaterial once capital use and fill uncertainty are considered.

---PAGE---

# Hypothesis testing with paired blocks

For each aligned session, subtract benchmark return from strategy return. The one-sided null states that the expected difference is zero or negative. The alternative states that it is positive. The effect size is the arithmetic mean of the observed differences.

@inference

Center the differences around zero to approximate the null at its boundary. Draw consecutive five-bar blocks with replacement and wrap across the sample boundary. Concatenate sampled blocks until each resample matches the original sample length. Estimate the upper-tail p-value from bootstrap means at least as large as the observed effect, with a plus-one correction. Use 4,000 draws and seed 42 in the default protocol. The percentile interval uses uncentered draws and reports both tails.

Blocks preserve dependence within their length. The approximation presumes sufficiently stable dependence, a representative sample and enough distinct blocks. A major regime break or a strategy designed on the same outcomes can undermine inference. Constant differences do not support a variation estimate and receive an explicit degenerate status.

The source procedure is Politis and Romano's circular resampling method for stationary observations. The application fixes its own test statistic and decision rule and tests its implementation against an explicit resampling reference. [Stanford technical report](https://statistics.stanford.edu/technical-reports/circular-block-resampling-procedure-stationary-data)

---PAGE---

# Derivatives and numerical reference cases

A European option exercises at expiry. The Black-Scholes implementation accepts spot, strike, time, volatility, risk-free rate and continuous dividend yield. Its outputs include delta, gamma, theta, vega and rho. The Greeks are local derivatives under fixed other inputs. Vega and rho report a derivative per unit of annual rate. A one-percentage-point change uses one hundredth of that value as a local linear approximation.

The analytical price is compared with a Cox-Ross-Rubinstein tree and the discounted mean of simulated terminal payoffs. The tree uses risk-neutral up and down probabilities. The simulation uses the risk-neutral diffusion, so its sampling interval addresses Monte Carlo error under the same model inputs. Put-call parity checks the discounted forward identity.

@option-example

An implied volatility solver inverts the analytical price on a finite bracket after a no-arbitrage bound check. A smile routine requires comparable observed premiums at a fixed expiry. The reference fixture supplies premiums generated by a model and checks that the solver recovers the specified volatilities.

Sources: Black and Scholes (1973), Merton (1971 working paper), and Cox, Ross and Rubinstein (1979). Links appear in the references.

---PAGE---

# Monte Carlo portfolio risk

The synthetic portfolio simulation applies correlated geometric Brownian motion to initial holdings. It samples successive joint shocks by multiplying independent normal draws by a positive semidefinite correlation factor. Annual physical drifts and volatilities are explicit assumptions. A separate comparison rebalances to the initial target weights at each sampled date under a cost-free assumption.

@simulation-chart

The central bands summarize pointwise path quantiles. They describe the model distribution at each sampled time. A confidence interval for mean terminal value summarizes finite simulation error in the estimated mean. Real economic uncertainty also depends on the drift, correlation and diffusion assumptions.

Value at Risk uses a quantile of terminal loss. Expected shortfall averages the extreme empirical tail with fractional weight at the cutoff. The discrete drawdown statistic measures the worst drop from any earlier sampled peak. Discrete marks can miss fluctuations between observations. Stationary GBM also omits market jumps, liquidity constraints and changing conditional correlations.

---PAGE---

# Portfolio allocation and stress

Portfolio expected return uses weighted asset return assumptions. Portfolio variance includes each asset's variance and the covariance between assets. A positive or negative correlation affects portfolio volatility even when the expected return inputs stay fixed. The analytical workspace computes these values from a named allocation and a validated correlation matrix.

Euler contributions attribute portfolio volatility to each asset's exposure and covariance. Their sum equals portfolio volatility when volatility is positive. Inverse-volatility weights give more initial weight to lower-volatility assets. A risk-budget allocation instead solves for target shares of variance contribution under suitable correlation inputs. Volatility targeting scales risky holdings down and leaves residual cash when the unscaled portfolio exceeds the target.

An instantaneous stress test applies a vector of asset shocks to the selected holdings. For weights of 60 and 40 percent and shocks of negative 20 and negative 10 percent, the first-order portfolio return is negative 16 percent. The value is an arithmetic example. Add a severe correlated shock when demonstrating sensitivity to diversification assumptions.

Allocation models propose weights. Their results remain separate from the account ledger. Changing exposure still requires order generation and an accepted, risk-checked fill.

---PAGE---

# Machine learning as a baseline

The direction experiment predicts whether the next close exceeds the current close. It derives three features using available bars: the latest log return, five-bar summed log return and five-bar return standard deviation. The target is based on the next bar. Lag ordering assigns each target to one chronological partition.

A standard scaler and L2-regularized logistic model fit training observations only. Validation and holdout receive predictions from that frozen pipeline. The training majority class provides a naive comparison. The report gives accuracy and a two-by-two confusion matrix with rows for actual class and columns for predicted class, ordered non-up then up. Standardized coefficients indicate direction and magnitude on the fitted feature scale.

An accuracy improvement has its own limited interpretation. The experiment omits position sizing and costs, and it uses a fixed decision threshold. A single class can dominate a particular market interval. Analysts should retain the class counts, confusion matrix and chronology when comparing outcomes.

## Leakage check

Replace the eligible holdout suffix while leaving prior prices unchanged. Fitted coefficients and pre-holdout metrics must remain unchanged. A changed holdout outcome is expected when the new price sequence changes the next-close target.

---PAGE---

# Persistence and software verification

SQLite persists orders, cash movements, fills, positions, risk policy and audit history. Local transaction boundaries group logically indivisible updates. If a write fails, the transaction should leave the previous state intact. Store order identifiers and event sequencing so audit records can be traced back to an operation. Apply uniqueness controls where idempotency depends on repeated identifiers or bar timestamps.

@database

Unit verification measures an invariant on a small, known input. Integration verification walks through the standard API and verifies persisted state. Browser verification drives the controls a demonstrator will use. Independent verification requires a reviewer to explain how their own calculation or observed outcome was obtained.

Software verification checks defined behavior. It can establish that a case rejects an unsafe order, a ledger reconciles or a scenario is reproducible. Historical performance claims still require a lineage-checked dataset and a separately governed test design.

@independent-execution

---PAGE---

# Evidence and deployment limits

Evidence is tied to a procedure, versioned inputs and the scope of a check. The four rows summarize how those claims should be interpreted in the final demonstration.

| Evidence | Supported interpretation |
| Formula and invariant tests | A named implementation property holds for the tested inputs or references |
| Seeded model simulation | The stated model and parameters yield the reported distribution or scenario |
| Historical backtest | The frozen model applied to specified historical data yields a counterfactual result |
| Independent reproduction | A separate reviewer reproduced a specified calculation or behavior with a recorded method |

@historical-evidence

A daily bar cannot expose order-book queue priority or nanosecond sequencing. Filling against bar data requires assumptions about intrabar liquidity and modeled friction. Historical inputs can have adjustment issues and selection bias. Simulated P&L remains conditional on those data and execution assumptions.

The academic case study concerns a local simulated environment. Availability, compliance, exchange connectivity, production resilience and live strategy economics need separate evidence before making corresponding real-world claims.

---PAGE---

# Threats to validity

The executable strategy assumes observed close data become available before the next-bar execution decision. Publishing corrections or timestamp shifts can invalidate this assumption. A corporate-action discontinuity can dominate returns in a short holdout. A strategy that was developed using the same instrument may also inherit selection bias even when its numeric parameters remain frozen.

The fill model uses OHLCV and bounded liquidity. Market impact, queue priority, trade-level sequencing and inventory finance can materially change realized execution. Gaps and stops require particular care because the order trigger and the executable price can be observed only as an aggregate property of a bar.

Statistical uncertainty includes dependence, sample size and strategy selection. Block resampling approximates one dependence structure and presupposes a reasonably coherent sample. Model risk remains even when the p-value is small. Repeated experiments can raise the chance of a spurious conclusion if selection changes after test outcomes become visible.

## External validity

The paper's direct claims concern the local simulation and the retained evidence. Requirements to support actual trading include licensed inputs, venue-specific execution models, operational and regulatory review, independent validation, controlled deployment and live monitoring. Each involves evidence outside the present academic scope.

---PAGE---

# Offline demonstration and attribution

Before the demonstration, install the dependencies and build the browser assets. Start the local application, select a registered dataset and begin at the observed replay boundary. Inspect the simulated INR 1 crore account. Advance the clock, place an order with auditable terms and view its disposition. Reconcile fills, the position and equity. Submit an adverse case and activate the kill switch. Show what happens to open orders and to the portfolio marks.

The research walkthrough uses the same dataset identifier, settings and dates as the retained artifact. Inspect the strategy and benchmark curves, and explain the primary test statistic. Continue to the Monte Carlo and derivatives workspaces to compare modeled outputs and review assumptions. If the historical artifact is unavailable, the replay and model labs can still demonstrate a clearly labelled synthetic case.

## Reproducibility and disclosure

Source code, academic sources and generated artifacts are kept inside the independent MOSAIC College workspace. The case study uses Codex assistance for implementation, tests, review and document preparation. Commands and their outputs provide evidence for execution. AI-generated text and suggestions carry no evidentiary weight on their own. The project owner is the source of the faculty confirmation.

The archived requirements matrix and integration records indicate which planned capabilities, data and checks had evidence by the checkpoint.

---PAGE---

# References

Doorley, S., Holcomb, S., Klebahn, P., Segovia, K., and Utley, J. (2018). Design Thinking Bootleg. Hasso Plattner Institute of Design at Stanford. [Stanford d.school](https://dschool.stanford.edu/tools/design-thinking-bootleg)

Black, F., and Scholes, M. (1973). The Pricing of Options and Corporate Liabilities. Journal of Political Economy, 81(3), 637-654. [Journal of Political Economy](https://www.journals.uchicago.edu/doi/10.1086/260062)

Merton, R. C. (1971). Theory of Rational Option Pricing. Sloan School of Management Working Paper 574-71. MIT. [MIT Libraries](https://dspace.mit.edu/entities/publication/6e05a2fa-478f-41e6-9e69-a06532002236)

Cox, J. C., Ross, S. A., and Rubinstein, M. (1979). Option Pricing: A Simplified Approach. Journal of Financial Economics, 7(3), 229-263. [Journal of Financial Economics](https://www.sciencedirect.com/science/article/pii/0304405X79900151)

Markowitz, H. (1952). Portfolio Selection. Journal of Finance, 7(1), 77-91. [Journal of Finance](https://onlinelibrary.wiley.com/doi/abs/10.1111/j.1540-6261.1952.tb01525.x)

Acerbi, C., and Tasche, D. (2002). On the Coherence of Expected Shortfall. Journal of Banking & Finance, 26(7), 1487-1503. [Journal of Banking & Finance](https://www.sciencedirect.com/science/article/abs/pii/S0378426602002832)

Politis, D. N., and Romano, J. P. (1991). A Circular Block-Resampling Procedure for Stationary Data. Department of Statistics, Stanford University technical report. [Stanford University](https://statistics.stanford.edu/technical-reports/circular-block-resampling-procedure-stationary-data)

scikit-learn developers. Common Pitfalls and Recommended Practices. Section on data leakage. [scikit-learn documentation](https://scikit-learn.org/stable/common_pitfalls.html#data-leakage)

MOSAIC College. Faculty approval record, revised academic methodology, system contracts, quantitative laboratory specification, test fixtures and project verification records. Project repository documents accompanying this paper.

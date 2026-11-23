# Viva preparation

## Demonstration order

1. Open the command workspace and identify the account's INR 1 crore simulated initial capital and data provenance.
2. Start or step replay. Show the last visible bar and explain why an order submitted after its close cannot execute against its earlier opening price.
3. Submit a small order and advance replay to an eligible bar. Trace the status, fill and cash ledger.
4. Submit an outsized order and read the rejection reason. Activate the kill switch and inspect any open orders and existing positions.
5. Run the frozen study settings for the chosen dataset. Examine the benchmark, date split, effect size, interval and evidence type.
6. Open the derivatives and Monte Carlo laboratories. Compare the option valuation methods and explain the portfolio fan chart and tail measures.

## Questions and answers

| Question | What to explain |
| --- | --- |
| How does the project satisfy Design Thinking? | Internal workflow walkthroughs identified causal timing, risk decisions and reconciliation failures. The prototype converted each into an explicit acceptance condition and retested affected workflows after design changes. |
| What was the approved academic adaptation? | The project owner confirmed faculty approval to validate through engineering and statistical work. Refer to the owner confirmation and the four-subject methodology. |
| Why a modular monolith? | A small local prototype benefits from one place to transact state. Explicit Python modules keep the data, execution, analytics and presentation responsibilities traceable. |
| How are Python and Web Technology used? | Python implements the replay, trading state and numerical functions. TypeScript and React operate the desk through JSON requests to FastAPI. |
| Where does look-ahead bias arise? | Using today's close to buy earlier at today's open gives a strategy data it could never have known. The observed close is available to decisions before the next eligible bar. |
| Why does the system use integer paise? | Cash, fees, cost basis and transaction sums reconcile at precise currency increments. Floating point remains useful for numerical model calculations. |
| How does the kill switch affect a holding? | It stops new orders and cancels eligible pending orders. Holdings still move with marks. Liquidation would require a separate controlled action. |
| How can an accepted order fail at fill time? | A later executable price can increase concentration or cash requirements. The engine rechecks the policy with the applicable fill assumptions. |
| What does the holdout establish? | It measures a frozen simulated strategy on a later window. Its evidentiary value depends on source lineage, execution assumptions and whether model choices preceded observation. |
| Why pair the strategy and benchmark? | Pairing compares the two outcomes on the same session and keeps common market movements in the comparison. Risk constraints and friction apply to both accounts. |
| Why sample blocks? | Contiguous observations preserve short-range serial dependence within the selected block length. The approximation depends on the degree of nonstationarity and the number of blocks. |
| What does a p-value mean here? | Under the centered resampling model it estimates the upper-tail frequency of a mean at least as large as the sampled effect. Live profitability requires separate live evidence. |
| How do VaR and expected shortfall differ? | VaR marks the specified loss quantile. Expected shortfall averages the loss tail above that confidence level, including fractional mass at the cutoff. |
| How does the option calculation get checked? | Compare known Black-Scholes cases, finite-difference Greeks, an independently hand-computed one-step tree, the multi-step price, and Monte Carlo sampling error. |
| Which results are independently reproduced? | Cite only checks with a separate recorded calculation or repeat execution. The independent trading fixture covers selected accounting and risk invariants and reports the scope with its output. |
| How is AI assistance disclosed? | The paper and repository record assistance with software implementation, test design, independent computational review and document generation. Evidence derives from recorded commands, inputs and outputs. |

## Reference checks to have available

- Partial buy fills of 6 and 4 shares followed by sales of 3 and 7 shares produce a hand-computed realized gain of 5,179 paise in the independent fixture.
- A purchase around INR 20,000 passes a 25% concentration limit in the same INR 100,000 fixture. A gap that increases the expected exposure to INR 40,000 triggers fill-time rejection.
- For the model call case with INR 100 spot and strike, one year to expiry, 5% rate, 20% volatility, and zero dividend yield, the analytical value is approximately INR 10.4506 per unit. The research paper includes the seeded comparison.
- In the allocation illustration, 60/40 weights subjected to shocks of -20% and -10% yield a -16% instantaneous portfolio move.

The fixtures in this guide are synthetic or analytical reference cases. Keep any historical return estimate with the named study artifact, date range, frozen assumptions and source fingerprint.

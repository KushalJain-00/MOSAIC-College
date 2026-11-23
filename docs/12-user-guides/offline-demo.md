# Offline desk demonstration

Install dependencies and build the desk before disconnecting from the internet. Use the launch commands in the [README](../../README.md). The site, currency formatting, font and chart rendering are local. The [scripted demo](../../scripts/demo.py) runs the same API without a browser or a network connection.

| Step | Workspace | Evidence to show |
| --- | --- | --- |
| 1 | Command Center | Select MOS-50 and open a new session. The account begins with ₹1 crore and the dataset is labeled synthetic. |
| 2 | Trading Desk | Buy a small quantity at market. In Orders, inspect the accepted state before advancing one bar. Step and open Fills. |
| 3 | Trading Desk | Compare the fill fee, the position mark, and unrealized P&L. Sell part of the position and step again. |
| 4 | Risk Command Center | Run the −15% price shock. Return to Trading Desk and place another order while replay is paused. Activate the kill switch and inspect the canceled and rejected orders in the order journal. |
| 5 | Risk Command Center | Re-enable the gate when allowed. Existing holdings are marked throughout. |
| 6 | Strategy Lab | Apply buy and hold in a fresh session. Step once for the signal and accepted order. Step again for the next-bar execution. |
| 7 | Backtesting | Run the 10/30 moving-average setup. Inspect train, validation and holdout. Export the JSON, including the net-return comparison and inference status. |
| 8 | Monte Carlo Lab | Run the default seeded portfolio simulation. Compare the mean uncertainty interval with the distribution of terminal losses. |
| 9 | Derivatives Lab | Price the default one-year European call. Compare Black–Scholes, CRR and seeded Monte Carlo. |
| 10 | Data Operations and System | View dataset provenance, open prior replay sessions and export the ledger. |

Replay start, pause, speed and single-step use the server's virtual clock. New session creates a new book. If an authorized Indian-equity dataset is available, follow the [historical protocol](../07-strategy-backtesting/historical-protocol.md), supply the manifest at launch, and select that dataset. Interactive historical experiments are exploratory unless performed under the frozen protocol.

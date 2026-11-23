# Synthetic holdout experiment

The [demo evidence](../../artifacts/evidence/demo.json) records three predefined synthetic market scenarios. Each evaluation uses a 10/30-bar crossover, ₹1 crore per segment, identical modeled execution and risk limits for both accounts, 60/20/20 chronological segmentation, and 63 paired daily holdout returns. The matched baseline is constrained buy-and-hold. Seeds, dataset hashes, model versions and fees are in the record.

| Synthetic market | Seed | Strategy holdout return | Benchmark holdout return | Bootstrap p-value |
| --- | ---: | ---: | ---: | ---: |
| Mixed | 42 | 4.94% | 4.94% | Unavailable due to constant excess returns |
| Shock | 17 | 0.79% | 1.17% | 0.7511 |
| Bear | 24 | 1.12% | −0.84% | 0.1582 |

Neither nondegenerate simulation rejected the null of nonpositive mean excess return at 5%. The mixed scenario produced identical paired returns, so a confidence interval and p-value were unavailable. This experiment checks that the pipeline records unfavorable, inconclusive and undefined outcomes. The [separate historical protocol](../07-strategy-backtesting/historical-protocol.md) governs a primary study once an authorized dataset is available.

Run `python scripts/demo.py` from the project root to regenerate the report. New runs receive new record IDs. The same frozen source versions, execution settings and seeds reproduce the numerical results.

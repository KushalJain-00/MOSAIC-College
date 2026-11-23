# Historical holdout evaluation

Status on 24 November 2026. A historical dataset with verified replay rights is pending. The completed CSV and manifest checks use generated fixture rows.

## Source and replay rights

The official NSE equity archive lists daily OHLC and volume, and NSE identifies these fields as available for research under its sharing framework. NSE's website terms separately prohibit use of website data for virtual trading or simulations and prohibit systematic automated collection. This project requires a separate grant for those uses before replaying NSE observations. A downstream mirror can grant rights to its software or formatting. Exchange data carries separate terms. [NSE equity archive](https://www.nseindia.in/report-detail/eq_security), [NSE research data list](https://nsearchives.nseindia.com/web/sites/default/files/inline-files/Data%20list%20under%20NSE%20Data%20Sharing%20Policy%20for%20Research%20and%20Analysis_20250728.pdf), [NSE website terms](https://www.nseindia.in/static/nse-terms-of-use), [TejHQ data terms](https://tejhq.dev/data-terms)

Accept a local export from a provider or institution whose grant covers historic storage, coursework and the proposed simulated evaluation. Ask a licensed vendor or the exchange for the specific use rights if they are unclear. BSE documents a separate historical-data product for research, risk analysis and backtesting. Confirm access and use terms for the actual files before choosing that route. [BSE data products](https://www.bseindia.com/downloads1/Information_Products_Pricing_Sheet.pdf)

Choose one Indian-listed cash equity in INR with at least 250 daily bars. Before viewing strategy outcomes, use listing history, liquidity and calendar coverage to freeze the ticker, date range and an acceptable adjustment policy. Keep the file protected according to the grant. Check session dates against a provider or exchange calendar, including special sessions. Record suspensions and gaps without filling them with fabricated prices. Document each split, bonus, dividend and symbol change. When the simulator lacks the necessary adjustment or cash-flow logic, select a documented suitable window with no split or bonus discontinuities and report any omitted dividend effect. Exclude date windows based on these data rules before checking strategy performance.

## Offline import

The NSE normalizer accepts locally supplied security-wise export files with the columns `Symbol`, `Series`, `Date`, `Open Price`, `High Price`, `Low Price`, `Close Price` and `Total Traded Quantity`. It uses only `EQ` rows for the selected ticker and accepts ISO dates or dates such as `24-Nov-2023`. The command converts session dates to a declared local availability cut-off, validates candles and rejects duplicate sessions across input files. `23:59:59` is an example for a same-day end-of-day export. Use a different documented cut-off or supply exact timestamps in canonical CSV when appropriate. [NSE table fields](https://www.nseindia.in/historical/price-and-volume-data-per-security)

```sh
python -m scripts.import_nse data/historical/authorized-export.csv \
  --symbol TICKER --version 'PROVIDER-RELEASE' --retrieved 'YYYY-MM-DD' \
  --availability-local '23:59:59' \
  --adjustment 'Actual corporate-action treatment' \
  --rights 'Actual provider authorization and scope' \
  --session-calendar data/historical/expected-sessions.txt \
  --output-dir data/historical/approved-study
```

The optional session calendar is a list of expected `YYYY-MM-DD` dates in the frozen dataset, one per line. The generated provenance JSON preserves the raw input hashes, normalized file hash, dataset hash, retrieval date, timestamp assumption and calendar check when supplied. For another provider, prepare canonical CSV and a manifest directly. Preserve raw and normalized hashes separately. [Canonical schema and manifest](../../data/historical/README.md)

Start the API with `MOSAIC_HISTORICAL_MANIFEST=data/historical/approved-study/manifest.json`. Select the historical dataset by its exact fingerprint in the dataset catalog. Run the same test and risk controls used for synthetic replay. The browser and API mark freely configurable runs as exploratory, including runs on the historical final segment.

## Fixed evaluation design

1. Freeze a long-only 10-session and 30-session simple moving-average crossover and the same-instrument buy-and-hold baseline. Record the freeze timestamp, software versions, code revision, input hashes, split boundaries, trading costs, starting capital, execution assumptions, risk policy and the seed before making any final comparison. The ₹1 crore accounts start in cash in each segment. The baseline uses the same constraints and trading costs. Both signal from observed closes and execute beginning with the next bar.
2. Split in chronological order into 60% training, 20% validation and 20% final holdout. Keep the full export with the reviewer or data custodian until the freeze. Use a separate truncated manifest or the synthetic dataset to verify pipeline behavior during development. Each segment starts with a fresh cash book and may use earlier bars to warm an indicator. If the final bars were already exposed during exploratory use, freeze a different untouched period and report the original exposure.
3. Pair net daily strategy and benchmark equity returns from the final holdout by session. Test whether the mean excess return exceeds zero. Prespecify a one-sided centered circular block bootstrap with block length 5, 4,000 draws, seed 42 and significance 0.05. Report an effect estimate, two-sided 95% percentile interval, p-value, observation count and test status. The test requires at least 30 paired observations and variation in the paired differences. Report an unavailable result if those conditions fail. [Paired bootstrap method and assumptions](../05-probability-statistics/model-specification.md#paired-hypothesis-test)
4. Load the full manifest once the design is frozen and match the API dataset hash to the recorded fingerprint. Submit the frozen configuration once and preserve its resulting run ID and payload alongside the freeze record. Report both equity curves, drawdowns, costs, all fills, total returns and benchmark comparison for all segments. Keep negative and inconclusive findings. Use provider terms to determine which derived findings can appear in submitted files. A second reviewer should rerun the frozen version and confirm the dataset hash, timestamps, arithmetic and result within an explicit tolerance. Record the reviewer and command with the evidence.

Daily OHLCV leaves the within-session sequence and order book unobserved. The modeled spread, slippage, fees and volume participation make the execution estimates conditional on those assumptions. A single selected equity and holdout window limit the conclusions. Statistical inference concerns this paired historical experiment and can be affected by nonstationarity and sample choice.

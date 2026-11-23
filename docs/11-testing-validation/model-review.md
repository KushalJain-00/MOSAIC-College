# Independent numerical review

On 24 November 2026, the market-data and research agent reviewed the laboratory implementation written by the quantitative-labs agent. The review independently reproduced numerical results from specified model inputs. The cases establish agreement for these inputs within this project review.

From the repository root, run the following with the project development dependencies installed. The review used Python 3.14.10 and SciPy 1.18.1. SciPy is installed through the quantitative dependencies.

```sh
python -m scripts.reproduce_model_review
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q tests/test_labs.py tests/test_market_research.py
```

## Option prices

The script calculates discounted expected payoffs by SciPy quadrature over the standard normal density. The numerical integral starts or ends at the standardized exercise boundary and extends to 14 standard deviations on the payoff side. It also computes a five-step tree price from terminal node payoffs and binomial probabilities. The case inputs include a negative interest rate and positive dividend yields. Each row is evaluated for a call and a put.

| Spot (₹) | Strike (₹) | Time (years) | Interest rate | Volatility | Dividend yield |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 98 | 100 | 0.35 | −0.07 | 0.74 | 0.04 |
| 120 | 80 | 2.10 | 0.08 | 0.15 | 0.06 |
| 72 | 84 | 0.50 | 0.05 | 0.28 | 0.02 |

All six Black–Scholes comparisons met the ₹1 × 10⁻⁹ absolute tolerance. The maximum absolute difference was ₹4.26 × 10⁻¹⁴. The six CRR comparisons met the same tolerance, with a maximum absolute difference of ₹4.62 × 10⁻¹⁴.

## Motionless portfolio

The review reproduced a false probability of loss of 1 caused by floating-point aggregation when a ₹100 portfolio with weights 0.34 and 0.66 stayed constant. Both assets used zero drift and volatility over one step. The check uses 100 paths and seed 42. After the lab owner corrected the aggregation, the review reproduced an exact ₹100 terminal value and zero loss probability, Value at Risk, expected shortfall and maximum drawdown. The combined lab and market-data suites passed 49 cases on rerun.

These results verify analytical calculations and synthetic boundary conditions. Historical simulation outcomes and externally validated claims require their own evidence. [Reproduction script](../../scripts/reproduce_model_review.py)

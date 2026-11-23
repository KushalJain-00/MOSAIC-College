import json
import math

import numpy as np
import pytest

from packages.quant.labs import (
    _empirical_tail,
    binomial_option_price,
    black_scholes,
    implied_volatility,
    ml_direction_experiment,
    option_analysis,
    paired_benchmark_test,
    portfolio_analysis,
    portfolio_simulation,
    volatility_smile,
)


def test_black_scholes_reference_prices_and_greeks():
    call = black_scholes(100, 100, 1, 0.05, 0.20)
    put = black_scholes(100, 100, 1, 0.05, 0.20, option_type="put")
    assert call["price"] == pytest.approx(10.450583572185565)
    assert put["price"] == pytest.approx(5.573526022256971)
    assert call["greeks"] == pytest.approx({
        "delta": 0.6368306511756191, "gamma": 0.018762017345846895,
        "theta": -6.414027546438197, "vega": 37.52403469169379, "rho": 53.232481545376345,
    })


@pytest.mark.parametrize("option_type", ["call", "put"])
def test_greeks_match_finite_differences_with_yield_and_negative_rate(option_type):
    inputs = {
        "spot": 112, "strike": 100, "years": 0.65, "rate": -0.02, "volatility": 0.32,
        "dividend_yield": 0.025, "option_type": option_type,
    }
    base = black_scholes(**inputs)
    for key, greek, sign in (
        ("spot", "delta", 1), ("years", "theta", -1),
        ("rate", "rho", 1), ("volatility", "vega", 1),
    ):
        step = 1e-5
        upper = black_scholes(**{**inputs, key: inputs[key] + step})["price"]
        lower = black_scholes(**{**inputs, key: inputs[key] - step})["price"]
        assert base["greeks"][greek] == pytest.approx(sign * (upper - lower) / (2 * step), rel=1e-7)
    step = 0.01
    upper = black_scholes(**{**inputs, "spot": inputs["spot"] + step})["price"]
    lower = black_scholes(**{**inputs, "spot": inputs["spot"] - step})["price"]
    assert base["greeks"]["gamma"] == pytest.approx(
        (upper - 2 * base["price"] + lower) / step**2, rel=1e-6
    )


def test_expiry_and_forward_kink_have_undefined_delta_at_strike():
    expired = black_scholes(100, 90, 0, 0.05, 0.20)
    assert expired == {"price": 10, "greeks": {"delta": 1, "gamma": 0, "theta": None, "vega": 0, "rho": 0}}
    kink = black_scholes(100, 100, 1, 0, 0)
    assert kink["price"] == 0
    assert all(greek is None for greek in kink["greeks"].values())
    assert black_scholes(100, 90, 1, 0.03, 0)["price"] == pytest.approx(100 - 90 * math.exp(-0.03))


@pytest.mark.parametrize("option_type", ["call", "put"])
def test_implied_volatility_round_trip_and_bounds(option_type):
    selected = black_scholes(110, 100, 0.75, 0.06, 0.30, 0.02, option_type)
    assert implied_volatility(selected["price"], 110, 100, 0.75, 0.06, 0.02, option_type) == pytest.approx(0.30)
    with pytest.raises(ValueError, match="no-arbitrage"):
        implied_volatility(1_000, 110, 100, 0.75, 0.06, 0.02, option_type)
    with pytest.raises(ValueError, match="at expiry"):
        implied_volatility(10, 110, 100, 0, 0.06, 0.02, option_type)


def test_crr_one_step_and_convergence():
    one_step = binomial_option_price(100, 100, 1, 0, math.log(1.25), steps=1)
    assert one_step == pytest.approx(25 * (1 - 0.8) / (1.25 - 0.8))
    tree = binomial_option_price(100, 100, 1, 0.05, 0.20, 0.025, steps=1_000)
    analytic = black_scholes(100, 100, 1, 0.05, 0.20, 0.025)["price"]
    assert tree == pytest.approx(analytic, abs=0.004)


def test_crr_log_nodes_handle_extreme_states_and_degenerate_step_probability():
    price = binomial_option_price(100, 100, 50, 0.04, 5, steps=2_000)
    assert price == pytest.approx(100, abs=1e-8)
    assert binomial_option_price(100, 100, 1, 1, 1, steps=1) == pytest.approx(100 * (1 - math.exp(-1)))


def test_volatility_smile_recovers_caller_supplied_model_prices():
    strikes = [90, 100, 110]
    volatilities = [0.25, 0.20, 0.23]
    prices = [black_scholes(100, strike, 1, 0.05, vol)["price"]
              for strike, vol in zip(strikes, volatilities, strict=True)]
    smile = volatility_smile(spot=100, years=1, rate=0.05, strikes=strikes, observed_prices=prices)
    assert [point["implied_volatility"] for point in smile] == pytest.approx(volatilities)


def test_option_report_lower_step_warning_and_seeded_model_check():
    inputs = dict(spot=100, strike=105, years=1, rate=0.05, volatility=0.22, dividend_yield=0.02)
    report = option_analysis(**inputs, seed=87, paths=40_000)
    assert report == option_analysis(**inputs, seed=87, paths=40_000)
    assert report["put_call_parity"]["residual"] == pytest.approx(0, abs=1e-12)
    assert report["monte_carlo"]["price"] == pytest.approx(
        report["price"], abs=5 * report["monte_carlo"]["standard_error"]
    )
    assert report["spot_scenarios"][0]["pnl_per_option"] < 0
    warning = option_analysis(**{**inputs, "volatility": 0.001}, steps=1)
    assert warning["binomial_price"] is None
    assert "risk-neutral probability" in warning["binomial_diagnostic"]
    json.dumps(report, allow_nan=False)


def test_portfolio_covariance_euler_contributions_and_stress():
    report = portfolio_analysis(
        weights=(0.6, 0.4), expected_returns=(0.10, 0.05), volatilities=(0.2, 0.1),
        correlation=((1.0, 0.5), (0.5, 1.0)), shocks=(-0.2, -0.1), volatility_target=0.1,
    )
    assert report["expected_return"] == pytest.approx(0.08)
    assert report["volatility"] == pytest.approx(math.sqrt(0.6**2 * 0.2**2 + 0.4**2 * 0.1**2 + 0.0048))
    assert sum(report["risk_contributions"]) == pytest.approx(report["volatility"])
    assert report["stress_return"] == pytest.approx(-0.16)
    assert report["inverse_volatility_weights"] == pytest.approx([1 / 3, 2 / 3])
    assert sum(report["volatility_target_weights"]) + report["volatility_target_cash_weight"] == pytest.approx(1)


def test_portfolio_supports_singular_correlation_and_rejects_indefinite_matrix():
    inputs = dict(weights=(0.5, 0.5), expected_returns=(0, 0), volatilities=(0.2, 0.2), shocks=(0, 0))
    zero_risk = portfolio_analysis(**inputs, correlation=((1, -1), (-1, 1)))
    assert zero_risk["volatility"] == pytest.approx(0, abs=1e-12)
    assert zero_risk["risk_contributions"] is None
    assert zero_risk["risk_budget_weights"] is None
    with pytest.raises(ValueError, match="positive semidefinite"):
        portfolio_analysis(
            weights=(0.25, 0.25, 0.50), expected_returns=(0, 0, 0), volatilities=(0.2, 0.2, 0.2),
            correlation=((1, 0.9, 0.9), (0.9, 1, -0.9), (0.9, -0.9, 1)), shocks=(0, 0, 0),
        )


def test_risk_budget_weights_reproduce_requested_risk_shares():
    inputs = dict(
        expected_returns=(0.1, 0.05, 0.03), volatilities=(0.3, 0.1, 0.2),
        correlation=((1, 0.3, 0.1), (0.3, 1, 0.6), (0.1, 0.6, 1)),
        shocks=(-0.1, -0.05, 0), risk_budgets=(0.5, 0.2, 0.3),
    )
    proposed = portfolio_analysis(**inputs, weights=(0.30, 0.30, 0.40))["risk_budget_weights"]
    assert sum(proposed) == pytest.approx(1)
    checked = portfolio_analysis(**inputs, weights=proposed)
    assert np.array(checked["risk_contributions"]) / checked["volatility"] == pytest.approx(inputs["risk_budgets"])


def test_portfolio_simulation_seed_tail_and_closed_form_reference():
    inputs = dict(weights=(1,), drifts=(0.04,), volatilities=(0.2,), correlation=((1,),),
                  initial_value=100, paths=8_000, steps=12, seed=21)
    report = portfolio_simulation(**inputs)
    assert report == portfolio_simulation(**inputs)
    assert report["mean_terminal_value"] == pytest.approx(100 * math.exp(0.04), abs=1)
    assert report["mean_terminal_value"] == pytest.approx(report["mean_terminal_value_rebalanced"])
    assert report["loss_expected_shortfall"] >= report["loss_var"]
    assert report["path_bands"]["median"][0] == 100
    assert len(report["example_paths"]) == 6
    assert sum(report["return_histogram"]["counts"]) == 8_000
    json.dumps(report, allow_nan=False)


def test_deterministic_portfolio_and_fractional_empirical_tail():
    report = portfolio_simulation(
        weights=(1,), drifts=(-0.1,), volatilities=(0,), correlation=((1,),),
        initial_value=100, steps=5, paths=100,
    )
    terminal = 100 * math.exp(-0.1)
    assert report["mean_confidence_interval"] == pytest.approx([terminal, terminal])
    assert report["loss_var"] == pytest.approx(100 - terminal)
    assert report["loss_expected_shortfall"] == pytest.approx(100 - terminal)
    assert report["mean_max_drawdown"] == pytest.approx(1 - terminal / 100)
    assert report["probability_of_loss"] == 1
    assert _empirical_tail(np.array([-5, 4, 4, 10]), 0.625) == pytest.approx((4, 12 / 1.5))


def test_motionless_portfolio_has_exactly_zero_loss_and_drawdown():
    report = portfolio_simulation(
        initial_value=100, weights=(0.34, 0.66), drifts=(0, 0),
        volatilities=(0, 0), steps=3, paths=100,
    )
    assert report["mean_terminal_value"] == report["mean_terminal_value_rebalanced"] == 100
    assert report["probability_of_loss"] == report["loss_var"] == report["loss_expected_shortfall"] == 0
    assert report["mean_max_drawdown"] == 0


def test_block_bootstrap_agrees_with_direct_circular_sampling_including_remainder():
    benchmark = np.linspace(-0.02, 0.02, 31)
    strategy = benchmark + np.sin(np.arange(31)) * 0.006 + 0.0004
    report = paired_benchmark_test(strategy, benchmark, block_length=5, draws=300, seed=23)
    differences = strategy - benchmark
    centered = differences - differences.mean()
    starts = np.random.default_rng(23).integers(0, len(differences), size=(300, 7, 1))
    indices = ((starts + np.arange(5)) % len(differences)).reshape(300, 35)[:, :31]
    deviations = centered[indices].mean(axis=1)
    assert report["mean_difference"] == pytest.approx(differences.mean())
    assert report["p_value"] == pytest.approx((1 + sum(deviations >= differences.mean())) / 301)
    assert report["confidence_interval"] == pytest.approx(
        np.quantile(differences.mean() + deviations, [0.025, 0.975])
    )


def test_inference_handles_positive_negative_and_degenerate_samples():
    benchmark = np.zeros(80)
    strategy = .005 + 0.001 * np.cos(np.arange(80))
    positive = paired_benchmark_test(strategy, benchmark, draws=120)
    negative = paired_benchmark_test(-strategy, benchmark, draws=120)
    equal = paired_benchmark_test(benchmark, benchmark, draws=120)
    aligned = np.linspace(-0.02, 0.02, 80)
    constant_excess = paired_benchmark_test(aligned + 0.005, aligned, draws=120)
    assert positive["reject_null"] is True
    assert negative["reject_null"] is False
    assert equal["status"] == "degenerate_sample" and equal["p_value"] is None
    assert constant_excess["status"] == "degenerate_sample" and constant_excess["p_value"] is None
    with pytest.raises(ValueError, match="at least 30"):
        paired_benchmark_test(strategy[:10], benchmark[:10])


def test_ml_experiment_is_chronological_and_standardized_on_training_only():
    close = 100 * np.exp(np.cumsum(np.random.default_rng(52).normal(0, 0.01, size=150)))
    first = ml_direction_experiment(close)
    changed = close.copy()
    start = first["partitions"]["holdout"]["first_target_close_index"]
    changed[start:] *= np.exp(np.linspace(0.1, 1.0, len(close) - start))
    second = ml_direction_experiment(changed)
    assert first["standardized_coefficients"] == second["standardized_coefficients"]
    for phase in ("train", "validation"):
        assert first["partitions"][phase] == second["partitions"][phase]
    assert first["partitions"]["train"]["last_target_close_index"] < first["partitions"]["validation"]["first_target_close_index"]
    assert first["partitions"]["validation"]["last_target_close_index"] == start - 1
    assert first["holdout_predictions"] != second["holdout_predictions"]
    json.dumps(first, allow_nan=False)

"""Numerical research models. Monetary accounting stays in the trading engine."""

from __future__ import annotations

import math
from collections.abc import Sequence
from statistics import NormalDist

import numpy as np


def _bounded(value: float, name: str, lower: float, upper: float) -> float:
    if not math.isfinite(value) or not lower <= value <= upper:
        raise ValueError(f"{name} must be finite and between {lower} and {upper}")
    return float(value)


def _integer(value: int, name: str, lower: int, upper: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not lower <= value <= upper:
        raise ValueError(f"{name} must be an integer between {lower} and {upper}")
    return value


def _rng(seed: int) -> np.random.Generator:
    return np.random.Generator(np.random.PCG64(_integer(seed, "seed", 0, 2**63 - 1)))


def _vector(values: Sequence[float], name: str, limit: int = 12) -> np.ndarray:
    vector = np.asarray(values, dtype=float)
    if vector.ndim != 1 or not 1 <= len(vector) <= limit or not np.isfinite(vector).all():
        raise ValueError(f"{name} must contain between 1 and {limit} finite values")
    return vector


def _normal_cdf(value: float) -> float:
    return 0.5 * math.erfc(-value / math.sqrt(2))


def _normal_pdf(value: float) -> float:
    return math.exp(-0.5 * value**2) / math.sqrt(2 * math.pi)


def _option_parameters(spot, strike, years, rate, volatility, dividend_yield, option_type):
    for value, name, lower, upper in (
        (spot, "spot", 1e-12, 1e12),
        (strike, "strike", 1e-12, 1e12),
        (years, "years", 0, 50),
        (rate, "rate", -1, 1),
        (volatility, "volatility", 0, 5),
        (dividend_yield, "dividend_yield", 0, 1),
    ):
        _bounded(value, name, lower, upper)
    if 0 < years < 1e-8 or 0 < volatility < 1e-8:
        raise ValueError("positive years and volatility must be at least 1e-8")
    if option_type not in {"call", "put"}:
        raise ValueError("option_type must be call or put")


def _black_scholes(spot, strike, years, rate, volatility, dividend_yield, option_type):
    direction = 1 if option_type == "call" else -1
    spot_discount = math.exp(-dividend_yield * years)
    strike_discount = math.exp(-rate * years)
    forward_spot = spot * spot_discount
    forward_strike = strike * strike_discount
    if years == 0 or volatility == 0:
        exercise_value = direction * (forward_spot - forward_strike)
        kink = math.isclose(forward_spot, forward_strike, rel_tol=1e-14)
        delta = None if kink else direction * spot_discount * (exercise_value > 0)
        theta = None if kink or years == 0 else direction * (
            dividend_yield * forward_spot - rate * forward_strike
        ) * (exercise_value > 0)
        rho = 0.0 if years == 0 else (
            None if kink else direction * years * forward_strike * (exercise_value > 0)
        )
        return {
            "price": max(0.0, exercise_value),
            "greeks": {
                "delta": delta, "gamma": None if kink else 0.0, "theta": theta,
                "vega": None if kink and years > 0 else 0.0, "rho": rho,
            },
        }

    root_time = math.sqrt(years)
    d1 = (
        math.log(spot) - math.log(strike) + (rate - dividend_yield + volatility**2 / 2) * years
    ) / (volatility * root_time)
    d2 = d1 - volatility * root_time
    density = _normal_pdf(d1)
    cdf1 = _normal_cdf(direction * d1)
    cdf2 = _normal_cdf(direction * d2)
    price = direction * (forward_spot * cdf1 - forward_strike * cdf2)
    return {
        "price": max(0.0, price),
        "greeks": {
            "delta": direction * spot_discount * cdf1,
            "gamma": spot_discount * density / (spot * volatility * root_time),
            "theta": -forward_spot * density * volatility / (2 * root_time) + direction * (
                dividend_yield * forward_spot * cdf1 - rate * forward_strike * cdf2
            ),
            "vega": forward_spot * density * root_time,
            "rho": direction * forward_strike * years * cdf2,
        },
    }


def black_scholes(
    spot: float, strike: float, years: float, rate: float, volatility: float,
    dividend_yield: float = 0, option_type: str = "call",
) -> dict:
    """Price a European contract and return raw derivatives in annual units."""
    parameters = (spot, strike, years, rate, volatility, dividend_yield, option_type)
    _option_parameters(*parameters)
    return _black_scholes(*parameters)


def implied_volatility(
    observed_price: float, spot: float, strike: float, years: float, rate: float,
    dividend_yield: float = 0, option_type: str = "call",
) -> float:
    """Invert Black–Scholes on the volatility interval [0, 5]."""
    _option_parameters(spot, strike, years, rate, 0, dividend_yield, option_type)
    if years == 0:
        raise ValueError("implied volatility is undefined at expiry")
    discounted_spot = spot * math.exp(-dividend_yield * years)
    discounted_strike = strike * math.exp(-rate * years)
    upper_bound = discounted_spot if option_type == "call" else discounted_strike
    lower_price = _black_scholes(spot, strike, years, rate, 0, dividend_yield, option_type)["price"]
    if not math.isfinite(observed_price) or not lower_price <= observed_price < upper_bound:
        raise ValueError("observed_price must satisfy the European no-arbitrage bounds")
    if observed_price == lower_price:
        return 0.0

    low, high = 0.0, 5.0
    high_price = _black_scholes(spot, strike, years, rate, high, dividend_yield, option_type)["price"]
    if observed_price > high_price:
        raise ValueError("observed_price requires volatility beyond the solver interval")
    for _ in range(60):
        midpoint = (low + high) / 2
        price = _black_scholes(spot, strike, years, rate, midpoint, dividend_yield, option_type)["price"]
        if price < observed_price:
            low = midpoint
        else:
            high = midpoint
    return (low + high) / 2


def volatility_smile(
    *, spot: float, years: float, rate: float, strikes: Sequence[float],
    observed_prices: Sequence[float], dividend_yield: float = 0, option_type: str = "call",
) -> list[dict]:
    """Recover implied volatility from caller-supplied prices at a common expiry."""
    strikes = _vector(strikes, "strikes", 100)
    prices = _vector(observed_prices, "observed_prices", 100)
    if len(strikes) != len(prices) or np.any(np.diff(strikes) <= 0):
        raise ValueError("supply one observed price per strictly increasing strike")
    return [
        {
            "strike": float(strike), "observed_price": float(price),
            "implied_volatility": implied_volatility(price, spot, strike, years, rate, dividend_yield, option_type),
        }
        for strike, price in zip(strikes, prices, strict=True)
    ]


def binomial_option_price(
    spot: float, strike: float, years: float, rate: float, volatility: float,
    dividend_yield: float = 0, option_type: str = "call", *, steps: int = 200,
) -> float:
    """Cox–Ross–Rubinstein European price with continuous dividend yield."""
    parameters = (spot, strike, years, rate, volatility, dividend_yield, option_type)
    _option_parameters(*parameters)
    _integer(steps, "steps", 1, 2_000)
    if years == 0 or volatility == 0:
        return _black_scholes(*parameters)["price"]
    dt = years / steps
    up_log = volatility * math.sqrt(dt)
    growth_log = (rate - dividend_yield) * dt
    if not -up_log <= growth_log <= up_log:
        raise ValueError("CRR step implies a risk-neutral probability outside [0, 1]. Increase steps.")
    up_probability = math.expm1(growth_log + up_log) / math.expm1(2 * up_log)
    direction = 1 if option_type == "call" else -1
    nodes = np.arange(steps + 1)
    terminal_log = math.log(spot) + (2 * nodes - steps) * up_log
    strike_log = math.log(strike)
    in_the_money = direction * (terminal_log - strike_log) > 0
    intrinsic_logs = terminal_log[in_the_money]
    log_values = np.full(steps + 1, -np.inf)
    log_values[in_the_money] = np.maximum(intrinsic_logs, strike_log) + np.log(
        -np.expm1(-np.abs(intrinsic_logs - strike_log))
    )
    log_up = math.log(up_probability) if up_probability else -math.inf
    log_down = math.log1p(-up_probability) if up_probability < 1 else -math.inf
    for _ in range(steps):
        log_values = np.logaddexp(log_down + log_values[:-1], log_up + log_values[1:]) - rate * dt
    return math.exp(log_values[0])


def _mean_interval(values: np.ndarray, confidence: float) -> tuple[float, float, list[float]]:
    if np.ptp(values) == 0:
        value = float(values[0])
        return value, 0.0, [value, value]
    mean = float(np.mean(values))
    standard_error = float(np.std(values, ddof=1) / math.sqrt(len(values)))
    margin = NormalDist().inv_cdf((1 + confidence) / 2) * standard_error
    return mean, standard_error, [mean - margin, mean + margin]


def option_analysis(
    *, spot: float, strike: float, years: float, rate: float, volatility: float,
    dividend_yield: float = 0, option_type: str = "call", observed_price: float | None = None,
    steps: int = 200, paths: int = 4_000, seed: int = 42,
) -> dict:
    """Compare independent valuation methods on the same illustrative inputs."""
    selected = black_scholes(spot, strike, years, rate, volatility, dividend_yield, option_type)
    _integer(steps, "steps", 1, 2_000)
    _integer(paths, "paths", 100, 100_000)
    generator = _rng(seed)
    parity_value = spot * math.exp(-dividend_yield * years) - strike * math.exp(-rate * years)
    other_type = "put" if option_type == "call" else "call"
    other_price = _black_scholes(spot, strike, years, rate, volatility, dividend_yield, other_type)["price"]
    call, put = (selected["price"], other_price) if option_type == "call" else (other_price, selected["price"])
    iv = None
    if observed_price is not None:
        iv = implied_volatility(observed_price, spot, strike, years, rate, dividend_yield, option_type)
    binomial_diagnostic = None
    try:
        tree = binomial_option_price(spot, strike, years, rate, volatility, dividend_yield, option_type, steps=steps)
    except ValueError as error:
        tree = None
        binomial_diagnostic = str(error)

    direction = 1 if option_type == "call" else -1
    if years == 0 or volatility == 0:
        payoffs = np.full(paths, selected["price"])
    else:
        log_move = (
            (rate - dividend_yield - volatility**2 / 2) * years
            + volatility * math.sqrt(years) * generator.standard_normal(paths)
        )
        terminal = spot * np.exp(log_move)
        payoffs = math.exp(-rate * years) * np.maximum(direction * (terminal - strike), 0)
    estimate, standard_error, interval = _mean_interval(payoffs, 0.95)
    spot_scenarios = []
    for shock in (-0.20, -0.10, 0.10, 0.20):
        scenario_spot = spot * (1 + shock)
        price = _black_scholes(scenario_spot, strike, years, rate, volatility, dividend_yield, option_type)["price"]
        spot_scenarios.append({"spot_shock": shock, "price": price, "pnl_per_option": price - selected["price"]})
    return {
        "evidence_kind": "analytical_model_and_synthetic_simulation",
        **selected,
        "put_call_parity": {
            "call": call, "put": put, "discounted_difference": parity_value,
            "residual": call - put - parity_value,
        },
        "binomial_price": tree,
        "binomial_diagnostic": binomial_diagnostic,
        "implied_volatility": iv,
        "spot_scenarios": spot_scenarios,
        "monte_carlo": {
            "price": estimate, "standard_error": standard_error, "confidence_interval": interval,
            "convergence": [{"paths": size, "price": float(np.mean(payoffs[:size]))}
                            for size in (paths // 4, paths // 2, paths)],
        },
        "inputs": {
            "spot": spot, "strike": strike, "years": years, "rate": rate,
            "volatility": volatility, "dividend_yield": dividend_yield, "option_type": option_type,
            "observed_price": observed_price, "steps": steps, "paths": paths, "seed": seed,
        },
    }


def _portfolio_parameters(weights, rates, volatilities, correlation):
    weights = _vector(weights, "weights")
    rates = _vector(rates, "rates")
    volatilities = _vector(volatilities, "volatilities")
    if len(weights) != len(rates) or len(weights) != len(volatilities):
        raise ValueError("weights, rates, and volatilities must have the same length")
    if np.any(weights < 0) or not math.isclose(float(weights.sum()), 1, abs_tol=1e-10, rel_tol=0):
        raise ValueError("long-only weights must sum to one")
    if np.any(np.abs(rates) > 1) or np.any((volatilities < 0) | (volatilities > 3)):
        raise ValueError("annual rates must be in [-1, 1] and volatilities in [0, 3]")
    correlation = np.asarray(correlation, dtype=float)
    if correlation.shape != (len(weights), len(weights)) or not np.isfinite(correlation).all():
        raise ValueError("correlation must be a finite square matrix matching the weights")
    if (
        not np.allclose(correlation, correlation.T, atol=1e-10, rtol=0)
        or not np.allclose(np.diag(correlation), 1, atol=1e-10, rtol=0)
        or np.any(np.abs(correlation) > 1)
    ):
        raise ValueError("correlation must be symmetric with a unit diagonal and entries in [-1, 1]")
    eigenvalues, eigenvectors = np.linalg.eigh((correlation + correlation.T) / 2)
    if eigenvalues.min() < -1e-10:
        raise ValueError("correlation must be positive semidefinite")
    root = eigenvectors * np.sqrt(np.maximum(eigenvalues, 0))
    return weights / weights.sum(), rates, volatilities, root


def _risk_budget_weights(correlation, volatilities, budgets):
    if np.any(volatilities == 0) or np.linalg.eigvalsh(correlation).min() < 1e-8:
        return None, "requires positive asset volatilities and positive definite correlation"
    scaled = np.sqrt(budgets)
    for _ in range(500):
        for index, budget in enumerate(budgets):
            offset = float(correlation[index] @ scaled - scaled[index])
            discriminant = math.sqrt(offset**2 + 4 * budget)
            scaled[index] = 2 * budget / (discriminant + offset) if offset > 0 else (discriminant - offset) / 2
        if np.max(np.abs(scaled * (correlation @ scaled) - budgets)) < 1e-9:
            unnormalized = scaled * (np.min(volatilities) / volatilities)
            return (unnormalized / unnormalized.sum()).tolist(), None
    return None, "risk-budget solver did not converge"


def portfolio_analysis(
    *, weights: Sequence[float], expected_returns: Sequence[float], volatilities: Sequence[float],
    correlation: Sequence[Sequence[float]], shocks: Sequence[float], volatility_target: float = 0.15,
    risk_budgets: Sequence[float] | None = None,
) -> dict:
    """Analyze a long-only allocation from user-supplied annual model inputs."""
    weights, rates, volatilities, correlation_root = _portfolio_parameters(
        weights, expected_returns, volatilities, correlation,
    )
    shock_vector = _vector(shocks, "shocks")
    if len(shock_vector) != len(weights) or np.any((shock_vector < -1) | (shock_vector > 3)):
        raise ValueError("supply one stress return in [-1, 3] per asset")
    _bounded(volatility_target, "volatility_target", 0, 3)
    budgets = np.full(len(weights), 1 / len(weights)) if risk_budgets is None else _vector(risk_budgets, "risk_budgets")
    if len(budgets) != len(weights) or np.any(budgets <= 0) or not math.isclose(
        float(budgets.sum()), 1, abs_tol=1e-10, rel_tol=0,
    ):
        raise ValueError("supply one positive risk budget per asset and make the budgets sum to one")
    budgets = budgets / budgets.sum()
    budget_weights, budget_diagnostic = _risk_budget_weights(
        correlation_root @ correlation_root.T, volatilities, budgets,
    )
    exposure = volatilities[:, None] * correlation_root
    covariance = exposure @ exposure.T
    variance = float(weights @ covariance @ weights)
    risk = math.sqrt(max(0.0, variance))
    risk_contributions = (weights * (covariance @ weights) / risk).tolist() if risk > 1e-12 else None
    inverse_volatility_weights = None
    if np.all(volatilities > 0):
        inverse_volatilities = np.min(volatilities) / volatilities
        inverse_volatility_weights = (inverse_volatilities / inverse_volatilities.sum()).tolist()
    scale = min(1.0, volatility_target / risk) if risk > 1e-12 else 1.0
    return {
        "evidence_kind": "analytical_model",
        "expected_return": float(weights @ rates),
        "volatility": risk,
        "covariance": covariance.tolist(),
        "risk_contributions": risk_contributions,
        "stress_return": float(weights @ shock_vector),
        "stress_contributions": (weights * shock_vector).tolist(),
        "equal_weights": np.full(len(weights), 1 / len(weights)).tolist(),
        "inverse_volatility_weights": inverse_volatility_weights,
        "risk_budget_weights": budget_weights,
        "risk_budget_diagnostic": budget_diagnostic,
        "volatility_target_weights": (scale * weights).tolist(),
        "volatility_target_cash_weight": 1 - scale,
        "inputs": {
            "weights": weights.tolist(), "expected_returns": rates.tolist(),
            "volatilities": volatilities.tolist(), "correlation": np.asarray(correlation).tolist(),
            "shocks": shock_vector.tolist(), "volatility_target": volatility_target,
            "risk_budgets": budgets.tolist(),
        },
    }


def _empirical_tail(losses: np.ndarray, confidence: float) -> tuple[float, float]:
    sorted_losses = np.sort(losses)
    var = float(np.quantile(sorted_losses, confidence, method="inverted_cdf"))
    tail_mass = (1 - confidence) * len(losses)
    weights = np.clip(tail_mass - np.arange(len(losses)), 0, 1)
    shortfall = float(weights @ sorted_losses[::-1] / tail_mass)
    return var, shortfall


def portfolio_simulation(
    *, initial_value: float = 10_000_000, weights: Sequence[float] = (0.6, 0.4),
    drifts: Sequence[float] = (0.06, 0.03), volatilities: Sequence[float] = (0.20, 0.12),
    correlation: Sequence[Sequence[float]] = ((1, 0.3), (0.3, 1)),
    years: float = 1, steps: int = 60, paths: int = 2_000, confidence: float = 0.95, seed: int = 42,
) -> dict:
    """Simulate discrete observations of correlated GBM and fixed initial holdings."""
    _bounded(initial_value, "initial_value", 0.01, 1e12)
    _bounded(years, "years", 1e-8, 10)
    _bounded(confidence, "confidence", 0.50, 0.999)
    _integer(steps, "steps", 1, 250)
    _integer(paths, "paths", 100, 10_000)
    weights, drifts, volatilities, root = _portfolio_parameters(weights, drifts, volatilities, correlation)
    generator = _rng(seed)
    dt = years / steps
    deterministic = (drifts - volatilities**2 / 2) * dt
    increments = root.T * (volatilities * math.sqrt(dt))
    initial_holdings = initial_value * weights
    holdings = np.broadcast_to(initial_holdings, (paths, len(weights))).copy()
    rebalanced = np.full(paths, initial_value, dtype=float)
    path_values = np.full((steps + 1, paths), initial_value, dtype=float)
    for step in range(1, steps + 1):
        changes = np.exp(deterministic + generator.standard_normal(holdings.shape) @ increments)
        holdings *= changes
        period_factor = np.where(np.all(changes == 1, axis=1), 1.0, (changes * weights).sum(axis=1))
        rebalanced *= period_factor
        unchanged = np.all(holdings == initial_holdings, axis=1)
        path_values[step] = np.where(unchanged, initial_value, holdings.sum(axis=1))
    terminal = path_values[-1]
    mean, _, interval = _mean_interval(terminal, confidence)
    var, shortfall = _empirical_tail(initial_value - terminal, confidence)
    probability = (1 - confidence) / 2
    lower, median, upper = np.quantile(path_values, [probability, 0.5, 1 - probability], axis=1)
    drawdowns = np.max(1 - path_values / np.maximum.accumulate(path_values, axis=0), axis=0)
    counts, edges = np.histogram(terminal / initial_value - 1, bins=24)
    return {
        "evidence_kind": "synthetic_simulation",
        "mean_terminal_value": mean,
        "mean_confidence_interval": interval,
        "loss_var": var,
        "loss_expected_shortfall": shortfall,
        "probability_of_loss": float(np.mean(terminal < initial_value)),
        "mean_max_drawdown": float(drawdowns.mean()),
        "quantile_max_drawdown": float(np.quantile(drawdowns, confidence)),
        "mean_terminal_value_rebalanced": float(np.mean(rebalanced)),
        "path_bands": {
            "years": np.linspace(0, years, steps + 1).tolist(),
            "lower": lower.tolist(), "median": median.tolist(), "upper": upper.tolist(),
        },
        "example_paths": path_values[:, :6].T.tolist(),
        "return_histogram": {"counts": counts.tolist(), "edges": edges.tolist()},
        "inputs": {
            "initial_value": initial_value, "weights": weights.tolist(), "drifts": drifts.tolist(),
            "volatilities": volatilities.tolist(), "correlation": np.asarray(correlation).tolist(),
            "years": years, "steps": steps, "paths": paths, "confidence": confidence, "seed": seed,
        },
    }


def paired_benchmark_test(
    strategy_returns: Sequence[float], benchmark_returns: Sequence[float], *,
    block_length: int = 5, draws: int = 4_000, confidence: float = 0.95, seed: int = 42,
) -> dict:
    """Test a single prespecified arithmetic excess-return hypothesis on aligned pairs."""
    strategy = _vector(strategy_returns, "strategy_returns", limit=5_000)
    benchmark = _vector(benchmark_returns, "benchmark_returns", limit=5_000)
    if strategy.size != benchmark.size or strategy.size < 30:
        raise ValueError("provide at least 30 aligned strategy and benchmark returns")
    if np.any((strategy < -1) | (strategy > 1e6)) or np.any((benchmark < -1) | (benchmark > 1e6)):
        raise ValueError("simple returns must be in [-1, 1e6]")
    _integer(block_length, "block_length", 1, strategy.size // 3)
    _integer(draws, "draws", 100, 20_000)
    _bounded(confidence, "confidence", 0.50, 0.999)
    generator = _rng(seed)

    differences = strategy - benchmark
    observations = len(differences)
    mean = float(differences.mean())
    input_scale = max(np.max(np.abs(strategy)), np.max(np.abs(benchmark)))
    resolution = 8 * np.finfo(float).eps * input_scale
    result = {
        "observations": observations, "mean_difference": mean,
        "null_hypothesis": "mean(strategy return - benchmark return) <= 0",
        "alternative_hypothesis": "mean(strategy return - benchmark return) > 0",
        "method": "circular moving-block bootstrap on paired excess returns",
        "inputs": {"block_length": block_length, "draws": draws, "confidence": confidence, "seed": seed},
    }
    if np.ptp(differences) <= resolution:
        return {**result, "status": "degenerate_sample", "p_value": None,
                "confidence_interval": None, "reject_null": None}

    centered = differences - mean
    wrapped = np.concatenate((centered, centered[:block_length]))
    prefix = np.concatenate(([0.0], np.cumsum(wrapped)))
    starts = np.arange(observations)
    full_sums = prefix[starts + block_length] - prefix[starts]
    count, remainder = divmod(observations, block_length)
    remainder_sums = prefix[starts + remainder] - prefix[starts]
    deviations = np.empty(draws)
    blocks_per_draw = count + (1 if remainder else 0)
    batch = min(512, max(1, 200_000 // blocks_per_draw))
    for index in range(0, draws, batch):
        stop = min(draws, index + batch)
        indices = generator.integers(0, observations, size=(stop - index, blocks_per_draw))
        totals = full_sums[indices[:, :count]].sum(axis=1)
        if remainder:
            totals += remainder_sums[indices[:, -1]]
        deviations[index:stop] = totals / observations
    alpha = 1 - confidence
    p_value = float((1 + np.count_nonzero(deviations >= mean)) / (draws + 1))
    return {
        **result,
        "status": "computed",
        "p_value": p_value,
        "confidence_interval": np.quantile(mean + deviations, [alpha / 2, 1 - alpha / 2]).tolist(),
        "reject_null": p_value < alpha,
    }


def ml_direction_experiment(closes: Sequence[float]) -> dict:
    """Evaluate a fixed next-bar logistic classifier with chronological splits."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    close = _vector(closes, "closes", limit=10_000)
    if len(close) < 60 or np.any((close < 1e-12) | (close > 1e12)):
        raise ValueError("provide at least 60 positive closes in [1e-12, 1e12]")
    log_returns = np.diff(np.log(close))
    windows = np.lib.stride_tricks.sliding_window_view(log_returns[:-1], 5)
    features = np.column_stack((windows[:, -1], windows.sum(axis=1), windows.std(axis=1, ddof=1)))
    targets = (log_returns[5:] > 0).astype(int)
    train_end = len(targets) * 3 // 5
    validation_end = len(targets) * 4 // 5
    train_targets = targets[:train_end]
    if np.unique(train_targets).size != 2:
        raise ValueError("training window must contain both up and non-up observations")
    model = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, solver="lbfgs", max_iter=500))
    model.fit(features[:train_end], train_targets)
    probabilities = model.predict_proba(features)[:, 1]
    predictions = (probabilities > 0.5).astype(int)
    baseline = int(np.mean(train_targets) > 0.5)
    partitions = {}
    for name, start, stop in (
        ("train", 0, train_end), ("validation", train_end, validation_end),
        ("holdout", validation_end, len(targets)),
    ):
        actual = targets[start:stop]
        predicted = predictions[start:stop]
        matrix = np.bincount(2 * actual + predicted, minlength=4).reshape(2, 2)
        partitions[name] = {
            "first_target_close_index": start + 6, "last_target_close_index": stop + 5,
            "observations": stop - start, "accuracy": float(np.mean(predicted == actual)),
            "baseline_accuracy": float(np.mean(actual == baseline)), "confusion_matrix": matrix.tolist(),
        }
    return {
        "model_version": "mosaic-direction-logit/1",
        "feature_names": ["last_log_return", "five_bar_log_return", "five_bar_log_volatility"],
        "standardized_coefficients": model.steps[-1][1].coef_[0].tolist(),
        "target": "next close above the current close",
        "baseline": "training majority class with ties assigned to non-up",
        "partitions": partitions,
        "holdout_predictions": [
            {"target_close_index": index + 6, "up_probability": float(probabilities[index]),
             "predicted_up": int(predictions[index]), "actual_up": int(targets[index])}
            for index in range(max(validation_end, len(targets) - 20), len(targets))
        ],
    }

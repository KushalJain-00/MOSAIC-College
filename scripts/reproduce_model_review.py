"""Reproduce the independent numerical review on specified model inputs."""

from math import comb, exp, log, pi, sqrt

from scipy.integrate import quad

from packages.quant.labs import binomial_option_price, black_scholes, portfolio_simulation


CASES = (
    (98, 100, 0.35, -0.07, 0.74, 0.04),
    (120, 80, 2.1, 0.08, 0.15, 0.06),
    (72, 84, 0.5, 0.05, 0.28, 0.02),
)
PRICE_TOLERANCE = 1e-9


def integrated_price(spot, strike, years, rate, volatility, dividend, direction):
    mean = log(spot) + (rate - dividend - volatility**2 / 2) * years
    standard_deviation = volatility * sqrt(years)
    boundary = (log(strike) - mean) / standard_deviation

    def integrand(z):
        terminal = exp(mean + standard_deviation * z)
        payoff = max(direction * (terminal - strike), 0)
        return exp(-rate * years - z**2 / 2) * payoff / sqrt(2 * pi)

    bounds = (boundary, 14) if direction == 1 else (-14, boundary)
    price, _ = quad(integrand, *bounds)
    return price


def direct_tree_price(spot, strike, years, rate, volatility, dividend, direction, steps):
    timestep = years / steps
    up = exp(volatility * sqrt(timestep))
    down = 1 / up
    probability = (exp((rate - dividend) * timestep) - down) / (up - down)

    expectation = 0.0
    for ups in range(steps + 1):
        downs = steps - ups
        terminal = spot * up**ups * down**downs
        payoff = max(direction * (terminal - strike), 0)
        expectation += comb(steps, ups) * probability**ups * (1 - probability)**downs * payoff
    return exp(-rate * years) * expectation


def main():
    analytical_errors = []
    tree_errors = []
    steps = 5
    for inputs in CASES:
        for direction, option_type in ((1, "call"), (-1, "put")):
            expected = integrated_price(*inputs, direction)
            actual = black_scholes(*inputs, option_type=option_type)["price"]
            analytical_errors.append(abs(expected - actual))
            expected = direct_tree_price(*inputs, direction, steps)
            actual = binomial_option_price(*inputs, option_type=option_type, steps=steps)
            tree_errors.append(abs(expected - actual))

    motionless = portfolio_simulation(
        initial_value=100, weights=(0.34, 0.66), drifts=(0, 0), volatilities=(0, 0),
        steps=1, paths=100, seed=42,
    )
    expected_outputs = {
        "mean_terminal_value": 100, "probability_of_loss": 0,
        "loss_var": 0, "loss_expected_shortfall": 0, "mean_max_drawdown": 0,
    }
    for field, expected in expected_outputs.items():
        if motionless[field] != expected:
            raise AssertionError(f"Motionless portfolio {field} {motionless[field]} differs from {expected}")

    for label, errors in (("Black–Scholes vs quadrature", analytical_errors), ("CRR vs terminal sum", tree_errors)):
        maximum_error = max(errors)
        if maximum_error > PRICE_TOLERANCE:
            raise AssertionError(f"{label} maximum error {maximum_error} exceeds {PRICE_TOLERANCE}")
        print(f"{label}: {len(errors)} cases, maximum absolute error ₹{maximum_error:.3g}")
    print("Motionless portfolio: ₹100 terminal value and zero loss probability, VaR, expected shortfall and drawdown")


if __name__ == "__main__":
    main()

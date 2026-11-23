"""Causal indicators, chronological experiments and portfolio performance measures."""

import math
import statistics
import sys
from collections.abc import Sequence
from decimal import Decimal

from packages.quant.market_data import Candle


STRATEGIES = ("buy_and_hold", "moving_average", "momentum", "mean_reversion", "volatility_target")


def chronological_split(
    count: int, *, train_fraction: float = 0.60, validation_fraction: float = 0.20, gap: int = 0,
) -> dict[str, slice]:
    """Partition chronological row indices, excluding `gap` rows before each evaluation window."""
    if type(count) is not int or type(gap) is not int or count < 3 or gap < 0:
        raise ValueError("Chronological splits need at least three rows and a nonnegative integer gap")
    if not (0 < train_fraction < 1 and 0 < validation_fraction < 1 and train_fraction + validation_fraction < 1):
        raise ValueError("Train and validation fractions must be positive and sum to less than one")
    train_end = int(count * train_fraction)
    validation_start = train_end + gap
    validation_end = int(count * (train_fraction + validation_fraction))
    holdout_start = validation_end + gap
    if train_end == 0 or validation_start >= validation_end or holdout_start >= count:
        raise ValueError("Each chronological partition requires at least one row after applying gaps")
    return {"train": slice(0, train_end), "validation": slice(validation_start, validation_end),
            "holdout": slice(holdout_start, count)}


def _positive_values(values: Sequence[float]) -> list[float]:
    result = [float(value) for value in values]
    if any(not math.isfinite(value) or value <= 0 for value in result):
        raise ValueError("Expected finite positive values")
    return result


def simple_returns(values: Sequence[float]) -> list[float]:
    prices = _positive_values(values)
    return [current / previous - 1.0 for previous, current in zip(prices, prices[1:])]


def log_returns(values: Sequence[float]) -> list[float]:
    logs = [math.log(price) for price in _positive_values(values)]
    return [current - previous for previous, current in zip(logs, logs[1:])]


def compound_returns(returns: Sequence[float]) -> float:
    if any(not math.isfinite(value) or value < -1 for value in returns):
        raise ValueError("Simple returns must be finite and at least -100%")
    return math.prod(1.0 + value for value in returns) - 1.0


def covariance_correlation(series: Sequence[Sequence[float]]) -> dict:
    """Sample covariance and Pearson correlation for equally sized aligned series."""
    arrays = [list(row) for row in series]
    if not arrays or len(arrays[0]) < 2 or any(len(row) != len(arrays[0]) for row in arrays):
        raise ValueError("Series require at least two aligned observations each")
    if any(not math.isfinite(value) for row in arrays for value in row):
        raise ValueError("Observations must be finite")
    volatility = [statistics.stdev(row) for row in arrays]
    covariance = [[statistics.covariance(a, b) for b in arrays] for a in arrays]
    correlation = [[statistics.correlation(arrays[i], arrays[j]) if volatility[i] and volatility[j] else None
                    for j in range(len(arrays))] for i in range(len(arrays))]
    return {"observations": len(arrays[0]), "covariance": covariance, "correlation": correlation}


def drawdowns(equity: Sequence[float]) -> list[float]:
    peak = 0.0
    loss = []
    for value in _positive_values(equity):
        peak = max(peak, value)
        loss.append(value / peak - 1)
    return loss


def performance_metrics(
    equity: Sequence[float], *, periods_per_year: int = 252, risk_free_rate: float = 0.0,
) -> dict[str, float | int | None]:
    """Measures use sample volatility and a geometric annual-to-period risk-free conversion."""
    values = _positive_values(equity)
    if not values:
        raise ValueError("At least one equity value is required")
    if type(periods_per_year) is not int or periods_per_year <= 0:
        raise ValueError("Periods per year must be a positive integer")
    if not math.isfinite(risk_free_rate) or risk_free_rate <= -1:
        raise ValueError("Annual risk-free rate must be finite and above -100%")

    returns = simple_returns(values)
    total = values[-1] / values[0] - 1
    annual_return = None
    if returns:
        annual_log = (math.log(values[-1]) - math.log(values[0])) * periods_per_year / len(returns)
        if annual_log <= math.log(sys.float_info.max):
            annual_return = math.expm1(annual_log)
    max_drawdown = max(0.0, -min(drawdowns(values)))
    periodic_risk_free = math.expm1(math.log1p(risk_free_rate) / periods_per_year)
    excess = [value - periodic_risk_free for value in returns]
    excess_mean = statistics.fmean(excess) if excess else None
    sample_volatility = statistics.stdev(returns) if len(returns) >= 2 else None
    downside = math.sqrt(statistics.fmean(min(value, 0) ** 2 for value in excess)) if excess else None
    annual_scale = math.sqrt(periods_per_year)

    return {
        "observations": len(values),
        "periods_per_year": periods_per_year,
        "risk_free_rate": risk_free_rate,
        "total_return": total,
        "annualized_return": annual_return,
        "annualized_volatility": sample_volatility * annual_scale if sample_volatility is not None else None,
        "max_drawdown": max_drawdown,
        "sharpe": excess_mean * annual_scale / sample_volatility if sample_volatility else None,
        "sortino": excess_mean * annual_scale / downside if downside else None,
        "calmar": annual_return / max_drawdown if max_drawdown and annual_return is not None else None,
    }


def trade_metrics(realized_pnl: Sequence[float], durations: Sequence[int], *, traded_value: float, equity: Sequence[float]) -> dict:
    """Summarize completed matched closes with holding durations in observed sessions."""
    if len(realized_pnl) != len(durations) or any(type(value) is not int or value < 0 for value in durations):
        raise ValueError("Provide one nonnegative integer duration per closed trade")
    if any(not math.isfinite(value) for value in realized_pnl) or not math.isfinite(traded_value) or traded_value < 0:
        raise ValueError("PnL and nonnegative traded value must be finite")
    values = _positive_values(equity)
    gains = sum(value for value in realized_pnl if value > 0)
    losses = -sum(value for value in realized_pnl if value < 0)
    return {
        "closed_trades": len(realized_pnl),
        "win_rate": sum(value > 0 for value in realized_pnl) / len(realized_pnl) if realized_pnl else None,
        "profit_factor": gains / losses if losses else None,
        "expectancy": statistics.fmean(realized_pnl) if realized_pnl else None,
        "mean_trade_duration": statistics.fmean(durations) if durations else None,
        "turnover": traded_value / statistics.fmean(values) if values else None,
    }


def _rolling_window(values: Sequence[float], window: int, calculation) -> list[float | None]:
    return [calculation(values[i - window + 1:i + 1]) if i >= window - 1 else None
            for i in range(len(values))]


def _ema(values: Sequence[float], window: int) -> list[float | None]:
    if len(values) < window:
        return [None] * len(values)
    estimate = statistics.fmean(values[:window])
    result = [None] * (window - 1) + [estimate]
    alpha = 2 / (window + 1)
    for value in values[window:]:
        estimate += alpha * (value - estimate)
        result.append(estimate)
    return result


def _rsi(values: Sequence[float], window: int) -> list[float | None]:
    if len(values) <= window:
        return [None] * len(values)
    changes = [current - previous for previous, current in zip(values, values[1:])]
    avg_gain = statistics.fmean(max(change, 0) for change in changes[:window])
    avg_loss = statistics.fmean(max(-change, 0) for change in changes[:window])
    result = [None] * window
    for i in range(window - 1, len(changes)):
        if i >= window:
            avg_gain += (max(changes[i], 0) - avg_gain) / window
            avg_loss += (max(-changes[i], 0) - avg_loss) / window
        result.append(100 * avg_gain / (avg_gain + avg_loss) if avg_gain + avg_loss else 50.0)
    return result


def indicators(candles: Sequence[Candle], *, window: int = 14) -> dict[str, list]:
    """Return one aligned value per candle. Warm-up values remain null."""
    if type(window) is not int or window < 2:
        raise ValueError("Indicator window must be an integer of at least two")
    close = [float(candle.close) for candle in candles]
    returns = simple_returns(close)
    fast_ema = _ema(close, 12)
    slow_ema = _ema(close, 26)
    macd = [fast - slow if fast is not None and slow is not None else None
            for fast, slow in zip(fast_ema, slow_ema)]
    valid_macd = [value for value in macd if value is not None]
    signal = [None] * (len(macd) - len(valid_macd)) + _ema(valid_macd, 9)
    return {
        "timestamps": [candle.timestamp.isoformat() for candle in candles],
        "close": close,
        "simple_return": ([None] + returns) if close else [],
        "log_return": ([None] + log_returns(close)) if close else [],
        "sma": _rolling_window(close, window, statistics.fmean),
        "rolling_volatility": ([None] + _rolling_window(returns, window, statistics.stdev)) if close else [],
        "momentum": [close[i] / close[i - window] - 1 if i >= window else None for i in range(len(close))],
        "drawdown": drawdowns(close),
        "rsi": _rsi(close, window),
        "macd": macd,
        "macd_signal": signal,
        "macd_histogram": [value - level if value is not None and level is not None else None
                           for value, level in zip(macd, signal)],
    }


def strategy_signal(
    name: str, candles: Sequence[Candle], *, fast: int = 10, slow: int = 30,
    threshold: float = 0.02, volatility_target: float = 0.15,
) -> Decimal:
    """Long-only target weight from the observed prefix, suitable for the next bar."""
    if name not in STRATEGIES:
        raise ValueError(f"Unknown strategy: {name}")
    zero, one = Decimal(0), Decimal(1)
    if name == "buy_and_hold":
        return one if candles else zero
    if type(slow) is not int or slow < 2:
        raise ValueError("Slow window must be an integer of at least two")
    if name == "moving_average" and (type(fast) is not int or not 1 <= fast < slow):
        raise ValueError("Fast window must be an integer smaller than the slow window")
    if name == "mean_reversion" and not 0 < threshold < 1:
        raise ValueError("Mean reversion threshold must be between zero and one")
    if name == "volatility_target" and (not math.isfinite(volatility_target) or volatility_target <= 0):
        raise ValueError("Volatility target must be a finite positive annualized rate")

    history = slow + 1 if name in ("momentum", "volatility_target") else slow
    if len(candles) < history:
        return zero
    close = [float(candle.close) for candle in candles[-history:]]
    if name == "moving_average":
        return one if statistics.fmean(close[-fast:]) > statistics.fmean(close) else zero
    if name == "momentum":
        return one if close[-1] > close[0] else zero
    if name == "mean_reversion":
        return one if close[-1] < statistics.fmean(close) * (1 - threshold) else zero
    annual_volatility = statistics.stdev(simple_returns(close)) * math.sqrt(252)
    return Decimal(str(min(volatility_target / annual_volatility, 1.0))) if annual_volatility else zero

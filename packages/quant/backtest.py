"""Chronological strategy evaluation through the same risk and execution path as replay."""

from dataclasses import asdict
from decimal import Decimal
from math import isfinite

from packages.quant.market_data import Dataset
from packages.quant.research import (
    chronological_split,
    performance_metrics,
    strategy_signal,
    trade_metrics,
)
from packages.quant.trading import (
    ACTIVE,
    BPS,
    INITIAL_CASH_PAISE,
    MAX_QUANTITY,
    ExecutionPolicy,
    RiskPolicy,
    TradingBook,
)


TARGET_BUFFER_BPS = 9_800


def _submit_target(book: TradingBook, symbol: str, weight: Decimal, snapshot: dict,
                   order_id: int | None, *, rebalance: bool = False) -> int | None:
    position = next((item for item in snapshot["positions"] if item["symbol"] == symbol), None)
    held = position["quantity"] if position else 0
    pending = book.order(order_id) if order_id is not None else None
    if pending and pending["status"] not in ACTIVE:
        pending = None
    if snapshot["kill_switch"]:
        return None
    if weight > 0 and not rebalance:
        if pending and pending["side"] == "buy":
            return pending["id"]
        if pending:
            book.cancel_order(pending["id"])
            pending = None
        if held:
            return None
    policy = book.policy
    mark = next(item["price_paise"] for item in snapshot["marks"] if item["symbol"] == symbol)
    cap = min(policy.max_position_bps, policy.max_gross_leverage_bps)
    target = min(MAX_QUANTITY, int(
        weight * snapshot["equity_paise"] * cap * TARGET_BUFFER_BPS / (BPS**2 * mark)
    ))
    lot = book.execution.minimum_quantity
    target -= target % lot
    delta = target - held
    if pending:
        signed_remaining = pending["remaining_quantity"] if pending["side"] == "buy" else -pending["remaining_quantity"]
        if signed_remaining == delta:
            return pending["id"]
        book.cancel_order(pending["id"])
    if delta:
        side = "buy" if delta > 0 else "sell"
        return book.submit_order(symbol, side, abs(delta))["id"]
    return None


def _trade_summary(fills: list[dict], marks: list[dict], equity: list[int]) -> dict:
    indices = {mark["timestamp"]: i for i, mark in enumerate(marks)}
    durations = []
    realized = []
    held = 0
    held_since = Decimal(0)
    for fill in fills:
        at = indices[fill["timestamp"]]
        quantity = fill["quantity"]
        if fill["side"] == "buy":
            held_since = (held_since * held + at * quantity) / (held + quantity)
            held += quantity
        else:
            held -= quantity
            durations.append(int(at - held_since))
            realized.append(fill["realized_pnl_paise"])
    return trade_metrics(
        realized, durations,
        traded_value=sum(fill["quantity"] * fill["price_paise"] for fill in fills),
        equity=equity,
    )


def _evaluate_segment(
    dataset: Dataset,
    segment: slice,
    strategy: str,
    parameters: dict,
    initial_cash_paise: int,
    policy: RiskPolicy,
    execution: ExecutionPolicy,
) -> tuple[dict, dict[str, list[dict]]]:
    symbol = dataset.symbol
    curve = []
    returns = []
    strategy_order = benchmark_order = None
    with (
        TradingBook(initial_cash_paise=initial_cash_paise, policy=policy, execution=execution) as trader,
        TradingBook(initial_cash_paise=initial_cash_paise, policy=policy, execution=execution) as benchmark,
    ):
        for index in range(segment.start, segment.stop):
            candle = dataset.candles[index]
            bar = trader.process_bar(symbol, candle)
            benchmark.process_bar(symbol, candle)
            account = trader.snapshot()
            baseline = benchmark.snapshot()
            timestamp = bar["timestamp"]
            point = {
                "timestamp": timestamp,
                "equity_paise": account["equity_paise"],
                "benchmark_equity_paise": baseline["equity_paise"],
                "drawdown_bps": account["drawdown_bps"],
            }
            if curve:
                previous = curve[-1]
                returns.append({
                    "timestamp": timestamp,
                    "strategy": point["equity_paise"] / previous["equity_paise"] - 1,
                    "benchmark": point["benchmark_equity_paise"] / previous["benchmark_equity_paise"] - 1,
                })
            curve.append(point)
            if index == segment.stop - 1:
                continue

            # Only this or earlier closes are visible when making a decision.
            # Take no earlier orders or positions into a fresh segment.
            history = dataset.candles[max(0, index - parameters["slow"]):index + 1]
            weight = strategy_signal(strategy, history, **parameters)
            strategy_order = _submit_target(
                trader, symbol, weight, account, strategy_order, rebalance=strategy == "volatility_target"
            )
            benchmark_order = _submit_target(
                benchmark, symbol, Decimal(1), baseline, benchmark_order
            )
        fills = {"strategy": trader.fills(), "benchmark": benchmark.fills()}
        strategy_equity = [point["equity_paise"] for point in curve]
        benchmark_equity = [point["benchmark_equity_paise"] for point in curve]
        report = {
            "start": curve[0]["timestamp"],
            "end": curve[-1]["timestamp"],
            "curve": curve,
            "returns": returns,
            "metrics": performance_metrics(strategy_equity),
            "benchmark_metrics": performance_metrics(benchmark_equity),
            "trade_metrics": _trade_summary(fills["strategy"], curve, strategy_equity),
            "benchmark_trade_metrics": _trade_summary(fills["benchmark"], curve, benchmark_equity),
            "order_counts": {
                role: len(book.orders()) for role, book in (("strategy", trader), ("benchmark", benchmark))
            },
        }
        return report, fills


def run_backtest(
    dataset: Dataset,
    *,
    strategy: str = "moving_average",
    fast: int = 10,
    slow: int = 30,
    threshold: float = 0.02,
    volatility_target: float = 0.15,
    train_fraction: float = 0.60,
    validation_fraction: float = 0.20,
    initial_cash_paise: int = INITIAL_CASH_PAISE,
    policy: RiskPolicy | None = None,
    execution: ExecutionPolicy | None = None,
) -> dict:
    """Evaluate a fixed configuration in disjoint chronological segments."""
    if type(fast) is not int or type(slow) is not int or not 1 <= fast < slow:
        raise ValueError("Require integer windows with 1 <= fast < slow")
    if not isfinite(threshold) or not 0 < threshold < 1:
        raise ValueError("Require a finite mean reversion threshold between zero and one")
    if not isfinite(volatility_target) or volatility_target <= 0:
        raise ValueError("Require a finite positive annual volatility target")
    splits = chronological_split(
        len(dataset.candles), train_fraction=train_fraction, validation_fraction=validation_fraction,
    )
    if any(window.stop - window.start < 2 for window in splits.values()):
        raise ValueError("Each backtest segment requires at least two bars")
    parameters = {"fast": fast, "slow": slow, "threshold": threshold, "volatility_target": volatility_target}
    strategy_signal(strategy, (), **parameters)
    policy = policy or RiskPolicy()
    execution = execution or ExecutionPolicy()
    segments = {}
    trades = []
    for name, window in splits.items():
        segments[name], fills = _evaluate_segment(
            dataset, window, strategy, parameters, initial_cash_paise, policy, execution,
        )
        for role, rows in fills.items():
            trades.extend({**fill, "segment": name, "role": role} for fill in rows)
    trades.sort(key=lambda fill: (fill["timestamp"], fill["role"], fill["id"]))
    return {
        "model_version": "1",
        "dataset": dataset.as_metadata(),
        "strategy": strategy,
        "benchmark": "buy_and_hold",
        "initial_cash_paise": initial_cash_paise,
        "parameters": {
            **parameters, "train_fraction": train_fraction, "validation_fraction": validation_fraction,
            "target_buffer_bps": TARGET_BUFFER_BPS,
            "risk": asdict(policy), "execution": asdict(execution),
        },
        "segments": segments,
        "trades": trades,
        "limitations": [
            "Each segment opens a fresh cash book. Earlier bars can warm indicators.",
            "Signals use closes and orders can fill from the following bar.",
            "Both books use matching fee, buying-power and risk rules.",
            "The benchmark buys once and holds until the segment ends, subject to simulated liquidity and risk.",
            "Daily volume participation and OHLC fills approximate execution. Open positions end marked to the final close.",
        ],
    }

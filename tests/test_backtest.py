import json
from datetime import datetime, timedelta, timezone

import pytest

from packages.quant.backtest import run_backtest
from packages.quant.market_data import Candle, Dataset, Source, synthetic_dataset
from packages.quant.trading import ExecutionPolicy


def dataset_for_closes(values):
    start = datetime(2024, 1, 2, 10, tzinfo=timezone.utc)
    return Dataset(
        "SIM",
        tuple(Candle(start + timedelta(days=i), close, close, close, close, 100_000_000)
              for i, close in enumerate(values)),
        Source("synthetic", "Deterministic fixture", "1", {"seed": 0}),
    )


def test_buy_and_hold_matches_costed_benchmark_in_every_segment():
    data = dataset_for_closes(list(range(100, 140)))
    result = run_backtest(data, strategy="buy_and_hold")
    assert result == run_backtest(data, strategy="buy_and_hold")
    assert result["dataset"]["kind"] == "synthetic"
    assert result["dataset"]["sha256"] == data.sha256
    parts = result["segments"]
    assert tuple(parts) == ("train", "validation", "holdout")
    for name, part in parts.items():
        assert part["curve"][0]["equity_paise"] == result["initial_cash_paise"]
        assert all(row["strategy"] == row["benchmark"] for row in part["returns"])
        assert part["metrics"] == part["benchmark_metrics"]
        assert len(part["returns"]) == len(part["curve"]) - 1
        assert [row["timestamp"] for row in part["returns"]] == [
            row["timestamp"] for row in part["curve"][1:]
        ]
        trades = [trade for trade in result["trades"] if trade["segment"] == name]
        assert {trade["role"] for trade in trades} == {"strategy", "benchmark"}
        assert all(trade["timestamp"] == part["curve"][1]["timestamp"] for trade in trades)
        assert all(trade["fee_paise"] > 0 for trade in trades)
    assert parts["train"]["end"] < parts["validation"]["start"] < parts["holdout"]["start"]
    assert parts["validation"]["end"] < parts["holdout"]["start"]
    json.dumps(result, allow_nan=False)


def test_future_price_changes_do_not_change_earlier_positions_or_returns():
    index_changed = 37
    prefix = [100 + i for i in range(index_changed)]
    original = dataset_for_closes(prefix + [137, 138, 139])
    changed = dataset_for_closes(prefix + [67, 201, 50])
    before = run_backtest(original, strategy="moving_average", fast=2, slow=4)
    after = run_backtest(changed, strategy="moving_average", fast=2, slow=4)
    assert before["segments"]["train"] == after["segments"]["train"]
    assert before["segments"]["validation"] == after["segments"]["validation"]
    cutoff = changed.candles[index_changed].timestamp
    for result in (before, after):
        assert result["segments"]["holdout"]["curve"][0]["equity_paise"] == result["initial_cash_paise"]
    assert before["segments"]["holdout"]["curve"][:5] == after["segments"]["holdout"]["curve"][:5]
    limit = cutoff.isoformat(timespec="microseconds")
    assert [fill for fill in before["trades"] if fill["timestamp"] < limit] == [
        fill for fill in after["trades"] if fill["timestamp"] < limit
    ]
    assert before["segments"]["holdout"]["curve"] != after["segments"]["holdout"]["curve"]


def test_moving_average_trade_is_causal_and_drawdown_reaches_curve():
    data = dataset_for_closes([100] * 5 + [101, 102, 103, 80, 82, 80] + [100] * 19)
    execution = ExecutionPolicy(spread_bps=0, slippage_bps=0, fee_bps=0, participation_bps=10_000)
    result = run_backtest(data, fast=2, slow=4, execution=execution)
    trades = [item for item in result["trades"] if item["segment"] == "train" and item["role"] == "strategy"]
    assert trades
    assert trades[0]["timestamp"] == data.candles[6].timestamp.isoformat(timespec="microseconds")
    assert trades[0]["price_paise"] == 10_200
    assert any(row["drawdown_bps"] > 0 for row in result["segments"]["train"]["curve"])


@pytest.mark.parametrize("strategy", ["momentum", "mean_reversion", "volatility_target"])
def test_additional_strategies_run_through_same_book(strategy):
    result = run_backtest(synthetic_dataset(seed=77, periods=60), strategy=strategy, fast=3, slow=8)
    assert len(result["segments"]["holdout"]["returns"]) == 11
    assert result["strategy"] == strategy
    assert result["parameters"]["risk"]["max_position_bps"] == 2_500


def test_experiment_rejects_invalid_windows_or_insufficient_sample():
    with pytest.raises(ValueError, match="at least two"):
        run_backtest(dataset_for_closes([100] * 6))
    data = dataset_for_closes([100] * 16)
    with pytest.raises(ValueError, match="windows"):
        run_backtest(data, fast=5, slow=4)
    with pytest.raises(ValueError, match="threshold"):
        run_backtest(data, threshold=float("nan"))

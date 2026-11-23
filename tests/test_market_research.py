import hashlib
import json
import math
from datetime import UTC, date, datetime, timedelta, timezone
from decimal import Decimal

import pytest

from packages.quant.market_data import SCENARIOS, Candle, Dataset, Replay, Source, load_csv, synthetic_dataset, synthetic_market
from packages.quant.research import (
    chronological_split,
    compound_returns,
    covariance_correlation,
    indicators,
    log_returns,
    performance_metrics,
    simple_returns,
    strategy_signal,
    trade_metrics,
)


TEST_ORIGIN = datetime(2024, 1, 2, 10, tzinfo=UTC)
CSV_HEADER = "timestamp,open,high,low,close,volume\n"
DECLARATIONS = {
    "symbol": "TEST", "provider": "Fixture provider", "exchange": "Fixture exchange",
    "url": "https://example.test/source", "adjustment": "None", "rights": "Fixture only",
}


def candle_series(prices):
    return tuple(Candle(TEST_ORIGIN + timedelta(days=i), price, price, price, price, 1)
                 for i, price in enumerate(prices))


@pytest.mark.parametrize("values", [
    (datetime(2024, 1, 2), 100, 101, 99, 100, 1),
    (TEST_ORIGIN, "NaN", 101, 99, 100, 1),
    (TEST_ORIGIN, 100, 99, 98, 100, 1),
    (TEST_ORIGIN, 100, 101, 101, 100, 1),
    (TEST_ORIGIN, 100, 101, 0, 100, 1),
    (TEST_ORIGIN, 100, 101, 99, 100, -1),
    (TEST_ORIGIN, 100, 101, 99, 100, 1.2),
])
def test_invalid_candles_fail_closed(values):
    with pytest.raises(ValueError):
        Candle(*values)


def test_timestamp_normalization_and_duplicate_session():
    offset = timezone(timedelta(hours=5, minutes=30))
    candle = Candle(datetime(2024, 1, 2, 15, 30, tzinfo=offset), 100, 102, 98, 101, 200)
    assert candle.timestamp == TEST_ORIGIN
    assert candle.timestamp.tzinfo is UTC
    assert candle.as_dict() == {
        "timestamp": "2024-01-02T10:00:00+00:00", "open": "100", "high": "102", "low": "98", "close": "101",
        "volume": 200,
    }
    same_session = Candle(TEST_ORIGIN + timedelta(minutes=15), 100, 102, 98, 101, 200)
    source = Source("synthetic", "Fixture", "1", {"seed": 0})
    with pytest.raises(ValueError, match="strictly increasing"):
        Dataset("TEST", (candle, same_session), source)
    with pytest.raises(ValueError, match="strictly increasing"):
        Dataset("TEST", candle_series([100, 101])[::-1], source)


def test_dataset_metadata_copies_nested_inputs():
    parameters = {"seed": 1, "models": ["gbm"]}
    dataset = Dataset("TEST", candle_series([100, 101]), Source("synthetic", "Fixture", "1", parameters))
    parameters["models"].append("bear")
    exported = dataset.as_metadata()
    exported["metadata"]["models"].append("shock")
    assert dataset.as_metadata()["metadata"] == {"seed": 1, "models": ["gbm"]}
    assert json.loads(json.dumps(dataset.as_metadata()))["sha256"] == dataset.sha256


def test_historical_ingest_hash_and_session_calendar(tmp_path):
    path = tmp_path / "candles.csv"
    payload = CSV_HEADER + "2024-01-02T15:30:00+05:30,100,102,99,101,12\n2024-01-04T10:00:00Z,101,106,100,105,21\n"
    path.write_text(payload, encoding="utf-8")
    dataset = load_csv(path, **DECLARATIONS, expected_dates=[date(2024, 1, 2), date(2024, 1, 4)])
    metadata = dataset.as_metadata()
    assert metadata["kind"] == "historical"
    assert metadata["count"] == 2
    assert metadata["metadata"]["file_sha256"] == hashlib.sha256(payload.encode()).hexdigest()
    assert metadata["metadata"]["calendar_validation"] == "explicit session dates"
    with pytest.raises(ValueError, match="session calendar"):
        load_csv(path, **DECLARATIONS, expected_dates=[date(2024, 1, day) for day in (2, 3, 4)])
    with pytest.raises(ValueError, match="requires provider"):
        load_csv(path, **(DECLARATIONS | {"rights": ""}))


@pytest.mark.parametrize("line", [
    "2024-01-02,100,102,99,101,12\n",
    "2024-01-02T10:00:00Z,100,102,99,101,12.0\n",
    "2024-01-02T10:00:00Z,100,102,99,101,12,unrecognized\n",
])
def test_csv_rejects_malformed_rows(tmp_path, line):
    path = tmp_path / "candles.csv"
    path.write_text(CSV_HEADER + line, encoding="utf-8")
    with pytest.raises(ValueError, match="row 2"):
        load_csv(path, **DECLARATIONS)


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_synthetic_scenarios_are_seeded_and_valid(scenario):
    first = synthetic_dataset(17, 80, scenario)
    repeat = synthetic_dataset(17, 80, scenario)
    other = synthetic_dataset(18, 80, scenario)
    assert first.sha256 == repeat.sha256
    assert first.candles == repeat.candles
    assert first.sha256 != other.sha256
    assert first.as_metadata()["metadata"]["seed"] == 17
    assert first.as_metadata()["metadata"]["parameters"]["scenario"] == scenario
    assert all(candle.timestamp.weekday() < 5 for candle in first.candles)
    assert all(candle.low <= min(candle.open, candle.close) <= max(candle.open, candle.close) <= candle.high
               for candle in first.candles)


def test_synthetic_market_common_innovations_increase_correlation():
    def pairwise_correlation(level):
        market = synthetic_market(seed=199, periods=500, scenario="gbm", symbols=("AAA", "BBB"), correlation=level)
        returns = [simple_returns([bar.close for bar in dataset.candles]) for dataset in market]
        return covariance_correlation(returns)["correlation"][0][1]

    assert abs(pairwise_correlation(0)) < 0.2
    assert pairwise_correlation(0.9) > 0.8


def test_replay_exposes_only_prefix_and_stops_at_end():
    dataset = synthetic_dataset(3, 5)
    replay = Replay(dataset, warmup=2)
    assert replay.visible == dataset.candles[:2]
    for index in range(2, 5):
        assert replay.step() == dataset.candles[index]
        assert replay.visible == dataset.candles[:index + 1]
    assert replay.complete
    assert replay.step() is None
    replay.reset()
    assert replay.visible == dataset.candles[:2]
    assert not replay.complete


def test_chronological_partition_and_purging():
    splits = chronological_split(100, gap=3)
    assert splits == {"train": slice(0, 60), "validation": slice(63, 80), "holdout": slice(83, 100)}
    with pytest.raises(ValueError, match="partition"):
        chronological_split(100, gap=20)
    assert chronological_split(3) == {"train": slice(0, 1), "validation": slice(1, 2), "holdout": slice(2, 3)}


def test_returns_and_performance_reference_case():
    equity = [100.0, 110.0, 99.0]
    assert simple_returns(equity) == pytest.approx([0.1, -0.1])
    assert log_returns(equity) == pytest.approx([math.log(1.1), math.log(0.9)])
    assert compound_returns([0.1, -0.1]) == pytest.approx(-0.01)
    metrics = performance_metrics(equity, periods_per_year=2)
    assert metrics["total_return"] == pytest.approx(-0.01)
    assert metrics["annualized_return"] == pytest.approx(-0.01)
    assert metrics["annualized_volatility"] == pytest.approx(0.20)
    assert metrics["max_drawdown"] == pytest.approx(0.10)
    assert metrics["sharpe"] == pytest.approx(0)
    assert metrics["sortino"] == pytest.approx(0)
    assert metrics["calmar"] == pytest.approx(-0.10)
    assert performance_metrics([100])["annualized_volatility"] is None
    assert performance_metrics([100, 100, 100])["sharpe"] is None
    assert performance_metrics([100, 10_000])["annualized_return"] is None


def test_trade_metrics_reference_case():
    result = trade_metrics([100, -40, 0], [2, 4, 3], traded_value=350, equity=[100, 200, 300])
    assert result == pytest.approx({"closed_trades": 3, "win_rate": 1 / 3, "profit_factor": 2.5,
                                    "expectancy": 20, "mean_trade_duration": 3, "turnover": 1.75})


def test_covariance_and_correlation_reference_case():
    result = covariance_correlation([[1, 2, 3], [10, 8, 6], [4, 4, 4]])
    assert result["covariance"] == [[1, -2, 0], [-2, 4, 0], [0, 0, 0]]
    assert result["correlation"][0][:2] == pytest.approx([1, -1])
    assert result["correlation"][2] == [None, None, None]


def test_indicators_are_aligned_and_ignore_future_candles():
    candles = candle_series(list(range(100, 142)))
    prefix = indicators(candles[:34], window=3)
    full = indicators(candles, window=3)
    assert all(full[key][:34] == values for key, values in prefix.items())
    assert full["sma"][:4] == [None, None, 101, 102]
    assert full["rsi"][:4] == [None, None, None, 100]
    assert full["macd"][24:27] == [None, 7, 7]
    assert full["macd_signal"][32:35] == [None, 7, 7]
    assert full["macd_histogram"][33] == 0
    assert all(len(values) == 0 for values in indicators(()).values())


def test_strategy_targets_and_warmup():
    rise = candle_series([100, 102, 104, 106, 108])
    fall = candle_series([100, 103, 106, 70])
    assert strategy_signal("buy_and_hold", ()) == 0
    assert strategy_signal("buy_and_hold", rise) == 1
    assert strategy_signal("moving_average", rise[:2], fast=2, slow=3) == 0
    assert strategy_signal("moving_average", rise, fast=2, slow=3) == 1
    assert strategy_signal("momentum", rise, slow=3) == 1
    assert strategy_signal("mean_reversion", fall, slow=3) == 1
    assert Decimal(0) < strategy_signal("volatility_target", fall, slow=3) < Decimal(1)
    assert strategy_signal("volatility_target", candle_series([105, 105, 105]), slow=2) == 0

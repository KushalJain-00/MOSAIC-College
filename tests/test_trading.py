from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace

import pytest

from packages.quant.market_data import Candle
from packages.quant.trading import ExecutionPolicy, RiskPolicy, TradingBook, TradingError


SYMBOL = "SIM"
ZERO_COSTS = ExecutionPolicy(spread_bps=0, slippage_bps=0, fee_bps=0, participation_bps=10_000)
UNCONCENTRATED = RiskPolicy(max_position_bps=10_000, max_drawdown_bps=10_000)


def candle(day, opened=100, *, high=None, low=None, close=None, volume=1_000):
    timestamp = datetime(2024, 1, 2, 10, tzinfo=timezone.utc) + timedelta(days=day)
    close = opened if close is None else close
    return Candle(timestamp, opened, max(opened, close) if high is None else high,
                  min(opened, close) if low is None else low, close, volume)


def test_next_bar_weighted_cost_fees_realization_and_cash_reconciliation():
    execution = ExecutionPolicy(spread_bps=0, slippage_bps=0, fee_bps=10, participation_bps=10_000)
    with TradingBook(initial_cash_paise=100_000, policy=UNCONCENTRATED, execution=execution) as book:
        book.process_bar(SYMBOL, candle(0))
        buy = book.submit_order(SYMBOL, "buy", 3)
        assert book.snapshot()["reserved_cash_paise"] == 30_030
        assert book.snapshot()["buying_power_paise"] == 69_970
        assert book.process_bar(SYMBOL, candle(0))["duplicate"]
        assert book.fills() == []

        fill = book.process_bar(SYMBOL, candle(1))["fills"][0]
        assert (fill["order_id"], fill["quantity"], fill["price_paise"], fill["fee_paise"]) == (
            buy["id"], 3, 10_000, 30
        )
        assert book.order(buy["id"])["status"] == "filled"
        assert book.snapshot()["positions"][0]["cost_paise"] == 30_030

        book.submit_order(SYMBOL, "sell", 2)
        book.process_bar(SYMBOL, candle(2, 110))
        partial = book.snapshot()
        assert partial["cash_paise"] == 91_948
        assert partial["equity_paise"] == 102_948
        assert partial["realized_pnl_paise"] == 1_958
        assert partial["unrealized_pnl_paise"] == 990
        assert partial["pnl_paise"] == partial["realized_pnl_paise"] + partial["unrealized_pnl_paise"]
        assert partial["positions"][0]["quantity"] == 1

        book.submit_order(SYMBOL, "sell", 1)
        book.process_bar(SYMBOL, candle(3, 95))
        final = book.snapshot()
        assert final["positions"] == []
        assert final["cash_paise"] == final["equity_paise"] == 101_438
        assert final["realized_pnl_paise"] == final["pnl_paise"] == 1_438
        assert sum(row["amount_paise"] for row in book.ledger()) == final["cash_paise"]
        assert [row["fee_paise"] for row in book.fills()] == [30, 22, 10]


def test_pretrade_missing_mark_inventory_cash_leverage_and_stale_market_checks():
    with TradingBook(initial_cash_paise=100_000, policy=UNCONCENTRATED, execution=ZERO_COSTS) as book:
        assert book.submit_order(SYMBOL, "buy", 1)["reason"] == "missing_market_mark"
        book.process_bar(SYMBOL, candle(0))
        book.process_bar("OTHER", candle(0))
        assert book.submit_order(SYMBOL, "sell", 1)["reason"] == "insufficient_inventory"
        accepted = book.submit_order(SYMBOL, "buy", 6)
        assert accepted["status"] == "accepted"
        assert book.submit_order("OTHER", "buy", 5)["reason"] == "insufficient_buying_power"
        book.process_bar("OTHER", candle(8))
        assert book.submit_order(SYMBOL, "buy", 1)["reason"] == "stale_market_mark"
        assert book.submit_order("OTHER", "buy", 1)["reason"] == "stale_market_mark"

    policy = RiskPolicy(max_position_bps=10_000, max_gross_leverage_bps=5_000)
    with TradingBook(initial_cash_paise=100_000, policy=policy, execution=ZERO_COSTS) as book:
        book.process_bar(SYMBOL, candle(0))
        assert book.submit_order(SYMBOL, "buy", 6)["reason"] == "gross_leverage_limit"
        assert book.submit_order(SYMBOL, "buy", 5)["status"] == "accepted"


def test_fill_time_gap_can_reject_pretrade_approval_and_release_cash():
    with TradingBook(initial_cash_paise=100_000, execution=ZERO_COSTS) as book:
        book.process_bar(SYMBOL, candle(0))
        too_large = book.submit_order(SYMBOL, "buy", 3)
        assert too_large["reason"] == "concentration_limit"
        order = book.submit_order(SYMBOL, "buy", 2)
        assert order["status"] == "accepted"
        assert book.process_bar(SYMBOL, candle(1, 150))["fills"] == []
        assert book.order(order["id"])["reason"] == "fill_risk:concentration_limit"
        assert book.snapshot()["reserved_cash_paise"] == 0
        assert book.snapshot()["equity_paise"] == 100_000


def test_fees_on_another_symbol_cannot_breach_an_existing_concentration_limit():
    execution = ExecutionPolicy(spread_bps=0, slippage_bps=0, fee_bps=20, participation_bps=10_000)
    with TradingBook(initial_cash_paise=10_000_000, execution=execution) as book:
        book.process_bar("AAA", candle(0, Decimal("100.34")))
        book.process_bar("BBB", candle(0))
        assert book.submit_order("AAA", "buy", 249)["status"] == "accepted"
        book.process_bar("AAA", candle(1, Decimal("100.34")))
        book.process_bar("BBB", candle(1))
        assert book.snapshot()["positions"][0]["weight_bps"] == 2_500
        assert book.submit_order("BBB", "buy", 50)["reason"] == "concentration_limit"
        assert book.submit_order("AAA", "sell", 1)["status"] == "accepted"


def test_partial_fills_share_liquidity_and_release_reservations_on_cancel():
    execution = ExecutionPolicy(spread_bps=0, slippage_bps=0, fee_bps=0, participation_bps=1_000)
    with TradingBook(execution=execution) as book:
        book.process_bar(SYMBOL, candle(0))
        first = book.submit_order(SYMBOL, "buy", 4)
        second = book.submit_order(SYMBOL, "buy", 4)
        bar = book.process_bar(SYMBOL, candle(1, volume=30))
        assert [(fill["order_id"], fill["quantity"]) for fill in bar["fills"]] == [(first["id"], 3)]
        assert book.order(first["id"])["status"] == "partially_filled"
        assert book.order(second["id"])["status"] == "accepted"
        bar = book.process_bar(SYMBOL, candle(2, volume=30))
        assert [(fill["order_id"], fill["quantity"]) for fill in bar["fills"]] == [
            (first["id"], 1), (second["id"], 2)
        ]
        assert book.snapshot()["reserved_cash_paise"] == 20_000
        assert book.cancel_order(second["id"])["status"] == "cancelled"
        assert book.cancel_order(second["id"])["filled_quantity"] == 2
        assert book.process_bar(SYMBOL, candle(3))["fills"] == []
        assert book.snapshot()["reserved_cash_paise"] == 0


def test_marketable_limits_price_improvement_stops_and_no_ambiguous_stop_limit_fill():
    with TradingBook(execution=ZERO_COSTS) as book:
        book.process_bar(SYMBOL, candle(0))
        limit = book.submit_order(SYMBOL, "buy", 1, order_type="limit", limit_price=95)
        assert not book.process_bar(SYMBOL, candle(1, 100, low=96))["fills"]
        offer = book.process_bar(SYMBOL, candle(2, 94))
        assert [(x["order_id"], x["price_paise"]) for x in offer["fills"]] == [(limit["id"], 9_400)]
        stop = book.submit_order(SYMBOL, "sell", 1, order_type="stop", stop_price=90)
        assert book.process_bar(SYMBOL, candle(3, 85))["fills"][0]["price_paise"] == 8_500
        assert book.order(stop["id"])["triggered"]

        stop_limit = book.submit_order(SYMBOL, "buy", 1, order_type="stop_limit", stop_price=100, limit_price=102)
        assert not book.process_bar(SYMBOL, candle(4, 99, high=110, low=98))["fills"]
        assert book.order(stop_limit["id"])["triggered"]
        assert book.process_bar(SYMBOL, candle(5, 101))["fills"][0]["price_paise"] == 10_100


def test_day_expiry_lot_granularity_and_remaining_risk():
    execution = ExecutionPolicy(
        spread_bps=0, slippage_bps=0, fee_bps=0, participation_bps=10_000, minimum_quantity=2
    )
    with TradingBook(execution=execution) as book:
        book.process_bar(SYMBOL, candle(0))
        odd_lot = book.submit_order(SYMBOL, "buy", 3)
        assert odd_lot["reason"] == "invalid_lot_quantity"
        order = book.submit_order(SYMBOL, "buy", 4, time_in_force="day")
        result = book.process_bar(SYMBOL, candle(1, volume=3))
        assert [fill["quantity"] for fill in result["fills"]] == [2]
        assert book.order(order["id"])["status"] == "expired"
        assert book.snapshot()["positions"][0]["quantity"] == 2
        assert book.snapshot()["reserved_cash_paise"] == 0

    policy = RiskPolicy(max_position_bps=10_000, max_order_notional_paise=50_000)
    with TradingBook(policy=policy, execution=ZERO_COSTS) as book:
        book.process_bar(SYMBOL, candle(0))
        order = book.submit_order(SYMBOL, "buy", 5)
        assert len(book.process_bar(SYMBOL, candle(1, volume=2))["fills"]) == 1
        assert not book.process_bar(SYMBOL, candle(2, 110, volume=3))["fills"]
        assert book.order(order["id"])["status"] == "cancelled"
        assert book.order(order["id"])["reason"] == "fill_risk:order_notional_limit"


def test_operator_kill_switch_preserves_position_and_audit_and_can_reset():
    with TradingBook(execution=ZERO_COSTS) as book:
        book.process_bar(SYMBOL, candle(0))
        book.submit_order(SYMBOL, "buy", 1)
        book.process_bar(SYMBOL, candle(1))
        before = book.snapshot()
        pending = book.submit_order(SYMBOL, "buy", 1)
        killed = book.set_kill_switch(True)
        assert killed["kill_switch"]
        assert killed["positions"] == before["positions"]
        assert book.order(pending["id"])["reason"] == "kill_switch"
        assert book.submit_order(SYMBOL, "sell", 1)["reason"] == "kill_switch"
        assert book.process_bar(SYMBOL, candle(2))["fills"] == []
        assert not book.set_kill_switch(False)["kill_switch"]
        assert book.submit_order(SYMBOL, "sell", 1)["status"] == "accepted"
        assert [event["kind"] for event in book.events() if event["kind"].startswith("kill_switch")] == [
            "kill_switch_enabled", "kill_switch_disabled"
        ]


def test_drawdown_activates_kill_switch_and_stress_is_nonmutating():
    policy = RiskPolicy(max_position_bps=10_000, max_drawdown_bps=1_000)
    with TradingBook(initial_cash_paise=100_000, policy=policy, execution=ZERO_COSTS) as book:
        book.process_bar(SYMBOL, candle(0))
        book.submit_order(SYMBOL, "buy", 5)
        book.process_bar(SYMBOL, candle(1))
        before = book.snapshot()
        shock = book.stress(-30)
        assert shock["drawdown_limit_breached"] and shock["loss_paise"] == 15_000
        assert shock["source_kind"] == "synthetic"
        assert before == book.snapshot()
        pending = book.submit_order(SYMBOL, "sell", 5)
        assert book.process_bar(SYMBOL, candle(2, 70))["fills"] == []
        assert book.snapshot()["drawdown_bps"] == 1_500
        assert book.order(pending["id"])["status"] == "cancelled"
        with pytest.raises(TradingError, match="drawdown"):
            book.set_kill_switch(False)
        book.process_bar(SYMBOL, candle(3, 105))
        assert not book.set_kill_switch(False)["kill_switch"]


def test_bar_rollback_replay_and_persistent_order_idempotency(tmp_path, monkeypatch):
    path = tmp_path / "paper.sqlite"
    with TradingBook(path, execution=ZERO_COSTS) as book:
        book.process_bar(SYMBOL, candle(0))
        first = book.submit_order(SYMBOL, "buy", 1, client_order_id="request")
        before = book.snapshot()
        event = book._event

        def injected_failure(kind, detail, order_id=None):
            if kind == "order_filled":
                raise RuntimeError("injected audit failure")
            return event(kind, detail, order_id)

        with monkeypatch.context() as patch:
            patch.setattr(book, "_event", injected_failure)
            with pytest.raises(RuntimeError, match="injected audit failure"):
                book.process_bar(SYMBOL, candle(1))

        assert book.snapshot() == before
        assert book.fills() == []
        assert len(book.ledger()) == 1
        assert len(book.process_bar(SYMBOL, candle(1))["fills"]) == 1
    with TradingBook(path) as reopened:
        second = reopened.submit_order(SYMBOL, "buy", 1, client_order_id="request")
        assert (second["id"], second["status"]) == (first["id"], "filled")
        with pytest.raises(TradingError, match="different request"):
            reopened.submit_order(SYMBOL, "buy", 2, client_order_id="request")
        assert reopened.process_bar(SYMBOL, candle(1))["duplicate"]
        with pytest.raises(TradingError, match="conflicting bar"):
            reopened.process_bar(SYMBOL, candle(1, 101))
        with pytest.raises(TradingError, match="precedes"):
            reopened.process_bar("OTHER", candle(0))
        assert len(reopened.fills()) == 1


def test_concurrent_connections_cannot_double_send_or_fill(tmp_path):
    path = tmp_path / "paper.sqlite"
    with TradingBook(path) as left, TradingBook(path) as right, ThreadPoolExecutor(2) as pool:
        left.process_bar(SYMBOL, candle(0))

        def submit(book):
            return book.submit_order(SYMBOL, "buy", 1, client_order_id="concurrent")["id"]

        def replay(book):
            return book.process_bar(SYMBOL, candle(1))

        assert list(pool.map(submit, (left, right))) == [1, 1]
        results = list(pool.map(replay, (left, right)))
        assert sorted(result["duplicate"] for result in results) == [False, True]
        assert len(left.fills()) == len(right.fills()) == 1
        assert len(left.ledger()) == 2


def test_bad_inputs_leave_book_state_intact():
    with TradingBook() as book:
        book.process_bar(SYMBOL, candle(0))
        before = book.snapshot()
        with pytest.raises(TradingError):
            book.submit_order(SYMBOL, "buy", True)
        with pytest.raises(TradingError):
            book.submit_order(SYMBOL, "buy", 1, order_type="limit", limit_price="1e1000000")
        with pytest.raises(TradingError):
            book.submit_order(
                SYMBOL, "buy", 1, order_type="limit", limit_price="0.004999999999999999999999999999999"
            )
        with pytest.raises(TradingError):
            book.submit_order(SYMBOL, "buy", 1, order_type="stop")
        malformed = SimpleNamespace(timestamp=candle(1).timestamp, open=Decimal("NaN"),
                                    high=Decimal(100), low=Decimal(100), close=Decimal(100), volume=10)
        with pytest.raises(TradingError):
            book.process_bar(SYMBOL, malformed)
        assert book.snapshot() == before
        assert book.orders() == []

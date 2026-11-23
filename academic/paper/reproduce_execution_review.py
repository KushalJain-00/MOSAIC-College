"""Reproduce selected trading invariants against independent hand calculations."""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from packages.quant.market_data import Candle  # noqa: E402
from packages.quant.trading import ExecutionPolicy, TradingBook  # noqa: E402

EXECUTION = ExecutionPolicy(spread_bps=0, slippage_bps=0, fee_bps=20, participation_bps=1_000)
INITIAL = 10_000_000


def candle(day: int, opened: str, close: str, volume: int) -> Candle:
    from decimal import Decimal

    open_price, close_price = Decimal(opened), Decimal(close)
    timestamp = datetime(2025, 1, 6, 10, tzinfo=UTC) + timedelta(days=day)
    return Candle(timestamp, open_price, max(open_price, close_price), min(open_price, close_price), close_price, volume)


def reconciliation() -> dict:
    """Buy in two pieces, sell in two pieces, then reconcile every movement."""
    with TradingBook(initial_cash_paise=INITIAL, execution=EXECUTION) as book:
        book.process_bar("REVIEW", candle(0, "100", "100", 60))
        order = book.submit_order("REVIEW", "buy", 10, client_order_id="independent-buy")
        assert order["status"] == "accepted"
        assert book.snapshot()["reserved_cash_paise"] == 100_200
        assert book.submit_order("REVIEW", "buy", 10, client_order_id="independent-buy") == order

        first_bar = candle(1, "100", "102", 60)
        report = book.process_bar("REVIEW", first_bar)
        partial = book.snapshot()
        assert report["fills"][0]["quantity"] == 6
        assert book.order(order["id"])["status"] == "partially_filled"
        assert partial["cash_paise"] == 9_939_880
        assert partial["reserved_cash_paise"] == 40_080
        assert partial["equity_paise"] == 10_001_080
        events = book.events()
        assert book.process_bar("REVIEW", first_bar)["duplicate"] is True
        assert book.snapshot() == partial and book.events() == events

        book.process_bar("REVIEW", candle(2, "100.25", "105", 40))
        position = book.snapshot()["positions"][0]
        assert position["cost_paise"] == 100_304
        assert book.order(order["id"])["status"] == "filled"
        book.submit_order("REVIEW", "sell", 3)
        book.process_bar("REVIEW", candle(3, "105", "105", 30))
        assert book.snapshot()["positions"][0]["cost_paise"] == 70_213
        book.submit_order("REVIEW", "sell", 7)
        book.process_bar("REVIEW", candle(4, "106", "106", 70))
        fills = book.fills()
        ledger = book.ledger()
        account = book.snapshot()
        assert [fill["quantity"] for fill in fills] == [6, 4, 3, 7]
        assert [fill["fee_paise"] for fill in fills] == [120, 84, 63, 154]
        assert [entry["amount_paise"] for entry in ledger] == [INITIAL, -60_120, -40_184, 31_437, 74_046]
        assert account["cash_paise"] == account["equity_paise"] == 10_005_179
        assert account["realized_pnl_paise"] == 5_179 and not account["positions"]
        assert sum(entry["amount_paise"] for entry in ledger) == ledger[-1]["balance_paise"]
        return {
            "final_account": account,
            "fills": fills,
            "cash_ledger": ledger,
            "duplicate_bar_idempotent": True,
            "duplicate_order_key_idempotent": True,
        }


def fill_time_gap() -> dict:
    """A 25% position limit accepts INR 20,000 and rejects INR 40,000 at the gap."""
    with TradingBook(initial_cash_paise=INITIAL, execution=EXECUTION) as book:
        book.process_bar("REVIEW", candle(0, "100", "100", 5_000))
        order = book.submit_order("REVIEW", "buy", 200)
        assert order["status"] == "accepted"
        report = book.process_bar("REVIEW", candle(1, "200", "200", 5_000))
        final_order = book.order(order["id"])
        account = book.snapshot()
        assert final_order["reason"] == "fill_risk:concentration_limit"
        assert final_order["status"] == "rejected"
        assert not report["fills"] and not account["positions"]
        assert account["cash_paise"] == INITIAL and account["reserved_cash_paise"] == 0
        return {"submitted_status": order["status"], "final_order": final_order, "cash_paise": account["cash_paise"]}


def atomic_rollback(path: Path) -> dict:
    """Inject a ledger-write failure under SQLite and retry the same bar."""
    with TradingBook(path, initial_cash_paise=INITIAL, execution=EXECUTION) as book:
        book.process_bar("REVIEW", candle(0, "100", "100", 100))
        order = book.submit_order("REVIEW", "buy", 1)
        before = book.snapshot(), book.orders(), book.fills(), book.ledger(), book.events()
        next_bar = candle(1, "100", "101", 100)
        with sqlite3.connect(path) as control:
            control.execute(
                "CREATE TRIGGER fail_review BEFORE INSERT ON cash_ledger "
                "BEGIN SELECT raise(ABORT, 'independent ledger failure'); END"
            )
        try:
            book.process_bar("REVIEW", next_bar)
        except sqlite3.IntegrityError as error:
            assert "independent ledger failure" in str(error)
        else:
            raise AssertionError("Injected ledger failure did not abort")
        assert (book.snapshot(), book.orders(), book.fills(), book.ledger(), book.events()) == before
        with sqlite3.connect(path) as control:
            control.execute("DROP TRIGGER fail_review")
        retried = book.process_bar("REVIEW", next_bar)
        assert len(retried["fills"]) == 1
        assert book.order(order["id"])["status"] == "filled"
        assert len(book.fills()) == 1 and len(book.ledger()) == 2
        assert book.process_bar("REVIEW", next_bar)["duplicate"] is True
        return {"rolled_back_all_observable_state": True, "exactly_one_fill_after_retry": True, "retry": retried}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts/academic/independent-execution-check.json")
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=args.output.parent) as staging:
        evidence = {
            "reviewer": "Codex quant_labs agent, separate from execution_risk implementation owner",
            "method": "Independent hand calculations against a synthetic TradingBook fixture and SQLite failure injection",
            "scope": [
                "partial buy fills, fee rounding, proportional sell basis and cash/equity reconciliation",
                "bar and order idempotency",
                "gap recheck at simulated fill",
                "atomic rollback on cash-ledger error and exactly-once retry",
            ],
            "partial_fills": reconciliation(),
            "fill_time_gap": fill_time_gap(),
            "atomic_rollback": atomic_rollback(Path(staging) / "review.sqlite3"),
        }
    args.output.write_text(json.dumps(evidence, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

"""Transactional paper execution and long-only INR accounting."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
import json
import re
import sqlite3
from threading import RLock
from typing import TYPE_CHECKING, Iterator

if TYPE_CHECKING:
    from packages.quant.market_data import Candle

BPS = 10_000
INITIAL_CASH_PAISE = 1_000_000_000
MAX_PAISE = 10**15
MAX_PRICE_PAISE = 10**9
MAX_QUANTITY = 10**9
MAX_VOLUME = 10**15
ACTIVE = ("accepted", "partially_filled")
MIGRATION = Path(__file__).resolve().parents[2] / "apps/api/migrations/001_trading.sql"


class TradingError(ValueError):
    """Invalid or inconsistent paper trading operation."""


def _integer(value: int, label: str, low: int, high: int) -> int:
    if type(value) is not int or not low <= value <= high:
        raise TradingError(f"{label} must be an integer between {low} and {high}")
    return value


def _symbol(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Z0-9][A-Z0-9._^-]{0,31}", value):
        raise TradingError("invalid symbol")
    return value


def _price(value: Decimal | str | int, label: str) -> int:
    try:
        amount = Decimal(str(value))
        if amount.is_finite() and 0 < amount <= Decimal(MAX_PRICE_PAISE) / 100:
            paise = amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) * 100
            if paise > 0:
                return int(paise)
    except InvalidOperation:
        pass
    raise TradingError(f"{label} must round to a positive INR price within the supported range")


def _timestamp(value: datetime) -> str:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise TradingError("bar timestamp must be timezone-aware")
    return value.astimezone(timezone.utc).isoformat(timespec="microseconds")


def _ceil(numerator: int, denominator: int = BPS) -> int:
    return -(-numerator // denominator)


@dataclass(frozen=True)
class RiskPolicy:
    max_gross_leverage_bps: int = 10_000
    max_position_bps: int = 2_500
    max_drawdown_bps: int = 2_000
    max_order_notional_paise: int | None = None
    max_mark_age_days: int = 5

    def __post_init__(self) -> None:
        for label in ("max_gross_leverage_bps", "max_position_bps", "max_drawdown_bps"):
            _integer(getattr(self, label), label, 1, BPS)
        _integer(self.max_mark_age_days, "max_mark_age_days", 1, 365)
        if self.max_order_notional_paise is not None:
            _integer(self.max_order_notional_paise, "max_order_notional_paise", 1, MAX_PAISE)


@dataclass(frozen=True)
class ExecutionPolicy:
    spread_bps: int = 4
    slippage_bps: int = 2
    fee_bps: int = 5
    participation_bps: int = 1_000
    minimum_quantity: int = 1

    def __post_init__(self) -> None:
        for label in ("spread_bps", "slippage_bps", "fee_bps"):
            _integer(getattr(self, label), label, 0, 1_000)
        _integer(self.participation_bps, "participation_bps", 1, BPS)
        _integer(self.minimum_quantity, "minimum_quantity", 1, MAX_QUANTITY)


class TradingBook:
    """Keeps market, risk, order and accounting changes in one SQLite transaction."""

    def __init__(
        self,
        path: str | Path = ":memory:",
        *,
        initial_cash_paise: int = INITIAL_CASH_PAISE,
        policy: RiskPolicy | None = None,
        execution: ExecutionPolicy | None = None,
    ):
        _integer(initial_cash_paise, "initial_cash_paise", 1, MAX_PAISE)
        self._lock = RLock()
        self._db = sqlite3.connect(path, isolation_level=None, check_same_thread=False, timeout=10)
        self._db.row_factory = sqlite3.Row
        try:
            self._db.execute("PRAGMA foreign_keys = ON")
            version = self._db.execute("PRAGMA user_version").fetchone()[0]
            if version not in (0, 1):
                raise TradingError(f"unsupported trading schema version {version}")
            if version == 0:
                self._db.executescript(MIGRATION.read_text(encoding="utf-8"))
            with self._transaction(write=True):
                book = self._db.execute("SELECT * FROM book WHERE id = 1").fetchone()
                if book is None:
                    self.policy = policy or RiskPolicy()
                    self.execution = execution or ExecutionPolicy()
                    self._db.execute(
                        """INSERT INTO book VALUES (1, ?, ?, ?, 0, 0, ?, ?)""",
                        (
                            initial_cash_paise, initial_cash_paise, initial_cash_paise,
                            json.dumps(asdict(self.policy)), json.dumps(asdict(self.execution)),
                        ),
                    )
                    self._db.execute(
                        "INSERT INTO cash_ledger (amount_paise, balance_paise) VALUES (?, ?)",
                        (initial_cash_paise, initial_cash_paise),
                    )
                    self._event("account_opened", {"initial_cash_paise": initial_cash_paise})
                else:
                    self.policy = RiskPolicy(**json.loads(book["risk_policy"]))
                    self.execution = ExecutionPolicy(**json.loads(book["execution_policy"]))
                    if (policy is not None and policy != self.policy) or (
                        execution is not None and execution != self.execution
                    ):
                        raise TradingError("supplied policy conflicts with the existing book")
        except BaseException:
            self.close()
            raise

    def __enter__(self) -> TradingBook:
        return self

    def __exit__(self, *_exc) -> None:
        self.close()

    def close(self) -> None:
        with self._lock:
            self._db.close()

    @contextmanager
    def _transaction(self, *, write: bool = False) -> Iterator[None]:
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            try:
                yield
                self._db.commit()
            except BaseException:
                self._db.rollback()
                raise

    def _clock(self) -> str | None:
        return self._db.execute("SELECT max(timestamp) FROM marks").fetchone()[0]

    def _event(self, kind: str, detail: dict, order_id: int | None = None) -> None:
        self._db.execute(
            "INSERT INTO events (timestamp, order_id, kind, detail) VALUES (?, ?, ?, ?)",
            (self._clock(), order_id, kind, json.dumps(detail, sort_keys=True)),
        )

    def _account(self) -> sqlite3.Row:
        return self._db.execute("SELECT * FROM book WHERE id = 1").fetchone()

    def _positions(self) -> list[dict]:
        rows = self._db.execute(
            """SELECT positions.*, marks.price_paise AS mark_price_paise
               FROM positions JOIN marks USING (symbol) ORDER BY symbol"""
        )
        return [
            {
                **dict(row),
                "market_value_paise": row["quantity"] * row["mark_price_paise"],
                "unrealized_pnl_paise": row["quantity"] * row["mark_price_paise"] - row["cost_paise"],
            }
            for row in rows
        ]

    def _active_orders(self, *, exclude: int | None = None) -> list[sqlite3.Row]:
        return list(self._db.execute(
            """SELECT * FROM orders WHERE status IN (?, ?) AND id IS NOT ? ORDER BY id""",
            (*ACTIVE, exclude),
        ))

    def _fee(self, notional: int, quantity: int = 1) -> int:
        # Fee rounds per share so reservations remain additive over partial fills.
        return _ceil((notional // quantity) * self.execution.fee_bps) * quantity

    def _market_price(self, reference: int, side: str) -> int:
        friction = _ceil(self.execution.spread_bps, 2) + self.execution.slippage_bps
        if side == "buy":
            return _ceil(reference * (BPS + friction))
        return max(1, reference * (BPS - friction) // BPS)

    def _reserve_price(self, side: str, order_type: str, mark: int,
                       limit: int | None, stop: int | None) -> int:
        if side == "sell":
            return 0
        if order_type in ("limit", "stop_limit"):
            return limit
        return self._market_price(max(mark, stop or 0), side)

    def _outstanding(self, order: sqlite3.Row) -> int:
        return order["quantity"] - order["filled_quantity"]

    def _stale(self, timestamp: str, clock: str) -> bool:
        return datetime.fromisoformat(clock) - datetime.fromisoformat(timestamp) > timedelta(
            days=self.policy.max_mark_age_days
        )

    def _reservation(self, quantity: int, price: int) -> int:
        return quantity * price + self._fee(quantity * price, quantity) if quantity else 0

    def _risk_reason(
        self,
        *,
        symbol: str,
        side: str,
        quantity: int,
        price: int,
        exclude: int | None = None,
        own_remaining: int = 0,
        own_reserve_price: int = 0,
    ) -> str | None:
        account = self._account()
        if account["kill_switch"]:
            return "kill_switch"
        if self.policy.max_order_notional_paise is not None:
            executed = self._db.execute(
                "SELECT COALESCE(sum(quantity * price_paise), 0) FROM fills WHERE order_id = ?",
                (exclude,),
            ).fetchone()[0]
            estimated = quantity * price + own_remaining * (own_reserve_price or price)
            if executed + estimated > self.policy.max_order_notional_paise:
                return "order_notional_limit"
        active = self._active_orders(exclude=exclude)
        positions = self._positions()
        position = next((item for item in positions if item["symbol"] == symbol), None)
        if side == "sell":
            reserved = sum(self._outstanding(item) for item in active
                           if item["side"] == "sell" and item["symbol"] == symbol)
            if quantity + own_remaining + reserved > (position["quantity"] if position else 0):
                return "insufficient_inventory"
            return None

        marks = {row["symbol"]: row for row in self._db.execute("SELECT * FROM marks")}
        purchases = [
            (item["symbol"], self._outstanding(item), item["reserve_price_paise"])
            for item in active if item["side"] == "buy"
        ]
        purchases.append((symbol, quantity, price))
        if own_remaining:
            purchases.append((symbol, own_remaining, own_reserve_price))
        assessed_symbols = {row["symbol"] for row in positions}
        assessed_symbols.update(instrument for instrument, _, _ in purchases)
        clock = self._clock()
        if any(self._stale(marks[instrument]["timestamp"], clock) for instrument in assessed_symbols):
            return "stale_market_mark"
        cash_required = sum(self._reservation(size, quote) for _, size, quote in purchases)
        if cash_required > account["cash_paise"]:
            return "insufficient_buying_power"

        exposures = {item["symbol"]: item["market_value_paise"] for item in positions}
        expected_equity = account["cash_paise"] + sum(exposures.values())
        for instrument, size, quote in purchases:
            # Reserve at the quoted maximum while counting market exposure at
            # the greater of the quote and mark. Omit favorable mark-to-fill gains.
            mark = marks[instrument]["price_paise"]
            expected_equity -= self._fee(size * quote, size) + size * max(0, quote - mark)
            exposures[instrument] = exposures.get(instrument, 0) + size * max(mark, quote)
        if sum(exposures.values()) * BPS > self.policy.max_gross_leverage_bps * expected_equity:
            return "gross_leverage_limit"
        if any(exposure * BPS > self.policy.max_position_bps * expected_equity
               for exposure in exposures.values()):
            return "concentration_limit"
        return None

    def _order(self, order_id: int) -> dict:
        row = self._db.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        if row is None:
            raise TradingError(f"unknown order {order_id}")
        return {**dict(row), "triggered": bool(row["triggered"]), "remaining_quantity": self._outstanding(row)}

    def submit_order(
        self,
        symbol: str,
        side: str,
        quantity: int,
        *,
        order_type: str = "market",
        limit_price: Decimal | str | int | None = None,
        stop_price: Decimal | str | int | None = None,
        client_order_id: str | None = None,
        time_in_force: str = "gtc",
    ) -> dict:
        symbol = _symbol(symbol)
        _integer(quantity, "quantity", 1, MAX_QUANTITY)
        if side not in ("buy", "sell"):
            raise TradingError("side must be buy or sell")
        if order_type not in ("market", "limit", "stop", "stop_limit"):
            raise TradingError("unsupported order type")
        if time_in_force not in ("gtc", "day"):
            raise TradingError("time_in_force must be gtc or day")
        if client_order_id is not None and (
            not isinstance(client_order_id, str) or not client_order_id.strip() or len(client_order_id) > 100
        ):
            raise TradingError("client_order_id must contain between 1 and 100 characters")
        if (order_type in ("limit", "stop_limit")) != (limit_price is not None):
            raise TradingError("limit_price is required only for limit and stop_limit orders")
        if (order_type in ("stop", "stop_limit")) != (stop_price is not None):
            raise TradingError("stop_price is required only for stop and stop_limit orders")
        limit = _price(limit_price, "limit_price") if limit_price is not None else None
        stop = _price(stop_price, "stop_price") if stop_price is not None else None

        with self._transaction(write=True):
            if client_order_id is not None:
                previous = self._db.execute(
                    "SELECT * FROM orders WHERE client_order_id = ?", (client_order_id,)
                ).fetchone()
                if previous is not None:
                    fields = ("symbol", "side", "quantity", "order_type", "limit_price_paise",
                              "stop_price_paise", "time_in_force")
                    if tuple(previous[key] for key in fields) != (
                        symbol, side, quantity, order_type, limit, stop, time_in_force
                    ):
                        raise TradingError("client_order_id is already associated with a different request")
                    return self._order(previous["id"])

            mark = self._db.execute(
                "SELECT price_paise, timestamp FROM marks WHERE symbol = ?", (symbol,)
            ).fetchone()
            reserve = self._reserve_price(side, order_type, mark[0], limit, stop) if mark else 0
            if self._account()["kill_switch"]:
                reason = "kill_switch"
            elif mark is None:
                reason = "missing_market_mark"
            elif self._stale(mark["timestamp"], self._clock()):
                reason = "stale_market_mark"
            elif quantity % self.execution.minimum_quantity:
                reason = "invalid_lot_quantity"
            else:
                reason = self._risk_reason(
                    symbol=symbol, side=side, quantity=quantity, price=reserve or max(mark[0], limit or 0, stop or 0)
                )
            status = "rejected" if reason else "accepted"
            insert = self._db.execute(
                """INSERT INTO orders
                   (client_order_id, symbol, side, quantity, order_type, time_in_force,
                    limit_price_paise, stop_price_paise, reserve_price_paise, status, submitted_at, reason)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (client_order_id, symbol, side, quantity, order_type, time_in_force,
                 limit, stop, reserve, status, self._clock(), reason),
            )
            order_id = insert.lastrowid
            self._event("order_submitted", {"symbol": symbol, "side": side, "quantity": quantity}, order_id)
            self._event(f"order_{status}", {"reason": reason} if reason else {}, order_id)
            return self._order(order_id)

    def _finish(self, order: sqlite3.Row, status: str, reason: str) -> None:
        self._db.execute(
            "UPDATE orders SET status = ?, reason = ? WHERE id = ?", (status, reason, order["id"])
        )
        self._event(f"order_{status}", {"reason": reason}, order["id"])

    def cancel_order(self, order_id: int) -> dict:
        _integer(order_id, "order_id", 1, 2**63 - 1)
        with self._transaction(write=True):
            order = self._order(order_id)
            if order["status"] == "cancelled":
                return order
            if order["status"] not in ACTIVE:
                raise TradingError(f"order {order_id} is already {order['status']}")
            self._finish(order, "cancelled", "operator_cancelled")
            return self._order(order_id)

    def _set_kill_switch(self, enabled: bool, reason: str) -> None:
        if enabled == bool(self._account()["kill_switch"]):
            return
        self._db.execute("UPDATE book SET kill_switch = ? WHERE id = 1", (enabled,))
        self._event("kill_switch_enabled" if enabled else "kill_switch_disabled", {"reason": reason})
        if enabled:
            for order in self._active_orders():
                self._finish(order, "cancelled", "kill_switch")

    def set_kill_switch(self, enabled: bool) -> dict:
        if type(enabled) is not bool:
            raise TradingError("enabled must be boolean")
        with self._transaction(write=True):
            if not enabled and self._drawdown_bps() >= self.policy.max_drawdown_bps:
                raise TradingError("drawdown limit prevents resetting the kill switch")
            self._set_kill_switch(enabled, "operator")
            return self._snapshot()

    def _execution_price(self, order: sqlite3.Row, opened: int, high: int, low: int) -> int | None:
        side = order["side"]
        buying = side == "buy"
        reference = opened
        if order["order_type"] in ("stop", "stop_limit") and not order["triggered"]:
            stop = order["stop_price_paise"]
            triggered = high >= stop if buying else low <= stop
            if not triggered:
                return None
            self._db.execute("UPDATE orders SET triggered = 1 WHERE id = ?", (order["id"],))
            self._event("order_triggered", {"stop_price_paise": stop}, order["id"])
            at_open = opened >= stop if buying else opened <= stop
            if not at_open and order["order_type"] == "stop_limit":
                # Daily bars do not establish the sequence of a stop and a limit touch.
                return None
            reference = max(stop, opened) if buying else min(stop, opened)
        market_price = self._market_price(reference, side)
        if order["order_type"] in ("limit", "stop_limit"):
            limit = order["limit_price_paise"]
            touches_limit = low <= limit if buying else high >= limit
            if not touches_limit:
                return None
            return min(market_price, limit) if buying else max(market_price, limit)
        return market_price

    def _fill(self, order: sqlite3.Row, timestamp: str, quantity: int, price: int) -> dict:
        symbol = order["symbol"]
        position = self._db.execute("SELECT * FROM positions WHERE symbol = ?", (symbol,)).fetchone()
        held, cost = (position["quantity"], position["cost_paise"]) if position else (0, 0)
        notional = quantity * price
        fee = self._fee(notional, quantity)
        realized = 0
        if order["side"] == "buy":
            cash_change = -notional - fee
            held += quantity
            cost -= cash_change
        else:
            # Proportional average-cost allocation, rounded down until the position closes.
            allocated = cost * quantity // held
            cash_change = notional - fee
            realized = cash_change - allocated
            held -= quantity
            cost -= allocated
        if held:
            self._db.execute(
                """INSERT INTO positions VALUES (?, ?, ?)
                   ON CONFLICT(symbol) DO UPDATE SET quantity = excluded.quantity, cost_paise = excluded.cost_paise""",
                (symbol, held, cost),
            )
        else:
            self._db.execute("DELETE FROM positions WHERE symbol = ?", (symbol,))
        cash = self._account()["cash_paise"] + cash_change
        if cash > MAX_PAISE or abs(self._account()["realized_pnl_paise"] + realized) > MAX_PAISE:
            raise TradingError("fill exceeds the supported account value")
        self._db.execute(
            """UPDATE book SET cash_paise = ?, realized_pnl_paise = realized_pnl_paise + ? WHERE id = 1""",
            (cash, realized),
        )
        fill = self._db.execute(
            """INSERT INTO fills (order_id, symbol, timestamp, quantity, price_paise, fee_paise, realized_pnl_paise)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (order["id"], symbol, timestamp, quantity, price, fee, realized),
        )
        fill_id = fill.lastrowid
        self._db.execute(
            """INSERT INTO cash_ledger (fill_id, timestamp, amount_paise, balance_paise) VALUES (?, ?, ?, ?)""",
            (fill_id, timestamp, cash_change, cash),
        )
        filled = order["filled_quantity"] + quantity
        status = "filled" if filled == order["quantity"] else "partially_filled"
        self._db.execute(
            "UPDATE orders SET filled_quantity = ?, status = ? WHERE id = ?", (filled, status, order["id"])
        )
        self._event(f"order_{status}", {"fill_id": fill_id, "quantity": quantity, "price_paise": price}, order["id"])
        return {
            "id": fill_id, "order_id": order["id"], "timestamp": timestamp, "symbol": symbol,
            "side": order["side"], "quantity": quantity, "price_paise": price, "fee_paise": fee,
            "realized_pnl_paise": realized,
        }

    def process_bar(self, symbol: str, candle: Candle) -> dict:
        symbol = _symbol(symbol)
        timestamp = _timestamp(candle.timestamp)
        opened, high, low, close = (
            _price(getattr(candle, name), name) for name in ("open", "high", "low", "close")
        )
        volume = _integer(candle.volume, "volume", 0, MAX_VOLUME)
        if low > min(opened, close) or high < max(opened, close):
            raise TradingError("bar prices violate OHLC bounds")
        with self._transaction(write=True):
            previous = self._db.execute(
                """SELECT open_paise, high_paise, low_paise, close_paise, volume
                   FROM bars WHERE symbol = ? AND timestamp = ?""",
                (symbol, timestamp),
            ).fetchone()
            if previous is not None:
                if tuple(previous) != (opened, high, low, close, volume):
                    raise TradingError("conflicting bar already processed at this timestamp")
                return {"timestamp": timestamp, "symbol": symbol, "duplicate": True, "fills": []}
            clock = self._clock()
            if clock is not None and timestamp < clock:
                raise TradingError("bar precedes the replay clock")
            self._db.execute(
                "INSERT INTO bars VALUES (?, ?, ?, ?, ?, ?, ?)",
                (symbol, timestamp, opened, high, low, close, volume),
            )
            self._db.execute(
                """INSERT INTO marks (symbol, timestamp, price_paise) VALUES (?, ?, ?)
                   ON CONFLICT(symbol) DO UPDATE SET timestamp = excluded.timestamp, price_paise = excluded.price_paise""",
                (symbol, timestamp, opened),
            )
            self._evaluate_drawdown(update_peak=False)
            liquidity = volume * self.execution.participation_bps // BPS
            liquidity -= liquidity % self.execution.minimum_quantity
            fills = []
            for order in self._active_orders():
                if order["symbol"] != symbol or order["submitted_at"] >= timestamp:
                    continue
                price = self._execution_price(order, opened, high, low)
                filled_now = 0
                quantity = min(liquidity, self._outstanding(order))
                if price is not None and quantity:
                    remaining = self._outstanding(order) - quantity
                    reason = self._risk_reason(
                        symbol=symbol, side=order["side"], quantity=quantity, price=price,
                        exclude=order["id"], own_remaining=remaining,
                        own_reserve_price=order["reserve_price_paise"],
                    )
                    if reason:
                        status = "cancelled" if order["filled_quantity"] else "rejected"
                        self._finish(order, status, f"fill_risk:{reason}")
                        continue
                    fills.append(self._fill(order, timestamp, quantity, price))
                    filled_now = quantity
                    liquidity -= quantity
                if order["time_in_force"] == "day" and self._outstanding(order) > filled_now:
                    self._finish(order, "expired", "day_liquidity_or_price")
            self._db.execute("UPDATE marks SET price_paise = ? WHERE symbol = ?", (close, symbol))
            self._evaluate_drawdown(update_peak=True)
            return {"timestamp": timestamp, "symbol": symbol, "duplicate": False, "fills": fills}

    def _drawdown_bps(self) -> int:
        account = self._account()
        equity = account["cash_paise"] + sum(item["market_value_paise"] for item in self._positions())
        peak = account["peak_equity_paise"]
        return max(0, (peak - equity) * BPS // peak)

    def _evaluate_drawdown(self, *, update_peak: bool) -> None:
        account = self._account()
        equity = account["cash_paise"] + sum(item["market_value_paise"] for item in self._positions())
        if equity > MAX_PAISE:
            raise TradingError("marked equity exceeds the supported account value")
        if update_peak:
            if equity > account["peak_equity_paise"]:
                self._db.execute("UPDATE book SET peak_equity_paise = ? WHERE id = 1", (equity,))
        if self._drawdown_bps() >= self.policy.max_drawdown_bps:
            self._set_kill_switch(True, "drawdown_limit")

    def _snapshot(self) -> dict:
        account = self._account()
        positions = self._positions()
        reserved = sum(self._reservation(self._outstanding(order), order["reserve_price_paise"])
                       for order in self._active_orders() if order["side"] == "buy")
        gross = sum(item["market_value_paise"] for item in positions)
        cash = account["cash_paise"]
        equity = cash + gross
        for position in positions:
            position["weight_bps"] = _ceil(position["market_value_paise"] * BPS, equity) if equity else 0
        return {
            "timestamp": self._clock(),
            "initial_cash_paise": account["initial_cash_paise"],
            "cash_paise": cash,
            "equity_paise": equity,
            "reserved_cash_paise": reserved,
            "buying_power_paise": cash - reserved,
            "realized_pnl_paise": account["realized_pnl_paise"],
            "unrealized_pnl_paise": sum(item["unrealized_pnl_paise"] for item in positions),
            "pnl_paise": equity - account["initial_cash_paise"],
            "peak_equity_paise": account["peak_equity_paise"],
            "drawdown_bps": self._drawdown_bps(),
            "gross_exposure_paise": gross,
            "net_exposure_paise": gross,
            "gross_leverage_bps": _ceil(gross * BPS, equity) if equity else 0,
            "kill_switch": bool(account["kill_switch"]),
            "positions": positions,
            "marks": [dict(row) for row in self._db.execute("SELECT * FROM marks ORDER BY symbol")],
            "policy": asdict(self.policy),
            "execution": asdict(self.execution),
        }

    def snapshot(self) -> dict:
        with self._transaction():
            return self._snapshot()

    def order(self, order_id: int) -> dict:
        with self._transaction():
            return self._order(order_id)

    def orders(self) -> list[dict]:
        with self._transaction():
            return [self._order(row["id"]) for row in self._db.execute("SELECT id FROM orders ORDER BY id")]

    def fills(self) -> list[dict]:
        with self._transaction():
            return [dict(row) for row in self._db.execute(
                "SELECT fills.*, orders.side FROM fills JOIN orders ON fills.order_id = orders.id ORDER BY fills.id"
            )]

    def ledger(self) -> list[dict]:
        with self._transaction():
            return [dict(row) for row in self._db.execute("SELECT * FROM cash_ledger ORDER BY id")]

    def events(self) -> list[dict]:
        with self._transaction():
            return [
                {**dict(row), "detail": json.loads(row["detail"])}
                for row in self._db.execute("SELECT * FROM events ORDER BY id")
            ]

    def stress(self, shock_pct: float) -> dict:
        try:
            shock = Decimal(str(shock_pct))
        except InvalidOperation as exc:
            raise TradingError("shock_pct must be a finite percentage between -100 and 100") from exc
        if not shock.is_finite() or not -100 <= shock <= 100:
            raise TradingError("shock_pct must be a finite percentage between -100 and 100")
        snapshot = self.snapshot()
        gross = snapshot["gross_exposure_paise"]
        stressed_gross = int((Decimal(gross) * (1 + shock / 100)).to_integral_value(rounding=ROUND_HALF_UP))
        stressed_equity = snapshot["cash_paise"] + stressed_gross
        peak = snapshot["peak_equity_paise"]
        stressed_drawdown = max(0, (peak - stressed_equity) * BPS // peak)
        return {
            "source_kind": "synthetic",
            "shock_pct": float(shock),
            "equity_before_paise": snapshot["equity_paise"],
            "equity_after_paise": stressed_equity,
            "loss_paise": snapshot["equity_paise"] - stressed_equity,
            "drawdown_bps": stressed_drawdown,
            "drawdown_limit_breached": stressed_drawdown >= self.policy.max_drawdown_bps,
        }

"""Coordinates local replay sessions and reproducible research records."""

from dataclasses import dataclass, field
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from threading import RLock
from time import monotonic
from uuid import uuid4

from packages.quant.market_data import Dataset, load_csv, synthetic_dataset
from packages.quant.research import indicators, strategy_signal
from packages.quant.trading import ACTIVE, TradingBook

ROOT = Path(__file__).resolve().parents[2]
STRATEGIES = ("moving_average", "buy_and_hold", "momentum", "mean_reversion", "volatility_target")


def load_datasets(manifest: Path | None) -> dict[str, Dataset]:
    datasets = {
        "mixed": synthetic_dataset(scenario="mixed", symbol="MOS-50"),
        "shock": synthetic_dataset(seed=17, scenario="shock", symbol="MOS-STRESS"),
        "bear": synthetic_dataset(seed=24, scenario="bear", symbol="MOS-BEAR"),
    }
    if manifest:
        entries = json.loads(manifest.read_text(encoding="utf-8"))
        if not isinstance(entries, list):
            raise ValueError("Historical manifest must be a JSON list.")
        for entry in entries:
            options = dict(entry)
            path = (manifest.parent / options.pop("path")).resolve()
            if not path.is_relative_to(manifest.parent.resolve()):
                raise ValueError("Historical CSVs must be inside the manifest directory.")
            dataset = load_csv(path, **options)
            key = f"historical-{dataset.symbol}-{dataset.sha256[:12]}"
            if key in datasets:
                raise ValueError(f"Duplicate historical dataset identity: {key}")
            datasets[key] = dataset
    return datasets


@dataclass
class ReplaySession:
    id: str
    dataset_id: str
    dataset: Dataset
    book: TradingBook
    cursor: int
    strategy: dict | None = None
    running: bool = False
    speed: float = 1
    next_tick: float = 0
    error: str | None = None
    lock: RLock = field(default_factory=RLock)

    @property
    def complete(self) -> bool:
        return self.cursor == len(self.dataset.candles)

    def advance(self) -> dict | None:
        if self.complete:
            self.running = False
            return None
        candle = self.dataset.candles[self.cursor]
        fills = self.book.process_bar(self.dataset.symbol, candle)
        self.cursor += 1
        if self.complete:
            self.running = False
        elif self.strategy:
            self._apply_signal()
        return fills

    def _apply_signal(self) -> None:
        account = self.book.snapshot()
        if account["kill_switch"] or any(o["status"] in ACTIVE for o in self.book.orders()):
            return
        options = self.strategy
        signal = strategy_signal(options["name"], self.dataset.candles[:self.cursor],
                                 fast=options["fast"], slow=options["slow"])
        held = sum(position["quantity"] for position in account["positions"])
        change = int(signal * options["quantity"]) - held
        if change:
            self.book.submit_order(
                self.dataset.symbol, "buy" if change > 0 else "sell", abs(change),
                client_order_id=f"strategy-{self.cursor}",
            )

    def status(self) -> dict:
        return {
            "id": self.id,
            "dataset_id": self.dataset_id,
            "symbol": self.dataset.symbol,
            "cursor": self.cursor,
            "total": len(self.dataset.candles),
            "timestamp": self.dataset.candles[self.cursor - 1].timestamp.isoformat(),
            "state": "error" if self.error else "complete" if self.complete
            else "running" if self.running else "paused",
            "speed": self.speed,
            "strategy": self.strategy,
            "error": self.error,
        }

    def view(self, limit: int) -> dict:
        visible = self.dataset.candles[:self.cursor]
        return {
            "replay": self.status(),
            "dataset": self.dataset.as_metadata(),
            "account": self.book.snapshot(),
            "candles": [candle.as_dict() for candle in visible[-limit:]],
            "orders": self.book.orders()[-200:],
            "fills": self.book.fills()[-200:],
            "events": self.book.events()[-200:],
        }


class Desk:
    def __init__(self, directory: Path, manifest: Path | None):
        self.directory = directory
        directory.mkdir(parents=True, exist_ok=True)
        self.datasets = load_datasets(manifest)
        self.lock = RLock()
        self.sessions: dict[str, ReplaySession] = {}
        self.catalog = sqlite3.connect(directory / "catalog.sqlite3", check_same_thread=False)
        self.catalog.row_factory = sqlite3.Row
        self.catalog.execute("PRAGMA foreign_keys = ON")
        self.catalog.executescript((ROOT / "apps/api/migrations/002_catalog.sql").read_text())
        with self.catalog:
            for key, dataset in self.datasets.items():
                metadata = dataset.as_metadata()
                pinned = self.pinned_key(key)
                self.catalog.execute(
                    "INSERT OR IGNORE INTO datasets VALUES (?, ?)",
                    (pinned, json.dumps(metadata, allow_nan=False)),
                )
                # Earlier snapshots used the candle hash alone. Reuse them only
                # when both observations and all recorded provenance still match.
                legacy = f"{key}:{dataset.sha256}"
                original = self.catalog.execute("SELECT metadata FROM datasets WHERE id = ?", (legacy,)).fetchone()
                if original and json.loads(original["metadata"]) == metadata:
                    self.catalog.execute("UPDATE sessions SET dataset_id = ? WHERE dataset_id = ?", (pinned, legacy))

    def pinned_key(self, key: str) -> str:
        metadata = self.datasets[key].as_metadata()
        lineage_digest = sha256(json.dumps(metadata, sort_keys=True).encode()).hexdigest()
        return f"{key}:{lineage_digest}"

    def close(self) -> None:
        with self.lock:
            for session in self.sessions.values():
                session.book.close()
            self.catalog.close()

    def create(self, key: str, warmup: int) -> ReplaySession:
        dataset = self.datasets[key]
        if not 1 <= warmup < len(dataset.candles):
            raise ValueError("Warm-up must leave at least one replay bar.")
        key_id = uuid4().hex
        with self.lock, self.catalog:
            self.catalog.execute(
                "INSERT INTO sessions (id, dataset_id, warmup) VALUES (?, ?, ?)",
                (key_id, self.pinned_key(key), warmup),
            )
            session = self.get(key_id)
        return session

    def get(self, key_id: str) -> ReplaySession:
        with self.lock:
            if key_id in self.sessions:
                return self.sessions[key_id]
            row = self.catalog.execute("SELECT * FROM sessions WHERE id = ?", (key_id,)).fetchone()
            if not row:
                raise KeyError("Replay session was not found.")
            key = next((key for key in self.datasets if self.pinned_key(key) == row["dataset_id"]), None)
            if key is None:
                raise ValueError("The pinned dataset version is unavailable.")
            dataset = self.datasets[key]
            book = TradingBook(self.directory / f"replay-{key_id}.sqlite3")
            try:
                last = book.snapshot()["timestamp"]
                if last is None:
                    book.process_bar(dataset.symbol, dataset.candles[row["warmup"] - 1])
                    cursor = row["warmup"]
                else:
                    timestamp = datetime.fromisoformat(last)
                    cursor = next(index + 1 for index, candle in enumerate(dataset.candles)
                                  if candle.timestamp == timestamp)
            except StopIteration:
                book.close()
                raise ValueError("The replay book contains a timestamp outside its pinned dataset.") from None
            except BaseException:
                book.close()
                raise
            session = ReplaySession(key_id, key, dataset, book, cursor, json.loads(row["strategy"] or "null"))
            self.sessions[key_id] = session
            return session

    def list_sessions(self) -> list[dict]:
        with self.lock:
            rows = self.catalog.execute(
                "SELECT id, dataset_id, created_at FROM sessions ORDER BY rowid DESC LIMIT 100"
            ).fetchall()
            return [dict(row) for row in rows]

    def default(self) -> ReplaySession:
        with self.lock:
            for row in self.list_sessions():
                if any(self.pinned_key(key) == row["dataset_id"] for key in self.datasets):
                    return self.get(row["id"])
            return self.create("mixed", 64)

    def update_strategy(self, session: ReplaySession, strategy: dict | None) -> None:
        with session.lock, self.lock, self.catalog:
            self.catalog.execute("UPDATE sessions SET strategy = ? WHERE id = ?",
                                 (json.dumps(strategy), session.id))
            session.strategy = strategy

    def tick(self) -> None:
        with self.lock:
            sessions = tuple(self.sessions.values())
        for session in sessions:
            with session.lock:
                if session.running and session.next_tick <= monotonic():
                    try:
                        session.advance()
                    except (ValueError, sqlite3.Error) as error:
                        session.running = False
                        session.error = str(error)
                    session.next_tick = monotonic() + 1 / session.speed

    def save_run(self, kind: str, evidence: str, result: dict) -> dict:
        run_id = uuid4().hex
        report = {"run_id": run_id, "kind": kind, "evidence": evidence, **result}
        with self.lock, self.catalog:
            self.catalog.execute(
                "INSERT INTO runs (id, kind, evidence, result) VALUES (?, ?, ?, ?)",
                (run_id, kind, evidence, json.dumps(report, allow_nan=False)),
            )
        return report

    def list_runs(self) -> list[dict]:
        with self.lock:
            return [dict(row) for row in self.catalog.execute(
                "SELECT id, kind, evidence, created_at FROM runs ORDER BY rowid DESC LIMIT 100"
            )]

    def read_run(self, run_id: str) -> dict:
        with self.lock:
            row = self.catalog.execute("SELECT result FROM runs WHERE id = ?", (run_id,)).fetchone()
        if not row:
            raise KeyError("Research run was not found.")
        return json.loads(row["result"])


def market_indicators(session: ReplaySession, window: int) -> dict:
    with session.lock:
        return indicators(session.dataset.candles[:session.cursor], window=window)

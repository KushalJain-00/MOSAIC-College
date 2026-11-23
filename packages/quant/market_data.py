"""Validated INR daily candles, immutable data lineage and causal replay."""

import csv
import hashlib
import io
import json
import math
import random
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from types import MappingProxyType
from typing import Literal
from zoneinfo import ZoneInfo


IST = ZoneInfo("Asia/Kolkata")
COLUMNS = ("timestamp", "open", "high", "low", "close", "volume")
SCENARIOS = (
    "gbm", "bull", "bear", "sideways", "mean_reverting", "volatile", "shock", "clustered", "mixed",
)


@dataclass(frozen=True, slots=True)
class Candle:
    timestamp: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int

    def __post_init__(self) -> None:
        if not isinstance(self.timestamp, datetime) or self.timestamp.utcoffset() is None:
            raise ValueError("Candle timestamp requires an explicit timezone")
        object.__setattr__(self, "timestamp", self.timestamp.astimezone(UTC))
        for name in COLUMNS[1:5]:
            try:
                price = Decimal(str(getattr(self, name)))
            except InvalidOperation as exc:
                raise ValueError(f"Invalid {name} price") from exc
            if not price.is_finite() or price <= 0:
                raise ValueError(f"{name} price must be finite and positive")
            object.__setattr__(self, name, price)
        if self.low > min(self.open, self.close) or self.high < max(self.open, self.close):
            raise ValueError("Candle low/high must enclose both open and close")
        if type(self.volume) is not int or self.volume < 0:
            raise ValueError("Candle volume must be a nonnegative integer")

    def as_dict(self) -> dict[str, str | int]:
        return {
            "timestamp": self.timestamp.isoformat(),
            "open": str(self.open),
            "high": str(self.high),
            "low": str(self.low),
            "close": str(self.close),
            "volume": self.volume,
        }


def _freeze_metadata(value):
    if isinstance(value, Mapping) and all(isinstance(key, str) for key in value):
        return MappingProxyType({key: _freeze_metadata(item) for key, item in value.items()})
    if isinstance(value, (tuple, list)):
        return tuple(_freeze_metadata(item) for item in value)
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float) and math.isfinite(value):
        return value
    raise ValueError("Source metadata must contain finite JSON values with string keys")


def _json_metadata(value):
    if isinstance(value, Mapping):
        return {key: _json_metadata(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [_json_metadata(item) for item in value]
    return value


@dataclass(frozen=True, slots=True)
class Source:
    kind: Literal["synthetic", "historical"]
    label: str
    version: str
    metadata: Mapping[str, object]

    def __post_init__(self) -> None:
        if self.kind not in ("synthetic", "historical"):
            raise ValueError("Source kind must be synthetic or historical")
        if not all(isinstance(value, str) and value.strip() for value in (self.label, self.version)):
            raise ValueError("Source label and version are required")
        if not isinstance(self.metadata, Mapping):
            raise ValueError("Source metadata must be a mapping")
        object.__setattr__(self, "metadata", _freeze_metadata(self.metadata))


@dataclass(frozen=True, slots=True)
class Dataset:
    symbol: str
    candles: tuple[Candle, ...]
    source: Source
    _sha256: str = field(init=False, repr=False)

    def __post_init__(self) -> None:
        if not isinstance(self.symbol, str) or not re.fullmatch(r"[A-Z0-9][A-Z0-9._^-]{0,31}", self.symbol):
            raise ValueError("Symbol must contain 1–32 uppercase letters, digits or supported punctuation")
        if not isinstance(self.source, Source):
            raise ValueError("Dataset requires a Source")
        candles = tuple(self.candles)
        if not candles or any(not isinstance(candle, Candle) for candle in candles):
            raise ValueError("Dataset requires at least one validated candle")
        dates = [candle.timestamp.astimezone(IST).date() for candle in candles]
        if any(first >= second for first, second in zip(dates, dates[1:])):
            raise ValueError("Dataset trading dates must be strictly increasing with no duplicates")

        digest = hashlib.sha256(self.symbol.encode("ascii") + b"\n")
        for candle in candles:
            digest.update(json.dumps(candle.as_dict(), separators=(",", ":"), sort_keys=True).encode("ascii"))
            digest.update(b"\n")
        object.__setattr__(self, "candles", candles)
        object.__setattr__(self, "_sha256", digest.hexdigest())

    @property
    def sha256(self) -> str:
        return self._sha256

    def as_metadata(self) -> dict:
        return {
            "symbol": self.symbol,
            "count": len(self.candles),
            "start": self.candles[0].timestamp.isoformat(),
            "end": self.candles[-1].timestamp.isoformat(),
            "currency": "INR",
            "timeframe": "1d",
            "kind": self.source.kind,
            "label": self.source.label,
            "version": self.source.version,
            "sha256": self.sha256,
            "metadata": _json_metadata(self.source.metadata),
        }


def load_csv(
    path: str | Path,
    *,
    symbol: str,
    provider: str,
    exchange: str,
    url: str,
    adjustment: str,
    rights: str,
    version: str = "1",
    expected_dates: Sequence[date] | None = None,
) -> Dataset:
    """Load daily candles with ISO-8601 availability timestamps and explicit source declarations."""
    declarations = {"provider": provider, "exchange": exchange, "url": url, "adjustment": adjustment, "rights": rights}
    if not all(isinstance(value, str) and value.strip() for value in declarations.values()):
        raise ValueError("Historical data requires provider, exchange, source URL, adjustment policy and rights")

    raw = Path(path).read_bytes()
    lines = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    if tuple(next(lines, ())) != COLUMNS:
        raise ValueError("CSV header must be timestamp,open,high,low,close,volume in that order")

    candles = []
    for row in lines:
        try:
            timestamp, open_price, high, low, close, volume = row
            if not re.fullmatch(r"[0-9]+", volume):
                raise ValueError("Volume must contain only digits")
            candles.append(Candle(datetime.fromisoformat(timestamp), open_price, high, low, close, int(volume)))
        except ValueError as exc:
            raise ValueError(f"Invalid CSV row {lines.line_num}: {exc}") from exc

    declarations["file_sha256"] = hashlib.sha256(raw).hexdigest()
    declarations["calendar_validation"] = "explicit session dates" if expected_dates is not None else "unchecked"
    dataset = Dataset(symbol, tuple(candles), Source("historical", provider, version, declarations))
    if expected_dates is not None:
        actual_dates = tuple(candle.timestamp.astimezone(IST).date() for candle in dataset.candles)
        if actual_dates != tuple(expected_dates):
            raise ValueError("Trading dates do not match the supplied exchange session calendar")
    return dataset


def _synthetic_candles(
    symbol: str, seed: int, scenario: str, correlation: float, market_innovations: Sequence[float],
) -> tuple[Candle, ...]:
    rng = random.Random(f"mosaic-synthetic-v1:{seed}:{symbol}")
    price = 100.0
    variance = 0.012**2
    session = datetime(2020, 1, 1, 10, tzinfo=UTC)
    candles = []

    for i, common in enumerate(market_innovations):
        while session.weekday() >= 5:
            session += timedelta(days=1)

        regime = scenario
        if regime == "mixed":
            regimes = ("bull", "sideways", "bear", "volatile")
            regime = regimes[min(len(regimes) * i // len(market_innovations), len(regimes) - 1)]
        drift, volatility = {
            "gbm": (0.0002 - 0.5 * 0.012**2, 0.012),
            "bull": (0.0011, 0.009),
            "bear": (-0.0011, 0.013),
            "sideways": (0.0, 0.006),
            "mean_reverting": (0.06 * math.log(100.0 / price), 0.009),
            "volatile": (0.0, 0.032),
            "shock": (-0.15 if i == len(market_innovations) // 2 else 0.0002, 0.012),
            "clustered": (0.0, math.sqrt(variance)),
        }[regime]
        innovation = math.sqrt(correlation) * common + math.sqrt(1 - correlation) * rng.gauss(0, 1)
        movement = volatility * innovation
        if regime == "clustered":
            variance = 0.06 * 0.012**2 + 0.12 * movement**2 + 0.82 * variance
        open_price = price * math.exp(rng.gauss(0, 0.002))
        close = max(0.01, price * math.exp(drift + movement))
        high = max(open_price, close) * (1 + abs(rng.gauss(0, volatility / 2)))
        low = min(open_price, close) / (1 + abs(rng.gauss(0, volatility / 2)))
        quotes = [max(Decimal("0.01"), Decimal(f"{value:.2f}")) for value in (open_price, high, low, close)]
        volume = rng.randrange(25_000, 150_000)
        candles.append(Candle(session, *quotes, volume))
        price = float(candles[-1].close)
        session += timedelta(days=1)

    return tuple(candles)


def synthetic_market(
    *, seed: int = 42, periods: int = 320, scenario: str = "mixed",
    symbols: Sequence[str] = ("MOSAIC",), correlation: float = 0.5,
) -> tuple[Dataset, ...]:
    """Generate common-factor shocks and asset-specific noise on an illustrative weekday grid."""
    if type(seed) is not int or type(periods) is not int or not 2 <= periods <= 10_000:
        raise ValueError("Synthetic generation requires an integer seed and 2–10,000 periods")
    if scenario not in SCENARIOS:
        raise ValueError(f"Unknown synthetic scenario: {scenario}")
    if not 0 <= correlation <= 1:
        raise ValueError("Correlation must be in [0, 1]")
    if not symbols or len(set(symbols)) != len(symbols):
        raise ValueError("Supply at least one symbol and no duplicates")
    rng = random.Random(seed)
    common = [rng.gauss(0, 1) for _ in range(periods)]
    source = Source("synthetic", "MOSAIC seeded market generator", "1", {
        "seed": seed,
        "parameters": {"periods": periods, "scenario": scenario, "correlation": correlation, "initial_price": 100},
        "calendar": "Illustrative Monday–Friday sessions, independent of exchange holidays",
        "tradeability": "Fictional instruments and simulated candles",
    })
    return tuple(Dataset(symbol, _synthetic_candles(symbol, seed, scenario, correlation, common), source) for symbol in symbols)


def synthetic_dataset(seed: int = 42, periods: int = 320, scenario: str = "mixed", symbol: str = "MOSAIC") -> Dataset:
    return synthetic_market(seed=seed, periods=periods, scenario=scenario, symbols=(symbol,))[0]


class Replay:
    """Advance one availability event at a time and expose only the observed prefix."""

    def __init__(self, dataset: Dataset, warmup: int = 1) -> None:
        if type(warmup) is not int or not 0 <= warmup <= len(dataset.candles):
            raise ValueError("Warmup must fit within the dataset")
        self._dataset = dataset
        self._warmup = warmup
        self._cursor = warmup

    @property
    def visible(self) -> tuple[Candle, ...]:
        return self._dataset.candles[:self._cursor]

    @property
    def complete(self) -> bool:
        return self._cursor == len(self._dataset.candles)

    def step(self) -> Candle | None:
        if self.complete:
            return None
        candle = self._dataset.candles[self._cursor]
        self._cursor += 1
        return candle

    def reset(self) -> None:
        self._cursor = self._warmup

"""FastAPI entry point for the local MOSAIC College desk."""

import asyncio
from contextlib import asynccontextmanager
from decimal import Decimal
import os
from pathlib import Path
from time import monotonic
from typing import Annotated, Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send

from packages.quant.backtest import run_backtest
from packages.quant.labs import (
    ml_direction_experiment, option_analysis, paired_benchmark_test, portfolio_analysis, portfolio_simulation,
)
from packages.quant.trading import TradingError

from .service import ROOT, Desk, market_indicators

api = APIRouter(prefix="/api")
StrategyName = Literal["moving_average", "buy_and_hold", "momentum", "mean_reversion", "volatility_target"]
Unit = Annotated[float, Field(allow_inf_nan=False)]


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SessionInput(Payload):
    dataset_id: str = Field(default="mixed", min_length=1, max_length=128)
    warmup: int = Field(default=64, ge=1, le=10000)


class ReplayInput(Payload):
    action: Literal["start", "pause", "step"]
    speed: float = Field(default=1, ge=0.25, le=16, allow_inf_nan=False)


class StrategyInput(Payload):
    name: StrategyName | None = None
    fast: int = Field(default=10, ge=2, le=200)
    slow: int = Field(default=30, ge=3, le=300)
    quantity: int = Field(default=100, ge=1, le=1_000_000, strict=True)


class OrderInput(Payload):
    side: Literal["buy", "sell"]
    quantity: int = Field(ge=1, le=1_000_000_000, strict=True)
    order_type: Literal["market", "limit", "stop", "stop_limit"] = "market"
    limit_price: Decimal | None = Field(default=None, gt=0, le=10_000_000)
    stop_price: Decimal | None = Field(default=None, gt=0, le=10_000_000)
    time_in_force: Literal["gtc", "day"] = "gtc"
    client_order_id: str | None = Field(default=None, min_length=1, max_length=80)


class KillInput(Payload):
    enabled: bool = Field(strict=True)


class BacktestInput(Payload):
    dataset_id: str = Field(default="mixed", min_length=1, max_length=128)
    strategy: StrategyName = "moving_average"
    fast: int = Field(default=10, ge=2, le=200)
    slow: int = Field(default=30, ge=3, le=300)


class OptionInput(Payload):
    spot: Unit = 100
    strike: Unit = 100
    years: Unit = 1
    rate: Unit = 0.05
    volatility: Unit = 0.2
    dividend_yield: Unit = 0
    option_type: Literal["call", "put"] = "call"
    observed_price: Unit | None = None
    steps: int = Field(default=200, ge=1, le=2000)
    paths: int = Field(default=4000, ge=100, le=100000)
    seed: int = Field(default=42, ge=0, le=2**32 - 1)


class MonteCarloInput(Payload):
    initial_value: Unit = 10_000_000
    weights: list[Unit] = Field(default_factory=lambda: [0.6, 0.4], max_length=12)
    drifts: list[Unit] = Field(default_factory=lambda: [0.06, 0.03], max_length=12)
    volatilities: list[Unit] = Field(default_factory=lambda: [0.20, 0.12], max_length=12)
    correlation: list[list[Unit]] = Field(default_factory=lambda: [[1, 0.3], [0.3, 1]], max_length=12)
    years: Unit = 1
    steps: int = Field(default=60, ge=1, le=250)
    paths: int = Field(default=2000, ge=100, le=10000)
    confidence: Unit = 0.95
    seed: int = Field(default=42, ge=0, le=2**32 - 1)


class PortfolioInput(Payload):
    weights: list[Unit] = Field(default_factory=lambda: [0.6, 0.4], max_length=12)
    expected_returns: list[Unit] = Field(default_factory=lambda: [0.06, 0.03], max_length=12)
    volatilities: list[Unit] = Field(default_factory=lambda: [0.20, 0.12], max_length=12)
    correlation: list[list[Unit]] = Field(default_factory=lambda: [[1, 0.3], [0.3, 1]], max_length=12)
    volatility_target: Unit = 0.15
    risk_budgets: list[Unit] | None = Field(default=None, max_length=12)
    shocks: list[Unit] = Field(default_factory=lambda: [-0.15, -0.08], max_length=12)


def desk(request: Request) -> Desk:
    return request.app.state.desk


@api.get("/health")
async def health():
    return {"status": "ok", "execution": "simulation"}


@api.get("/datasets")
async def datasets(request: Request):
    return [{"id": key, **dataset.as_metadata()} for key, dataset in desk(request).datasets.items()]


@api.get("/sessions")
async def sessions(request: Request):
    return desk(request).list_sessions()


@api.get("/sessions/default")
async def default_session(request: Request):
    session = desk(request).default()
    with session.lock:
        return session.view(120)


@api.post("/sessions", status_code=201)
async def new_session(request: Request, inputs: SessionInput):
    session = desk(request).create(inputs.dataset_id, inputs.warmup)
    with session.lock:
        return session.view(120)


@api.get("/sessions/{sid}")
async def session_view(request: Request, sid: str, limit: int = Query(120, ge=1, le=1024)):
    session = desk(request).get(sid)
    with session.lock:
        return session.view(limit)


@api.post("/sessions/{sid}/replay")
async def replay(request: Request, sid: str, inputs: ReplayInput):
    session = desk(request).get(sid)
    with session.lock:
        if inputs.action == "pause":
            session.running = False
        elif session.error:
            raise HTTPException(409, detail=session.error)
        elif inputs.action == "step":
            session.running = False
            session.advance()
        else:
            session.speed = inputs.speed
            session.running = not session.complete
            session.next_tick = monotonic() + 1 / session.speed
        return session.view(120)


@api.post("/sessions/{sid}/strategy")
async def set_strategy(request: Request, sid: str, inputs: StrategyInput):
    store = desk(request)
    session = store.get(sid)
    if inputs.fast >= inputs.slow:
        raise ValueError("Fast lookback must be shorter than slow lookback.")
    store.update_strategy(session, inputs.model_dump() if inputs.name else None)
    with session.lock:
        return session.status()


@api.post("/sessions/{sid}/orders", status_code=201)
async def order(request: Request, sid: str, inputs: OrderInput):
    session = desk(request).get(sid)
    with session.lock:
        if session.complete or session.error:
            raise HTTPException(409, "Replay has no available next bar.")
        return session.book.submit_order(session.dataset.symbol, **inputs.model_dump())


@api.post("/sessions/{sid}/orders/{order_id}/cancel")
async def cancel(request: Request, sid: str, order_id: int):
    return desk(request).get(sid).book.cancel_order(order_id)


@api.post("/sessions/{sid}/kill-switch")
async def kill_switch(request: Request, sid: str, inputs: KillInput):
    session = desk(request).get(sid)
    with session.lock:
        return session.book.set_kill_switch(inputs.enabled)


@api.get("/sessions/{sid}/stress")
async def stress(request: Request, sid: str, shock_pct: float = Query(-15, ge=-100, le=100)):
    return desk(request).get(sid).book.stress(shock_pct)


@api.get("/sessions/{sid}/indicators")
async def session_indicators(request: Request, sid: str, window: int = Query(14, ge=2, le=200)):
    return market_indicators(desk(request).get(sid), window)


@api.get("/sessions/{sid}/ledger")
async def ledger(request: Request, sid: str):
    session = desk(request).get(sid)
    with session.lock:
        return {"account": session.book.snapshot(), "orders": session.book.orders(),
                "fills": session.book.fills(), "ledger": session.book.ledger(), "events": session.book.events()}


@api.post("/backtests", status_code=201)
async def backtest(request: Request, inputs: BacktestInput):
    store = desk(request)
    dataset = store.datasets[inputs.dataset_id]
    result = await asyncio.to_thread(run_backtest, dataset, strategy=inputs.strategy, fast=inputs.fast, slow=inputs.slow)
    holdout = result["segments"]["holdout"]["returns"]
    result["hypothesis"] = await asyncio.to_thread(
        paired_benchmark_test,
        [item["strategy"] for item in holdout],
        [item["benchmark"] for item in holdout],
    ) if 30 <= len(holdout) <= 5000 else None
    result["evaluation"] = "exploratory"
    return store.save_run("backtest", dataset.source.kind, result)


@api.post("/labs/options", status_code=201)
async def options(request: Request, inputs: OptionInput):
    result = await asyncio.to_thread(option_analysis, **inputs.model_dump())
    return desk(request).save_run("options", "synthetic", result)


@api.post("/labs/monte-carlo", status_code=201)
async def monte_carlo(request: Request, inputs: MonteCarloInput):
    result = await asyncio.to_thread(portfolio_simulation, **inputs.model_dump())
    return desk(request).save_run("monte_carlo", "synthetic", result)


@api.post("/labs/portfolio", status_code=201)
async def portfolio(request: Request, inputs: PortfolioInput):
    result = await asyncio.to_thread(portfolio_analysis, **inputs.model_dump())
    return desk(request).save_run("portfolio", "synthetic", result)


@api.post("/labs/ml/{dataset_id}", status_code=201)
async def machine_learning(request: Request, dataset_id: str):
    store = desk(request)
    dataset = store.datasets[dataset_id]
    result = await asyncio.to_thread(ml_direction_experiment, [float(bar.close) for bar in dataset.candles])
    return store.save_run("ml", dataset.source.kind, {**result, "dataset": dataset.as_metadata()})


@api.get("/runs")
async def runs(request: Request):
    return desk(request).list_runs()


@api.get("/runs/{run_id}")
async def read_run(request: Request, run_id: str):
    return desk(request).read_run(run_id)


class SameOriginMutations:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] == "http" and scope["method"] not in {"GET", "HEAD", "OPTIONS"}:
            request = Request(scope)
            if origin := request.headers.get("origin"):
                try:
                    parsed = urlsplit(origin)
                    same_origin = parsed.scheme == request.url.scheme and parsed.netloc == request.url.netloc
                except ValueError:
                    same_origin = False
                if not same_origin:
                    response = JSONResponse({"detail": "Cross-origin mutation blocked."}, status_code=403)
                    await response(scope, receive, send)
                    return
        await self.app(scope, receive, send)


def create_app(directory: Path | None = None, manifest: Path | None = None) -> FastAPI:
    if directory is None:
        directory = ROOT / os.getenv("MOSAIC_DB_DIR", "data/runtime")
    if manifest is None and (configured := os.getenv("MOSAIC_HISTORICAL_MANIFEST")):
        manifest = ROOT / configured

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.desk = Desk(directory, manifest)
        stopping = asyncio.Event()

        async def advance_running_sessions():
            while not stopping.is_set():
                await asyncio.sleep(0.05)
                if not stopping.is_set():
                    await asyncio.to_thread(app.state.desk.tick)

        ticker = asyncio.create_task(advance_running_sessions())
        try:
            yield
        finally:
            stopping.set()
            await ticker
            app.state.desk.close()

    app = FastAPI(title="MOSAIC College", version="0.1.0", lifespan=lifespan, docs_url=None, redoc_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])

    app.add_middleware(SameOriginMutations)

    @app.exception_handler(TradingError)
    async def invalid_trading_input(_request: Request, error: TradingError):
        return JSONResponse({"detail": str(error)}, status_code=422)

    @app.exception_handler(ValueError)
    async def invalid_input(_request: Request, error: ValueError):
        return JSONResponse({"detail": str(error)}, status_code=422)

    @app.exception_handler(KeyError)
    async def missing_input(_request: Request, _error: KeyError):
        return JSONResponse({"detail": "Requested record was not found."}, status_code=404)

    app.include_router(api)
    dist = ROOT / "apps/web/dist"
    if (dist / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/", include_in_schema=False)
    def index():
        page = dist / "index.html"
        if not page.is_file():
            raise HTTPException(503, "Build the web client with npm --prefix apps/web run build.")
        return FileResponse(page)

    return app


app = create_app()

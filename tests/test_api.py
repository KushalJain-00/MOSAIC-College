from asyncio import sleep
from contextlib import asynccontextmanager
from pathlib import Path
from time import monotonic
import csv
import json
import sqlite3

import httpx
import pytest

from apps.api.main import create_app
from packages.quant.market_data import synthetic_dataset


pytestmark = pytest.mark.asyncio


@asynccontextmanager
async def client_for(directory: Path, manifest: Path | None = None):
    app = create_app(directory, manifest)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as client:
            yield client


async def execute(client: httpx.AsyncClient, path: str, payload: dict, status: int = 200):
    response = await client.post("/api" + path, json=payload)
    assert response.status_code == status, response.text
    return response.json()


async def test_replay_order_integration_persistence_and_origin(tmp_path: Path):
    async with client_for(tmp_path) as client:
        datasets = (await client.get("/api/datasets")).json()
        assert datasets and all(dataset["kind"] == "synthetic" for dataset in datasets)
        opened = await execute(client, "/sessions", {"dataset_id": "mixed", "warmup": 12}, 201)
        sid = opened["replay"]["id"]
        path = f"/sessions/{sid}"
        assert opened["replay"]["cursor"] == 12
        assert opened["account"]["cash_paise"] == 1_000_000_000
        assert len(opened["candles"]) == 12
        assert (await client.post("/api" + path + "/replay", json={"action": "step"},
                                  headers={"Origin": "https://example.org"})).status_code == 403
        assert (await client.get("/api/health", headers={"Host": "example.org"})).status_code == 400

        payload = {"side": "buy", "quantity": 25, "client_order_id": "api-fixture"}
        accepted = await execute(client, path + "/orders", payload, 201)
        assert accepted["status"] == "accepted"
        assert (await execute(client, path + "/orders", payload, 201))["id"] == accepted["id"]

        after = await execute(client, path + "/replay", {"action": "step"})
        assert after["replay"]["cursor"] == 13
        assert after["fills"][0]["order_id"] == accepted["id"]
        assert after["account"]["positions"][0]["quantity"] == 25
        assert opened["candles"] == after["candles"][:-1]
        account = after["account"]
        assert account["equity_paise"] == account["cash_paise"] + account["gross_exposure_paise"]
        stress = (await client.get("/api" + path + "/stress", params={"shock_pct": -20})).json()
        assert stress["loss_paise"] == round(account["gross_exposure_paise"] * 0.20)

        pending = await execute(client, path + "/orders", {"side": "buy", "quantity": 1}, 201)
        assert (await execute(client, path + "/kill-switch", {"enabled": True}))["kill_switch"]
        rejected = await execute(client, path + "/orders", {"side": "buy", "quantity": 1}, 201)
        assert rejected["status"] == "rejected" and rejected["reason"] == "kill_switch"
        audited = (await client.get("/api" + path + "/ledger")).json()
        assert next(o for o in audited["orders"] if o["id"] == pending["id"])["status"] == "cancelled"
        assert sum(item["amount_paise"] for item in audited["ledger"]) == audited["account"]["cash_paise"]

    legacy = f"mixed:{opened['dataset']['sha256']}"
    with sqlite3.connect(tmp_path / "catalog.sqlite3") as database:
        database.execute("INSERT INTO datasets VALUES (?, ?)", (legacy, json.dumps(opened["dataset"])))
        database.execute("UPDATE sessions SET dataset_id = ? WHERE id = ?", (legacy, sid))

    async with client_for(tmp_path) as client:
        restored = (await client.get("/api" + path)).json()
        assert restored["replay"]["state"] == "paused"
        assert restored["replay"]["cursor"] == 13
        assert restored["fills"] == after["fills"]
        assert restored["account"]["kill_switch"]
        assert (await client.get("/api" + path + "/indicators")).json()["timestamps"][-1] == restored["replay"]["timestamp"]


async def test_background_replay_and_causal_strategy(tmp_path: Path):
    async with client_for(tmp_path) as client:
        opened = await execute(client, "/sessions", {"warmup": 10}, 201)
        path = f"/sessions/{opened['replay']['id']}"
        await execute(client, path + "/strategy", {"name": "buy_and_hold", "quantity": 10})
        first_step = await execute(client, path + "/replay", {"action": "step"})
        assert first_step["orders"][0]["status"] == "accepted"
        assert first_step["fills"] == []
        started = await execute(client, path + "/replay", {"action": "start", "speed": 16})
        assert started["replay"]["state"] == "running"
        deadline = monotonic() + 3
        while monotonic() < deadline:
            current = (await client.get("/api" + path)).json()
            if current["fills"]:
                break
            await sleep(0.05)
        halted = await execute(client, path + "/replay", {"action": "pause"})
        assert halted["fills"]
        assert halted["replay"]["state"] == "paused"
        await sleep(0.15)
        assert (await client.get("/api" + path)).json()["replay"]["cursor"] == halted["replay"]["cursor"]


async def test_research_runs_are_labelled_and_exportable(tmp_path: Path):
    async with client_for(tmp_path) as client:
        report = await execute(client, "/backtests", {"dataset_id": "mixed"}, 201)
        assert report["evidence"] == "synthetic"
        assert report["evaluation"] == "exploratory"
        assert report["hypothesis"]["observations"] == len(report["segments"]["holdout"]["returns"])
        assert [len(s["curve"]) for s in report["segments"].values()] == [192, 64, 64]
        assert (await client.get("/api/runs/" + report["run_id"])).json() == report

        option = await execute(client, "/labs/options", {"paths": 100, "seed": 42}, 201)
        assert 10.44 < option["price"] < 10.46
        mc = await execute(client, "/labs/monte-carlo", {"paths": 100, "seed": 42}, 201)
        assert mc["evidence"] == "synthetic" and mc["loss_expected_shortfall"] >= mc["loss_var"]
        portfolio = await execute(client, "/labs/portfolio", {}, 201)
        assert portfolio["volatility"] > 0
        ml = await execute(client, "/labs/ml/mixed", {}, 201)
        assert ml["partitions"]["holdout"]["observations"] > 0
        assert len((await client.get("/api/runs")).json()) == 5


async def test_short_holdout_has_no_hypothesis_result(tmp_path: Path):
    file = tmp_path / "small.csv"
    bars = synthetic_dataset(periods=100).candles
    with file.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(bars[0].as_dict()))
        writer.writeheader()
        writer.writerows(bar.as_dict() for bar in bars)
    # This generated import fixture exercises the historical CSV contract only.
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps([{"path": file.name, "symbol": "FIXTURE", "provider": "Generated test fixture",
                                    "exchange": "Fixture", "url": "https://example.test/fixture", "adjustment": "none",
                                    "rights": "Generated by test", "version": "1"}]))
    async with client_for(tmp_path / "api", manifest) as client:
        dataset = next(d for d in (await client.get("/api/datasets")).json() if d["symbol"] == "FIXTURE")
        report = await execute(client, "/backtests", {"dataset_id": dataset["id"]}, 201)
        assert report["hypothesis"] is None
        assert len(report["segments"]["holdout"]["returns"]) == 19

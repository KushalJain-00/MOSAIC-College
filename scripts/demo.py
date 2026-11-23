"""Run the offline MOSAIC flow through the same API used by the desk."""

import argparse
import asyncio
from importlib.metadata import version
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import httpx

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from apps.api.main import create_app


async def run_demo(directory: Path, dataset_id: str, manifest: Path | None) -> dict:
    app = create_app(directory=directory, manifest=manifest)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as client:
            return await exercise(client, dataset_id)


async def exercise(client: httpx.AsyncClient, dataset_id: str) -> dict:
    async def get(path):
        return (await client.get("/api" + path)).raise_for_status().json()

    async def post(path, payload):
        return (await client.post("/api" + path, json=payload)).raise_for_status().json()

    datasets = await get("/datasets")
    dataset = next((item for item in datasets if item["id"] == dataset_id), None)
    if not dataset or dataset["count"] < 160:
        raise ValueError("Use a listed dataset with at least 160 daily bars for the demo.")
    opening = await post("/sessions", {"dataset_id": dataset_id, "warmup": 64})
    session = "/sessions/" + opening["replay"]["id"]
    order = await post(session + "/orders", {"side": "buy", "quantity": 25, "client_order_id": "demo-first-buy"})
    repeated = await post(session + "/orders", {"side": "buy", "quantity": 25, "client_order_id": "demo-first-buy"})
    advanced = await post(session + "/replay", {"action": "step"})
    account = advanced["account"]
    stress = await get(session + "/stress?shock_pct=-15")
    next_order = await post(session + "/orders", {"side": "buy", "quantity": 1})
    halted = await post(session + "/kill-switch", {"enabled": True})
    rejected = await post(session + "/orders", {"side": "buy", "quantity": 1})
    journal = await get(session + "/ledger")
    await post(session + "/kill-switch", {"enabled": False})

    strategy_session = await post("/sessions", {"dataset_id": dataset_id, "warmup": 64})
    strategy_id = "/sessions/" + strategy_session["replay"]["id"]
    await post(strategy_id + "/strategy", {"name": "buy_and_hold", "quantity": 25})
    signal_bar = await post(strategy_id + "/replay", {"action": "step"})
    fill_bar = await post(strategy_id + "/replay", {"action": "step"})

    backtest = await post("/backtests", {"dataset_id": dataset_id, "strategy": "moving_average", "fast": 10, "slow": 30})
    scenario_backtests = []
    for scenario in ("shock", "bear"):
        if scenario == dataset_id:
            continue
        report = await post("/backtests", {"dataset_id": scenario})
        holdout = report["segments"]["holdout"]
        scenario_backtests.append({
            "dataset": report["dataset"], "evidence": report["evidence"], "run_id": report["run_id"],
            "parameters": report["parameters"], "metrics": holdout["metrics"],
            "benchmark_metrics": holdout["benchmark_metrics"], "hypothesis": report["hypothesis"],
        })
    options = await post("/labs/options", {"seed": 42})
    simulation = await post("/labs/monte-carlo", {"seed": 42})
    checks = {
        "starting_capital_is_one_crore": opening["account"]["cash_paise"] == 1_000_000_000,
        "order_accepted_once": order["status"] == "accepted" and repeated["id"] == order["id"],
        "visible_prefix_reveals_one_bar": advanced["candles"][:-1] == opening["candles"],
        "manual_fill_matches_order": any(fill["order_id"] == order["id"] for fill in advanced["fills"]),
        "cash_ledger_reconciles": sum(row["amount_paise"] for row in journal["ledger"]) == account["cash_paise"],
        "equity_reconciles": account["cash_paise"] + account["gross_exposure_paise"] == account["equity_paise"],
        "stress_prices_apply": stress["loss_paise"] > 0 and stress["shock_pct"] == -15,
        "kill_switch_cancels_and_blocks": halted["kill_switch"] and rejected["reason"] == "kill_switch" and
            any(row["id"] == next_order["id"] and row["status"] == "cancelled" for row in journal["orders"]),
        "strategy_waits_for_next_bar": bool(signal_bar["orders"]) and not signal_bar["fills"] and bool(fill_bar["fills"]),
        "compares_aligned_holdout_returns": bool(backtest["hypothesis"]) and
            len(backtest["segments"]["holdout"]["returns"]) == backtest["hypothesis"]["observations"],
        "option_price_matches_reference": abs(options["price"] - 10.4505835722) < 1e-9,
        "expected_shortfall_exceeds_var": simulation["loss_expected_shortfall"] >= simulation["loss_var"],
    }
    if failures := [key for key, value in checks.items() if not value]:
        raise RuntimeError("Demo checks failed: " + ", ".join(failures))
    return {
        "schema": "mosaic-demo/1", "dataset": opening["dataset"], "checks": checks,
        "environment": {"python": sys.version.split()[0],
                        **{package: version(package) for package in ("numpy", "fastapi", "httpx")}},
        "manual_execution": {"order": order, "fill": advanced["fills"], "journal": journal, "stress": stress},
        "strategy_execution": {"orders": fill_bar["orders"], "fills": fill_bar["fills"]},
        "backtest": backtest, "scenario_backtests": scenario_backtests, "options": options, "monte_carlo": simulation,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts/evidence/demo.json")
    parser.add_argument("--dataset-id", default="mixed")
    parser.add_argument("--historical-manifest", type=Path)
    args = parser.parse_args()
    runtime = ROOT / "data/runtime"
    runtime.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="demo-", dir=runtime) as directory:
        evidence = asyncio.run(run_demo(Path(directory), args.dataset_id, args.historical_manifest))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(evidence, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    holdout = evidence["backtest"]["segments"]["holdout"]
    print(f"{len(evidence['checks'])} demo checks passed on {evidence['dataset']['kind']} data.")
    print(f"Holdout observations: {len(holdout['returns'])}. Evidence: {args.output.resolve()}")


if __name__ == "__main__":
    main()

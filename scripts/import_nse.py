"""Normalize separately authorized NSE CSV exports. This tool has no network access."""

import argparse
import csv
import hashlib
import io
import json
import re
from datetime import date, datetime, time
from pathlib import Path

from packages.quant.market_data import COLUMNS, IST, Candle, Dataset, Source


PRICE_COLUMNS = ("open price", "high price", "low price", "close price")
REQUIRED_COLUMNS = {"date", "symbol", "series", "total traded quantity", *PRICE_COLUMNS}
SOURCE_URL = "https://www.nseindia.in/report-detail/eq_security"
LOCALISED_INTEGER = r"(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+|[0-9]{1,2}(?:,[0-9]{2})*,[0-9]{3})"


def normalize_exports(paths: list[Path], symbol: str, availability: time) -> tuple[list[Candle], list[dict]]:
    candles = []
    inputs = []
    for path in paths:
        raw = path.read_bytes()
        reader = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
        headers = [" ".join(value.casefold().split()) for value in next(reader, [])]
        if len(headers) != len(set(headers)) or not REQUIRED_COLUMNS.issubset(headers):
            raise ValueError(f"{path.name} requires unique columns including {', '.join(sorted(REQUIRED_COLUMNS))}")
        count = 0
        for record in reader:
            try:
                row = dict(zip(headers, map(str.strip, record), strict=True))
                if row["symbol"].upper() != symbol or row["series"].upper() != "EQ":
                    continue
                day_text = row["date"]
                if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", day_text):
                    day = date.fromisoformat(day_text)
                else:
                    day = datetime.strptime(day_text, "%d-%b-%Y").date()
                volume = row["total traded quantity"]
                if not re.fullmatch(LOCALISED_INTEGER, volume):
                    raise ValueError("Trade quantity must be a nonnegative integer")
                quotes = [row[key] for key in PRICE_COLUMNS]
                if any(not re.fullmatch(LOCALISED_INTEGER + r"(?:\.[0-9]+)?", value) for value in quotes):
                    raise ValueError("OHLC fields must contain valid decimal prices")
                prices = [value.replace(",", "") for value in quotes]
                candles.append(Candle(datetime.combine(day, availability, tzinfo=IST), *prices, int(volume.replace(",", ""))))
                count += 1
            except ValueError as error:
                raise ValueError(f"{path.name}, row {reader.line_num}: {error}") from error
        inputs.append({"filename": path.name, "sha256": hashlib.sha256(raw).hexdigest(), "rows_matched": count})
    candles.sort(key=lambda bar: bar.timestamp)
    return candles, inputs


def import_history(args: argparse.Namespace) -> dict:
    symbol = args.symbol.strip().upper()
    availability = time.fromisoformat(args.availability_local)
    if availability.tzinfo is not None:
        raise ValueError("Specify --availability-local as an Asia/Kolkata wall-clock time, without an offset")
    if not all(value.strip() for value in (args.rights, args.adjustment, args.version, args.source_url)):
        raise ValueError("Rights, adjustment, version and original source URL require substantive values")
    retrieved = date.fromisoformat(args.retrieved)
    candles, inputs = normalize_exports(args.csv, symbol, availability)
    source = Source("historical", "NSE", args.version, {"rights": args.rights})
    dataset = Dataset(symbol, tuple(candles), source)

    calendar = None
    if args.session_calendar:
        raw = args.session_calendar.read_bytes()
        expected = [date.fromisoformat(value.strip()) for value in raw.decode("utf-8-sig").splitlines() if value.strip()]
        actual = [bar.timestamp.astimezone(IST).date() for bar in dataset.candles]
        if actual != expected:
            raise ValueError("Trading dates do not match the supplied exchange session calendar")
        calendar = {"filename": args.session_calendar.name, "sha256": hashlib.sha256(raw).hexdigest()}

    stem = f"{symbol}-{dataset.sha256[:12]}"
    args.output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = args.output_dir / f"{stem}.csv"
    manifest_path = args.output_dir / "manifest.json"
    provenance_path = args.output_dir / f"{stem}.provenance.json"
    for path in (manifest_path, csv_path, provenance_path):
        if path.exists():
            raise ValueError(f"{path.name} already exists. Use an empty output directory for a new import.")

    content = io.StringIO(newline="")
    writer = csv.DictWriter(content, fieldnames=COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(bar.as_dict() for bar in dataset.candles)
    encoded = content.getvalue().encode()
    manifest = {"path": csv_path.name, "symbol": symbol, "provider": "NSE", "exchange": "NSE",
                "url": args.source_url, "adjustment": args.adjustment, "rights": args.rights, "version": args.version}
    provenance = {
        **manifest,
        "series": "EQ",
        "retrieved_on": retrieved.isoformat(),
        "source_files": inputs,
        "observations": len(dataset.candles),
        "first_availability": dataset.candles[0].timestamp.isoformat(),
        "last_availability": dataset.candles[-1].timestamp.isoformat(),
        "availability_mapping_ist": availability.isoformat(),
        "session_calendar": calendar,
        "normalized_file_sha256": hashlib.sha256(encoded).hexdigest(),
        "dataset_sha256": dataset.sha256,
    }

    with csv_path.open("xb") as stream:
        stream.write(encoded)
    with provenance_path.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(provenance, indent=2, ensure_ascii=False) + "\n")
    with manifest_path.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps([manifest], indent=2, ensure_ascii=False) + "\n")
    return {"manifest": str(manifest_path), "provenance": str(provenance_path), "dataset_sha256": dataset.sha256,
            "observations": len(dataset.candles)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, nargs="+", help="Local, legally obtained equity price/volume CSV files")
    parser.add_argument("--symbol", required=True, help="Ticker in the EQ series")
    parser.add_argument("--rights", required=True, help="Provider authorization and permitted scope for this use")
    parser.add_argument("--adjustment", required=True, help="Documented split, dividend and symbol-change treatment")
    parser.add_argument("--version", required=True, help="Dataset version to record with the study")
    parser.add_argument("--retrieved", required=True, help="Date the source files were obtained (YYYY-MM-DD)")
    parser.add_argument("--availability-local", required=True, help="Daily availability cut-off in Asia/Kolkata")
    parser.add_argument("--source-url", default=SOURCE_URL, help="Original report or licensed-delivery URL")
    parser.add_argument("--session-calendar", type=Path, help="Optional file of expected ISO trading dates, one per line")
    parser.add_argument("--output-dir", type=Path, required=True, help="New local historical dataset directory")
    args = parser.parse_args()
    try:
        print(json.dumps(import_history(args), indent=2, ensure_ascii=False))
    except (ValueError, OSError, csv.Error) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()

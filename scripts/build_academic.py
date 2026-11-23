"""Build the 25-page paper from its editable source and reproducible examples."""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from xml.sax.saxutils import escape

import numpy as np
from reportlab.graphics.shapes import Drawing, Line, Polygon, PolyLine, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from packages.quant.labs import option_analysis, portfolio_simulation  # noqa: E402

INK = colors.HexColor("#182927")
TEAL = colors.HexColor("#0C665A")
SLATE = colors.HexColor("#4B625E")
PAPER = colors.HexColor("#F8F6EF")
RULE = colors.HexColor("#CED9D0")
MINT = colors.HexColor("#D9EBE0")
PAGE_W, PAGE_H = A4
LEFT = 59
CONTENT_W = PAGE_W - 2 * LEFT

STYLES = {
    "title": ParagraphStyle("Title", fontName="Helvetica-Bold", fontSize=28, leading=33, textColor=INK),
    "section": ParagraphStyle("Section", fontName="Helvetica-Bold", fontSize=13, leading=18, textColor=TEAL),
    "body": ParagraphStyle("Body", fontName="Times-Roman", fontSize=13.7, leading=20, textColor=INK),
    "caption": ParagraphStyle("Caption", fontName="Helvetica", fontSize=9.3, leading=13, textColor=SLATE),
    "table": ParagraphStyle("Table", fontName="Helvetica", fontSize=9.8, leading=13.5, textColor=INK),
    "table_head": ParagraphStyle("Table Head", fontName="Helvetica-Bold", fontSize=9.8, leading=14, textColor=INK),
    "contents": ParagraphStyle("Contents", fontName="Helvetica", fontSize=10.7, leading=16.2, textColor=INK),
    "cover_title": ParagraphStyle(
        "Cover title", fontName="Helvetica-Bold", fontSize=50, leading=51, textColor=colors.white, alignment=TA_LEFT,
    ),
    "cover_subtitle": ParagraphStyle(
        "Cover subtitle", fontName="Times-Roman", fontSize=26, leading=32, textColor=colors.HexColor("#DDE9E2"),
    ),
    "cover_summary": ParagraphStyle(
        "Cover summary", fontName="Times-Roman", fontSize=15.5, leading=23, textColor=colors.HexColor("#DDE9E2"),
    ),
}


def paragraph(text: str, style: str = "body") -> Paragraph:
    markup = escape(text)
    markup = re.sub(r"\[([^\]]+)\]\((https?://[^\s)]+)\)", r'<link href="\2" color="#0C665A"><u>\1</u></link>', markup)
    markup = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", markup)
    return Paragraph(markup, STYLES[style])


def table(rows: list[list[str]], widths: list[float] | None = None) -> Table:
    formatted = [[paragraph(value, "table_head" if index == 0 else "table") for value in row]
                 for index, row in enumerate(rows)]
    widths = widths or [CONTENT_W * 0.30, CONTENT_W * 0.70]
    result = Table(formatted, colWidths=widths, hAlign="LEFT")
    result.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), MINT),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, RULE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    return result


def process_figure(labels: list[tuple[str, str]]) -> Drawing:
    diagram = Drawing(CONTENT_W, 80)
    width = (CONTENT_W - (len(labels) - 1) * 18) / len(labels)
    for index, (heading, detail) in enumerate(labels):
        left = index * (width + 18)
        diagram.add(Rect(left, 20, width, 43, rx=4, ry=4, fillColor=MINT, strokeColor=RULE))
        diagram.add(String(left + width / 2, 43, heading, textAnchor="middle", fontName="Helvetica-Bold",
                           fontSize=8.8, fillColor=INK))
        diagram.add(String(left + width / 2, 29, detail, textAnchor="middle", fontName="Helvetica",
                           fontSize=7.4, fillColor=SLATE))
        if index + 1 < len(labels):
            end = left + width + 16
            diagram.add(Line(left + width + 2, 41.5, end, 41.5, strokeColor=TEAL))
            diagram.add(Polygon([end, 41.5, end - 5, 44.4, end - 5, 38.6], fillColor=TEAL, strokeColor=None))
    return diagram


def simulation_chart(result: dict) -> tuple[Drawing, str]:
    bands = result["path_bands"]
    diagram = Drawing(CONTENT_W, 205)
    plot_l, plot_b, plot_w, plot_h = 49, 35, CONTENT_W - 62, 144
    tick_size = 20
    min_y = math.floor(min(bands["lower"]) / 100_000 / tick_size) * tick_size
    max_y = math.ceil(max(bands["upper"]) / 100_000 / tick_size) * tick_size

    def y_at(lakhs: float) -> float:
        return plot_b + plot_h * (lakhs - min_y) / (max_y - min_y)

    def flatten(series: list[float]) -> list[float]:
        return [coordinate for time, value in zip(bands["years"], series, strict=True)
                for coordinate in (plot_l + plot_w * time, y_at(value / 100_000))]

    for value in range(min_y, max_y + 1, tick_size):
        y = y_at(value)
        diagram.add(Line(plot_l, y, plot_l + plot_w, y, strokeColor=RULE, strokeWidth=0.5))
        diagram.add(String(plot_l - 9, y - 3, str(value), textAnchor="end", fontSize=8, fillColor=SLATE))
    lower = flatten(bands["lower"])
    upper = flatten(bands["upper"])
    upper_reversed = [coordinate for index in range(len(upper) - 2, -1, -2) for coordinate in upper[index:index + 2]]
    diagram.add(Polygon(lower + upper_reversed, fillColor=MINT, strokeColor=None))
    diagram.add(PolyLine(flatten(bands["median"]), strokeColor=TEAL, strokeWidth=2))
    for quarter in range(5):
        label = f"{quarter / 4:g}"
        x = plot_l + plot_w * quarter / 4
        diagram.add(String(x, plot_b - 14, label, textAnchor="middle", fontSize=8, fillColor=SLATE))
    diagram.add(String(plot_l, 189, "Portfolio value (INR lakh)", fontName="Helvetica-Bold", fontSize=9,
                       fillColor=INK))
    diagram.add(String(plot_l + plot_w / 2, 4, "Years", textAnchor="middle", fontSize=9, fillColor=SLATE))
    diagram.add(Line(CONTENT_W - 138, 192, CONTENT_W - 122, 192, strokeColor=TEAL, strokeWidth=2))
    diagram.add(String(CONTENT_W - 116, 189, "Median", fontSize=8, fillColor=SLATE))
    diagram.add(Rect(CONTENT_W - 73, 187.5, 13, 8, fillColor=MINT, strokeColor=None))
    diagram.add(String(CONTENT_W - 54, 189, "95% band", fontSize=8, fillColor=SLATE))
    return diagram, ("Synthetic example generated by portfolio_simulation. Seed 42, 2,000 paths, 60 steps, "
                     "INR 1 crore starting value. Two assets at 60/40 weights, correlation 0.30.")


def evidence_blocks(key: str, titles: list[str], examples: dict, historical_note: str) -> list[tuple[object, int]]:
    process = {
        "architecture": [
            ("Validated data", "OHLCV + fingerprint"), ("Replay", "Visible prefix"),
            ("Trading + risk", "Orders, fills, limits"), ("SQLite", "Ledger and audit"),
        ],
        "execution": [
            ("Submission", "Input decision"), ("Pre-trade risk", "Accept or reject"),
            ("Next bar", "Check eligibility"), ("Fill-time risk", "Recheck exposure"), ("Ledger", "Commit effects"),
        ],
        "inference": [
            ("Aligned returns", "Pair each session"), ("Excess return", "Center at zero"),
            ("Circular blocks", "Sample with replacement"), ("Tail estimate", "Count exceedances"),
        ],
    }
    if key in process:
        return [(process_figure(process[key]), 6)]
    if key == "contents":
        rows = [(f"{index:02}", title) for index, title in enumerate(titles, 1) if index not in (1, 3)]
        return [(paragraph(f"**{number}**  {title}", "contents"), 2)
                for number, title in rows]
    if key == "option-example":
        result = examples["option"]
        mc = result["monte_carlo"]
        lo, hi = mc["confidence_interval"]
        rows = [
            ["Method", "European call value, INR per contract unit"],
            ["Black-Scholes", f"{result['price']:.4f}"],
            ["200-step CRR", f"{result['binomial_price']:.4f}"],
            ["Monte Carlo", f"{mc['price']:.4f} (95% interval {lo:.4f} to {hi:.4f})"],
        ]
        return [(table(rows), 8), (paragraph(
            "Computed model case. Spot and strike INR 100, time one year, rate 5%, volatility 20%, "
            "zero dividends, and 20,000 simulated payoffs at seed 42.", "caption"), 16)]
    if key == "simulation-chart":
        chart, caption = simulation_chart(examples["portfolio"])
        return [(chart, 7), (paragraph(caption, "caption"), 16)]
    if key == "database":
        return [
            (table([
                ["Relationship", "Persistence rule"],
                ["Order to fills", "At most one fill per order and bar timestamp."],
                ["Fill to cash ledger", "A fill identifier produces at most one cash-ledger movement."],
                ["Bars to marks", "An instrument mark points to an observed timestamp."],
                ["Order to events", "Append-only audit entries connect decisions with order identifiers."],
            ]), 16),
        ]
    if key == "historical-evidence":
        return [(paragraph(historical_note), 14)]
    if key == "independent-execution":
        review = ROOT / "artifacts/academic/independent-execution-check.json"
        if not review.is_file():
            return []
        result = json.loads(review.read_text(encoding="utf-8"))
        realized = result["partial_fills"]["final_account"]["realized_pnl_paise"]
        return [(paragraph(
            "A separate reviewer reproduced partial fills, fee rounding and proportional cost basis "
            f"on a synthetic fixture. Realized gain reconciled to {realized:,} paise. The review "
            "also exercised an opening-gap rejection and rollback after an injected ledger-write error."
        ), 14)]
    raise ValueError(f"Unknown paper directive @{key}")


def render_cover(canvas: Canvas, source: str) -> None:
    lines = [part.strip() for part in source.split("\n\n") if part.strip()]
    canvas.setFillColor(colors.HexColor("#13342F"))
    canvas.rect(0, 0, PAGE_W, PAGE_H, stroke=0, fill=1)
    canvas.setFillColor(colors.HexColor("#9DE4C5"))
    canvas.rect(LEFT, PAGE_H - 179, 56, 4, stroke=0, fill=1)
    y = PAGE_H - 211
    for line, style, spacing in (
        (lines[0].removeprefix("# "), "cover_title", 13),
        (lines[1].removeprefix("## "), "cover_subtitle", 39),
        (lines[2], "cover_subtitle", 35),
    ):
        item = paragraph(line, style)
        _, height = item.wrap(CONTENT_W, y)
        item.drawOn(canvas, LEFT, y - height)
        y -= height + spacing
    item = paragraph(lines[4], "cover_summary")
    _, height = item.wrap(CONTENT_W - 38, y)
    item.drawOn(canvas, LEFT, y - height)
    canvas.setFillColor(colors.HexColor("#9DE4C5"))
    canvas.setFont("Helvetica-Bold", 11)
    canvas.drawString(LEFT, 65, lines[3])
    canvas.showPage()


def build_paper(output: Path, examples: dict, historical_note: str) -> None:
    raw_pages = (ROOT / "academic/paper/paper.md").read_text(encoding="utf-8").split("---PAGE---")
    pages = [page.strip() for page in raw_pages]
    titles = [page.splitlines()[0].removeprefix("# ") for page in pages]
    if len(pages) != 25:
        raise ValueError(f"Paper must contain 25 pages. Found {len(pages)}.")
    output.parent.mkdir(parents=True, exist_ok=True)
    canvas = Canvas(str(output), pagesize=A4, invariant=1, pageCompression=1)
    canvas.setTitle("MOSAIC College | Engineering a simulated proprietary trading desk")
    canvas.setAuthor("MOSAIC College academic project")
    canvas.setDateFormatter(lambda *_: "D:20261124000000+05'30'")
    render_cover(canvas, pages[0])
    for number, (title, source) in enumerate(zip(titles[1:], pages[1:], strict=True), 2):
        canvas.setFillColor(PAPER)
        canvas.rect(0, 0, PAGE_W, PAGE_H, stroke=0, fill=1)
        canvas.setFillColor(SLATE)
        canvas.setFont("Helvetica-Bold", 9)
        canvas.drawString(LEFT, PAGE_H - 45, "MOSAIC COLLEGE")
        canvas.setStrokeColor(RULE)
        canvas.line(LEFT, PAGE_H - 54, PAGE_W - LEFT, PAGE_H - 54)
        canvas.setFont("Helvetica", 9)
        canvas.drawString(LEFT, 39, "Academic case study")
        canvas.drawRightString(PAGE_W - LEFT, 39, f"{number:02d} / {len(pages)}")
        anchor = f"page-{number}"
        canvas.bookmarkPage(anchor)
        canvas.addOutlineEntry(title, anchor)
        y = PAGE_H - 81
        blocks = [(paragraph(title, "title"), 16)]
        source_body = source.partition("\n\n")[2]
        for block in re.split(r"\n\s*\n", source_body):
            if block.startswith("@"):
                blocks.extend(evidence_blocks(block[1:], titles, examples, historical_note))
            elif block.startswith("|"):
                rows = [[value.strip() for value in row.strip().strip("|").split("|")] for row in block.splitlines()]
                blocks.append((table(rows), 16))
            elif block.startswith("## "):
                blocks.append((paragraph(block[3:], "section"), 4))
            elif block:
                blocks.append((paragraph(block.replace("\n", " ")), 13))
        for item, spacing in blocks:
            _, height = item.wrap(CONTENT_W, y - 65)
            if y - height < 65:
                raise ValueError(f"Page {number} ({title}) overflows its content area")
            item.drawOn(canvas, LEFT, y - height)
            y -= height + spacing
        canvas.showPage()
    canvas.save()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts/academic/MOSAIC-College-Research-Paper.pdf")
    parser.add_argument("--examples-output", type=Path, default=ROOT / "artifacts/academic/quantitative-examples.json")
    args = parser.parse_args()
    examples = {
        "numpy_version": np.__version__,
        "option": option_analysis(spot=100, strike=100, years=1, rate=.05, volatility=.20, paths=20_000, seed=42),
        "portfolio": portfolio_simulation(seed=42),
    }
    build_paper(args.output, examples, (
        "This edition includes computed synthetic and analytical model examples. "
        "Any historical result is reported with its separate run artifact, dataset fingerprint, analysis settings "
        "and intervals. Independent reproduction has its own verification record and scope."
    ))
    args.examples_output.parent.mkdir(parents=True, exist_ok=True)
    args.examples_output.write_text(json.dumps(examples, indent=2, allow_nan=False) + "\n", encoding="utf-8")

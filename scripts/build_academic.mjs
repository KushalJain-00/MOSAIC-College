import { mkdir, readFile, writeFile } from "node:fs/promises";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import slides from "../academic/presentation/slides.mjs";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const output = resolve(process.argv[2] || join(root, "artifacts/academic/.build/draft.pptx"));
const previews = process.env.MOSAIC_SLIDE_PREVIEWS;
const entry = process.env.MOSAIC_ARTIFACT_TOOL;
const { Presentation, PresentationFile } = await import(entry ? pathToFileURL(entry).href : "@oai/artifact-tool");
const examples = process.env.MOSAIC_ACADEMIC_EXAMPLES || join(root, "artifacts/academic/quantitative-examples.json");
const computation = JSON.parse(await readFile(examples, "utf-8"));

const W = 1280;
const H = 720;
const margin = 78;
const bodyWidth = W - margin * 2;
const font = "Liberation Sans";
const palette = {
  paper: "#F8F6EF", dark: "#14342E", ink: "#172B26", muted: "#4D625B",
  teal: "#096459", line: "#CCD7CF", mint: "#A5DDC6", white: "#FFFFFF",
};
const deck = Presentation.create({ slideSize: { width: W, height: H } });

function text(slide, name, value, left, top, width, height, style = {}) {
  const shape = slide.shapes.add({
    name, geometry: "textbox", position: { left, top, width, height },
    fill: "none", line: { fill: "none", width: 0 },
  });
  shape.text = value;
  shape.text.style = {
    typeface: font, fontSize: "19pt", color: palette.ink, verticalAlignment: "top",
    insets: { top: 0, bottom: 0, left: 0, right: 0 }, ...style,
  };
  return shape;
}

function line(slide, name, left, top, width, color = palette.line, height = 1) {
  slide.shapes.add({
    name, geometry: "rect", position: { left, top, width, height },
    fill: color, line: { fill: "none", width: 0 },
  });
}

function addCover(slide, spec) {
  slide.background.fill = palette.dark;
  line(slide, "Cover accent", margin, 166, 73, palette.mint, 5);
  text(slide, "Series", spec.label.toUpperCase(), margin, 183, 520, 32,
    { color: palette.mint, fontSize: "15pt", bold: true });
  text(slide, "Title", spec.title, margin, 245, bodyWidth, 120,
    { color: palette.white, fontSize: "72pt", bold: true });
  text(slide, "Subtitle", spec.subtitle, margin + 3, 375, 1050, 72,
    { color: "#DAEAE3", fontSize: "28pt" });
  text(slide, "Edition", "November 2026", margin + 3, 590, 440, 44,
    { color: palette.mint, fontSize: "15pt" });
}

function addHeader(slide, spec, index) {
  slide.background.fill = palette.paper;
  text(slide, "Title", spec.title, margin, 61, bodyWidth, 73, { fontSize: "38pt", bold: true });
  line(slide, "Footer rule", margin, 657, bodyWidth);
  text(slide, "Project", "MOSAIC COLLEGE", margin, 667, 180, 22,
    { fontSize: "9pt", bold: true, color: palette.muted });
  text(slide, "Slide index", String(index + 1).padStart(2, "0"), W - margin - 40, 667, 40, 22,
    { fontSize: "10pt", color: palette.muted, alignment: "right" });
  if (spec.lead) {
    text(slide, "Lead", spec.lead, margin, 140, bodyWidth, 62, { color: palette.muted, fontSize: "21pt" });
  }
}

function addRows(slide, spec) {
  const firstTop = 249;
  const rowHeight = 81;
  const labelWidth = 305;
  spec.rows.forEach(([name, detail], index) => {
    const top = firstTop + rowHeight * index;
    line(slide, "Row separator " + index, margin, top - 10, bodyWidth);
    text(slide, "Row label " + index, name, margin, top + 10, labelWidth - 16, 58,
      { fontSize: "19pt", bold: true, color: palette.teal });
    text(slide, "Row detail " + index, detail, margin + labelWidth, top + 10, bodyWidth - labelWidth, 58);
  });
}

function addSplit(slide, spec) {
  line(slide, "Statement marker", margin, 206, 56, palette.teal, 4);
  text(slide, "Statement", spec.statement, margin, 235, 440, 266,
    { color: palette.teal, fontSize: "36pt", bold: true });
  spec.groups.forEach(([name, detail], index) => {
    const y = 187 + index * 142;
    text(slide, "Group header " + index, name, 620, y, 567, 36, { fontSize: "19pt", bold: true });
    text(slide, "Group explanation " + index, detail, 620, y + 45, 567, 78, { color: palette.muted });
    if (index < spec.groups.length - 1) line(slide, "Group separator " + index, 620, y + 120, 565);
  });
}

function addFlow(slide, spec) {
  const gap = 30;
  const blockWidth = (bodyWidth - gap * (spec.boxes.length - 1)) / spec.boxes.length;
  spec.boxes.forEach(([label, desc], index) => {
    const x = margin + index * (blockWidth + gap);
    const y = 293;
    line(slide, "Stage line " + index, x, y - 8, blockWidth, palette.teal, 3);
    text(slide, "Stage " + index, label, x, y + 20, blockWidth, 42, { fontSize: "20pt", bold: true });
    text(slide, "Stage detail " + index, desc, x, y + 72, blockWidth, 62,
      { fontSize: "17pt", color: palette.muted });
    if (index + 1 < spec.boxes.length) {
      text(slide, "Connector " + index, "›", x + blockWidth + 8, y + 8, gap - 12, 48,
        { color: palette.teal, fontSize: "22pt", bold: true });
    }
  });
  addFoot(slide, spec);
}

function addFoot(slide, spec) {
  text(slide, "Assumptions", spec.foot, margin, 602, bodyWidth, 40,
    { fontSize: "14pt", color: palette.muted });
}

function addTable(slide, spec) {
  const option = computation.option;
  const mc = option.monte_carlo;
  const rows = spec.calculation === "option" ? [
    ["Method", "Call price, INR", "95% sampling interval"],
    ["Black-Scholes", option.price.toFixed(4), "—"],
    ["200-step CRR", option.binomial_price.toFixed(4), "—"],
    ["Monte Carlo", mc.price.toFixed(4), mc.confidence_interval.map((value) => value.toFixed(4)).join(" to ")],
  ] : spec.rows;
  const table = slide.tables.add({
    rows: rows.length, columns: rows[0].length, values: rows,
    left: margin, top: 233, width: bodyWidth, height: 260,
    columnWidths: spec.columns.map((share) => share * bodyWidth),
  });
  table.styleOptions = {
    headerRow: false, totalRow: false, firstColumn: false, lastColumn: false,
    bandedRows: false, bandedColumns: false,
  };
  table.rows.forEach((row) => { row.height = 65; });
  rows.forEach((cells, row) => {
    cells.forEach((_value, col) => {
      const cell = table.getCell(row, col);
      cell.fill = row === 0 ? "#DCEAE2" : row % 2 ? "#FFFFFF" : "#F0F4EE";
      cell.text.style = { typeface: font, fontSize: "18pt", color: palette.ink, bold: row === 0 };
    });
  });
  addFoot(slide, spec);
}

function addChart(slide, spec) {
  const bands = computation.portfolio.path_bands;
  const indices = [0, 6, 12, 18, 24, 30, 36, 42, 48, 54, 60];
  const lakhs = (band) => indices.map((index) => Number((band[index] / 100_000).toFixed(2)));
  slide.charts.add("line", {
    position: { left: margin, top: 217, width: bodyWidth, height: 354 },
    categories: indices.map((index) => bands.years[index].toFixed(1)),
    series: [
      { name: "2.5th percentile", values: lakhs(bands.lower), stroke: { fill: "#789990", width: 2 } },
      { name: "Median", values: lakhs(bands.median), stroke: { fill: palette.teal, width: 3 } },
      { name: "97.5th percentile", values: lakhs(bands.upper), stroke: { fill: "#457D66", width: 2 } },
    ],
    fill: palette.paper,
    hasLegend: true,
    legend: { position: "bottom", textStyle: { fontSize: 17, fill: palette.ink, typeface: font } },
    xAxis: {
      title: { text: "Years", textStyle: { fontSize: 16, typeface: font } },
      textStyle: { fontSize: 15, fill: palette.muted, typeface: font },
    },
    yAxis: {
      title: { text: "Portfolio value (INR lakh)", textStyle: { fontSize: 16, typeface: font } },
      textStyle: { fontSize: 15, fill: palette.muted, typeface: font },
      min: 60, max: 160, majorUnit: 20, numberFormatCode: "0",
      majorGridlines: { fill: palette.line, width: 1 },
    },
  });
  addFoot(slide, spec);
}

const layouts = { rows: addRows, split: addSplit, flow: addFlow, table: addTable, chart: addChart };
for (const [index, spec] of slides.entries()) {
  const slide = deck.slides.add();
  if (spec.type === "cover") {
    addCover(slide, spec);
  } else {
    addHeader(slide, spec, index);
    layouts[spec.type](slide, spec);
  }
  slide.speakerNotes.text = spec.notes;
}

await mkdir(dirname(output), { recursive: true });
await (await PresentationFile.exportPptx(deck)).save(output);
if (previews) {
  await mkdir(previews, { recursive: true });
  for (const [index, slide] of deck.slides.items.entries()) {
    const image = await deck.export({ slide, format: "png", scale: 1 });
    await writeFile(join(previews, "slide-" + String(index + 1).padStart(2, "0") + ".png"),
      new Uint8Array(await image.arrayBuffer()));
  }
}
console.log("Wrote " + slides.length + " slides to " + output);

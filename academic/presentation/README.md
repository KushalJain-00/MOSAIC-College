# Presentation source

Edit [slides.mjs](slides.mjs) for slide copy, notes and content. The PowerPoint deck uses native text, two native tables and an editable native chart with an embedded workbook. The quantitative figures are regenerated from the same inputs as the paper.

The build uses the Codex workspace presentation runtime. Set:

- `MOSAIC_ARTIFACT_TOOL` to the bundled package's `@oai/artifact-tool/dist/artifact_tool.mjs` entry.
- `MOSAIC_PRESENTATIONS_SKILL` to the installed Presentations skill directory. The materializer and verification scripts are in its `container_tools` subdirectory.

Run from the project root with the bundled Node executable on your path:

```sh
python scripts/build_academic.py
MOSAIC_ACADEMIC_BUILD="$(mktemp -d "$PWD/artifacts/academic/build.XXXXXX")"
node scripts/build_academic.mjs "$MOSAIC_ACADEMIC_BUILD/draft.pptx"

python "$MOSAIC_PRESENTATIONS_SKILL/container_tools/materialize_literal_chart_workbooks.py" \
  "$MOSAIC_ACADEMIC_BUILD/draft.pptx" "$MOSAIC_ACADEMIC_BUILD/presentation.pptx" \
  --workspace "$PWD" --receipt "$MOSAIC_ACADEMIC_BUILD/chart-snapshot.json"

python "$MOSAIC_PRESENTATIONS_SKILL/container_tools/native_quantitative_chart_gate.py" \
  "$MOSAIC_ACADEMIC_BUILD/presentation.pptx" --expected-chart-slides 12 --require-embedded-workbook-slide 12
```

The second command creates a new file with the chart data embedded as a reproducible workbook snapshot. Source numbers are in `artifacts/academic/quantitative-examples.json`, with a seed and model inputs.

# Academic artifact verification

- The research PDF rendered as 25 A4 pages. It contains selectable text, 24 outline entries and at least eight linked references on its final page. All pages were rendered with Poppler and inspected. Rebuilding the PDF and model data from the same workspace inputs produced identical bytes.
- The editable PPTX contains 16 slides. LibreOffice Impress opened and exported all 16 for visual inspection. Package and layout validators passed, including the native tables on slides 7 and 11 and the workbook and cache correspondence for the native chart on slide 12. The checks used LibreOffice and OOXML inspection.
- The figure and table inputs come from the simulated and analytical reports in [quantitative-examples.json](quantitative-examples.json). The independent trading cases and their checked scope are in [independent-execution-check.json](independent-execution-check.json).
- The [paper source](../../academic/paper/paper.md), [presentation source](../../academic/presentation/slides.mjs), [system diagrams](../../academic/paper/diagrams.md), and [viva guide](../../docs/13-viva-preparation/guide.md) accompany the exports.

The academic exports report model examples and specific independent implementation checks. Historical evaluations use their separate study records and dataset identifiers.

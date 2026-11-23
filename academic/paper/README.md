# Research paper source

Edit [paper.md](paper.md) and keep the 25 page sections separated by the page marker. The ReportLab builder renders the paper, validates section fit and regenerates the option and portfolio examples used in the paper and presentation.

From the project root, install the application requirements and the separate academic dependency. Then generate the PDF and the model data.

```sh
python -m pip install -r requirements.txt -r requirements-academic.txt
python scripts/build_academic.py
pdfinfo artifacts/academic/MOSAIC-College-Research-Paper.pdf
```

The independent trading review reproduces its selected accounting, risk and transaction cases through the public trading-book methods and an isolated SQLite failure fixture.

```sh
python academic/paper/reproduce_execution_review.py
```

See [academic methodology](../../docs/01-design-thinking/academic-methodology.md), [model specification](../../docs/05-probability-statistics/model-specification.md) and [viva guide](../../docs/13-viva-preparation/guide.md).

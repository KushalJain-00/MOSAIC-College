# MOSAIC College

A local academic prototype of a proprietary quantitative trading firm. Replay observable daily market bars, submit simulated orders against mandatory risk limits, reconcile the resulting ledger, and evaluate quantitative models in a React desk backed by FastAPI and SQLite.

The [faculty approval record](academic/assignment-brief/faculty-approval.md) documents the owner's confirmation. The [revised academic methodology](docs/01-design-thinking/academic-methodology.md) covers Design Thinking, Web Technology, Python, and Probability & Statistics.

## Run the desk

From the project root with Python 3.14 and Node 24 or later:

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
npm --prefix apps/web ci
npm --prefix apps/web run build
python -m uvicorn apps.api.main:app --host 127.0.0.1 --port 8000
```

Open [the desk](http://127.0.0.1:8000/) or [the OpenAPI schema](http://127.0.0.1:8000/openapi.json). Use one Uvicorn worker with one runtime directory. The app is designed for local, loopback use. After dependency installation and the web build, the default demo runs offline. The three included markets are seed-generated and labeled synthetic.

## Reproduce the evidence

```sh
python -m pytest -q
npm --prefix apps/web run typecheck
python scripts/demo.py
python -m scripts.reproduce_model_review
python academic/paper/reproduce_execution_review.py
```

The demo verifies replay, order idempotency, fill timing, cash and equity reconciliation, stress, the kill switch, aligned holdout returns, option pricing and tail measurements. It writes a [synthetic evidence record](artifacts/evidence/demo.json). Numerical and accounting reproductions were run by separate project reviewers. A historical OHLCV adapter and [frozen study protocol](docs/07-strategy-backtesting/historical-protocol.md) are available for a separately authorized export. The repository contains no historical market observations or historical performance findings.

## Terminal direction

The [five-repository review](docs/14-reference-research/README.md) records the source evidence and what applies to MOSAIC. The [terminal redesign specification](docs/03-web-technology/terminal-redesign.md) maps the supplied Fincept screens to the local data and workflows.

## Deliverables

- [Research paper PDF](artifacts/academic/MOSAIC-College-Research-Paper.pdf) and [editable source](academic/paper/paper.md)
- [Editable presentation](artifacts/academic/MOSAIC-College-Presentation.pptx) and [generator source](academic/presentation/slides.mjs)
- [Academic artifact verification](artifacts/academic/verification.md)
- [Architecture and contracts](docs/02-system-architecture/contracts.md), [execution and database diagrams](academic/paper/diagrams.md), and [mathematical models](docs/05-probability-statistics/model-specification.md)
- [Desk and offline demo guide](docs/12-user-guides/offline-demo.md), [developer guide](docs/04-python-engineering/developer-guide.md), and [viva guide](docs/13-viva-preparation/guide.md)
- [Requirements matrix](docs/00-project-management/requirements-matrix.md) and [checkpoint status](docs/00-project-management/project-status.md)

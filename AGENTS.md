# MOSAIC College

Independent academic prototype of a proprietary quantitative trading firm. Keep application files, instructions, data, tests and artifacts within this workspace. Use only project-local simulated execution and project-local data. The original firm's systems and data are outside scope.

The project owner confirmed faculty approval of engineering and statistical validation. The [approval record](academic/assignment-brief/faculty-approval.md) and [methodology](docs/01-design-thinking/academic-methodology.md) govern academic scope. Cover Design Thinking, Web Technology, Python, and Probability & Statistics. Attribute all results to their actual data sources and review history.

- Keep the API, web client, market data, research, trading and risk behind explicit contracts. Use only the visible data prefix for replay.
- Commit a fill and its accounting consequences together. Use integer paise in the ledger. Apply risk before acceptance and before fill. Verify capital, exposure and accounting invariants.
- Freeze strategy, costs, baseline and test design before consulting the declared historical holdout. Record failure cases and limitations.
- Run python -m pytest -q and npm --prefix apps/web run build. Verify changed workflows at their normal entry points and run the offline demo before release.
- The orchestrator assigns bounded ownership. Critical math, execution and risk need a reviewer independent of implementation. Record handoffs, test commands and acceptance decisions in [project management](docs/00-project-management/).
- Use small commits with action-oriented subjects that name the subsystem. A feature is complete when its integration, documentation and verification are recorded.

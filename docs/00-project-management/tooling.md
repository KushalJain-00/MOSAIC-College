# Project tooling

Environment checked on 24 November 2026. The workspace uses Codex CLI 0.171.0, Python 3.14.10, Node.js 26.12.1, npm 11.20.0 and Git 2.56.1. The host exposed eight CPU threads, 7.5 GiB of RAM and about 316 GiB of free disk space at the time of inspection.

## Agent configuration

The project has 13 TOML role profiles under `.codex/agents/`, reflecting the [engineering roster](agent-roster.md). Each profile declares a name, description and scoped instructions. Model choice and permissions inherit from the active Codex session. The native tool in this chat dispatched subagents by task prompt and file ownership. Clients that expose named custom-agent selection can reuse the role files. [Codex custom agent setup](https://learn.chatgpt.com/docs/agent-configuration/subagents#custom-agents)

The repo-local skill lives at `.agents/skills/mosaic-validation/SKILL.md`. It routes reviewers to domain tests, the historical protocol, artifact checks and viva preparation. The role files and skill were placed through a narrowly scoped, auto-reviewed write to the protected project directories after ordinary writes returned a read-only filesystem error. Python `tomllib` parsed all 13 installed role files. The bundled skill-creator `quick_validate.py` accepted the installed skill. A CLI prompt inspection stopped on a read-only setup path, so live discovery was outside the verification scope. [Codex local skill locations](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills)

## Tools and selection

| Area | Verified availability and project decision |
| --- | --- |
| Project management | Git is initialized locally. `gh` 2.103.3 and the GitHub connector are available. `gh auth status` did not identify a usable CLI session in this environment, and the Git repository has no configured remote. Local development and CI configuration use repository files. |
| Browser and UI | Agent Browser 0.41.2 and the browser automation tool are available. The installed Taste and Impeccable skills support terminal design review. The Figma connector is available for a future task that explicitly uses a Figma file. |
| MCP and plugins | CLI MCP listing showed node_repl, REA, Reticle and browser computer use enabled. CLI inventory and chat tool exposure are distinct. The chat exposes app tools and document, presentation and browser capabilities. The Context7 skill is installed. Framework documentation and running browser checks suffice for the current stack. |
| Documents and presentations | Poppler 26.11.0 command-line tools and the bundled PDF and presentation skills are available. Build sources and rendered output belong in `scripts/`, `academic/` and `artifacts/`. |
| Engineering and numerical references | The project uses its local pytest, FastAPI, NumPy and scikit-learn stack, plus SciPy for numerical reproduction. Built-in delegation, the installed security-audit skill and browser checks cover the current review workflow. Superpowers, Trail of Bits skill bundles and an additional Playwright MCP were deferred. NautilusTrader, LEAN and Qlib remain optional architecture references. |
| Viva preparation | The local [viva guide](../13-viva-preparation/guide.md) and reproducible numerical examples support preparation. External tutoring resources are optional study aids. |

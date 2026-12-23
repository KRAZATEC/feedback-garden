# Implementation ledger • v0.2

Current evidence and remaining owner decisions are in [the production audit](RELEASE_AUDIT.md). New code covers the credit economy in feedback_garden/economy.py and engine.py, database migration and verified restore in storage.py, API and CLI controls, economic benchmarks, studio views, generated request contracts and packaging. Added regression tests in tests/test_release.py and extended frontend/e2e/check.py. Release evidence is stored under docs and research. Original records below are retained for traceability.

## Historical v0.1

Local research MVP verified on Windows. Production release audit incomplete. This directory began empty with no Git metadata. The two supplied Markdown documents are retained as references. The application is a source checkout with a separate Python wheel and Vite build.

| Area | Files | Evidence and limits |
|---|---|---|
| Foundation | pyproject.toml, uv.lock, frontend/package*.json, .github/workflows/check.yml, fixtures, .env.example | New uv environment on 3.12.12 and Node 22.20.0. CI defined but not run remotely. |
| Simulation and rankings | feedback_garden/engine.py | Eight policies, two dynamic preference rules and fixed ablations, creator learning. No turnover, payments, optional slate constraints or custom plugin loader. |
| Replay and service | feedback_garden/storage.py, api.py, cli.py | Transactional SQLite, compressed per-tick evidence, warm forks, restore by backup copy. Recovery tested via expired lease and restart simulation. No process-kill test or upgrade from prior schemas. |
| Benchmark | feedback_garden/bench.py, research/ | Five held-out seeds across 36 conditions and a 200-tick signature experiment. See REPORT.md and raw JSON. Test data are exploratory. Earlier training and demo artifacts predate final config validation. Older stored demo fe603e5f3af1 is replayable but engine hash protection prevents branching. Select a3b885fe3839 for the current demo. |
| Studio | frontend/src, frontend/e2e, Start Garden.cmd | Eight views. SVG instead of Canvas. Typed UI models with dynamic metric fields, no generated client. Edge automated workflow and 390-pixel page-width check. No full accessibility or browser performance audit. |
| Verification | tests/test_lab.py, docs/observatory.png | Unit, property, API and browser checks. Browser evidence generated against a temporary database. |

## Commands

Final successful checks returned exit code 0.

- `uv sync --frozen`, `uv run garden init`, `uv run garden doctor`, `uv run garden demo --output research/current.json`
- `uv run pytest -q` — 21 passed in 4.61 s. Starlette warned about deprecated httpx test transport.
- `uv run ruff check feedback_garden tests frontend/e2e research/protocol.py` and `uv run mypy feedback_garden` — clean, default mypy coverage with Pydantic plugin.
- `uv build --wheel` — built the Python package. Serve from the project root with the frontend build available or set GARDEN_UI.
- `npm.cmd ci --prefix frontend --no-audit --no-fund` and `npm.cmd run build --prefix frontend` — passed. npm reported esbuild's install script lacks an explicit allowScripts entry.
- `uv run python frontend/e2e/check.py` — passed demo, node selection, midpoint fork, comparison, download, reload, larger run pause/resume/cancel and navigation. Uses an ephemeral loopback port after a fixed-port collision.
- `uv run garden benchmark --split test --output research/test.json` and `uv run python research/protocol.py` — completed after distinguishing early and late switches in the protocol idempotency key.
- `.venv\Scripts\garden.exe serve` — verified root HTTP 200, health, nine saved jobs and the current demo snapshot on port 51483.

## Before a production release

Exercise hard crashes under load, disk exhaustion and schema migration. Validate broader behavioral assumptions and independent seed sets, conduct the literature and security reviews, check third-party licensing, choose a project license and verify distribution on another machine. The JSON export includes all metrics and the selected run's final available frame. Complete trace transfer requires a database backup. Automatic comparisons align by tick only. Check matching configs before interpreting unrelated CLI comparisons. No deployment or publication performed.


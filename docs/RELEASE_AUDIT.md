# Feedback Garden 0.2.0 • Production release audit

**Decision — PASS for the tested single-user local workstation.** The owner selected Apache 2.0 for the original Feedback Garden software. This audit covers the local product defined in the blueprint.

## Acceptance evidence

| Blueprint area | Status | Evidence and boundaries |
|---|---|---|
| 0–3 • Scope and architecture | PASS | Offline application, no accounts, external services, real user data or public deployment. NumPy engine independent of React and FastAPI. [Targeted literature review](../research/LITERATURE.md) covers all six cited papers and makes no novelty claim. |
| 4 • Reproducibility | PASS | Keyed streams, canonical config and engine hashes, same-runtime continuation, exact unchanged branch, common arrivals and restart regression. JSON snapshots cover policy, population, catalog and credit state. Floating-point portability across systems is not guaranteed. |
| 5 • Behavior and economy | PASS | Generated ledger cases, exact grace timing, empty catalog, fixed and adjusting effort, entry IDs, nonnegative balances, conservation, exposure counts and fixed ablations. [Accounting rules](ADR-002.md). |
| 6 • Ranking | PASS | Eight policies including the explicitly privileged diagnostic, examined-only learning, stable ties, shared eligibility, zero penalty and exploration baseline, creator cap and infeasible-slot fallback. |
| 7 • Metrics and interventions | PASS | Analytical HHI, Gini, entropy, drift, outside and empty cases. Economic no-op fork, payout change, matched policy switch, timing and shock experiments. [Sensitivity results](../research/sensitivity.json). |
| 8 • GARDEN-BENCH | PASS | Ten release populations, 720 factorial runs, 130 stress cases and a separate 200-tick matched demonstration. Paired uncertainty over seeds, empirical frontier, raw per-seed values and negative results. [Results](../research/RELEASE_RESULTS.md). |
| 9 • Storage and migration | PASS | Fresh, previous and unsupported schemas tested. Corrupt frame and metric rejection, immutable parent and restricted deletion, v1/v2 restore and complete frame verification. All nine original exports equaled their restored equivalents. The release database contained 17 jobs and occupied 20,082,688 bytes at backup. |
| 10 • Service, CLI and worker | PASS | Health, creation, idempotency conflict, pause, resume, cancellation, replay, export, comparison, filtering and local-only request checks. Killed a dedicated subprocess mid-job, verified the live lease prevents an early claim, expired the lease in the test, resumed exactly and compared with uninterrupted state. Low disk space was simulated to verify atomic rollback. |
| 11 • Studio | PASS | Edge exercised demo creation, selection, playback, policy switch, export, reload, pause/resume/cancel, entry/exit ledger and payout branch. No external page requests observed. Verified 390-pixel layout width and inspected [observatory](observatory.png) and [ledger](economy.png) screenshots. SVG shows actual tick evidence. |
| 12 • Packaging and performance | PASS | Built and installed [the wheel](../dist/feedback_garden-0.2.0-py3-none-any.whl) outside the source directory in a clean Python 3.12.12 virtual environment. Checked Python dependencies, bundled JS/CSS loading, health and persisted demo. [Install evidence](install-evidence.json). Headless smoke 0.104 s against 30 s goal. Research fixture 4.265 s and 54,657,024 bytes process peak through that fixture against 2 GB goal. |
| Dependency and trust review | PASS with limitations | [npm](npm-audit.json) and [Python](python-audit.json) scans returned no known findings for scanned packages at audit time. [Dependency license inventory](licenses.json) records metadata. This does not establish future safety or redistribution rights. |
| Software licensing | PASS | Apache-2.0 metadata, project LICENSE and NOTICE, and bundled studio license texts verified in the local wheel. The owner authorized publication of the repository and v0.2.0 release. |

## Commands and results

The following final invocations succeeded with exit code 0. Run commands in the project root. Use fresh paths for backup and benchmark output. The full 0.2 release used Python 3.12.12, Node 22.20.0 and Windows 11.

- `uv sync` updated the 0.2 lock. `uv run ruff check feedback_garden tests frontend/e2e scripts research` passed. `uv run mypy feedback_garden` passed for seven files.
- `uv run pytest -q --tb=short` returned 28 passed in 13.61 s with one Starlette warning about its httpx test transport. Hypothesis covers repeated seeds and ledger combinations.
- `uv run python scripts/contracts.py --check` checked [the OpenAPI document](openapi.json) and TypeScript request models. `npm.cmd run build --prefix frontend` passed tsc and Vite. `uv run python frontend/e2e/check.py` passed on Edge against an ephemeral loopback server.
- `uv build --wheel` and `scripts/check_release.py` verified the licensed rebuild. The [install evidence](install-evidence.json) records its SHA-256, license files, assets and installed versions.
- `npm.cmd audit --prefix frontend --json` and `uvx pip-audit -r docs/runtime-requirements.txt --no-deps --disable-pip --format json -o docs/python-audit.json` checked npm and the exported transitive Python runtime pins. pip-audit warned that hash pins are preferable. uv.lock contains the installation hashes.
- `uv run garden benchmark --split release --output research/release-fixed.json`, `uv run garden benchmark --split release --economy --output research/release-economy.json`, `uv run python research/protocol.py` and `uv run python research/sensitivity.py` produced the recorded scientific evidence.
- `uv run garden run --config fixtures/economy.json --output research/ledger-demo.json` produced run 188a1b9851f8. Six exits, six replacement entries and five surviving original creators at tick 60. Closing balance 1,591 credits. The runtime database also has an economic training sweep.
- `uv run garden backup data/release-02.sqlite`, `uv run garden restore data/release-02.sqlite data/release-restore.sqlite`, `uv run garden restore data/before-economy.sqlite data/legacy-restore-check.sqlite` and `uv run garden verify` passed. The final service returned HTTP 200 at the root and ready status true on 127.0.0.1 port 51483.

## Residual risk and operational guidance

- **Medium for external use.** A local process with the user's privileges can access data. Keep the service on loopback and the SQLite files private. Checksums are integrity checks, not signatures. Do not load arbitrary third-party database files. The capacity guard is logical and the disk-pressure test uses a simulated low-space response. Physical power loss and actual filesystem exhaustion were not induced.
- **Medium for scientific use.** No model calibration, strategic equilibrium proof, real-world validity or novel research claim. The credit switch jointly changes quality and business rules. The seed intervals do not estimate model misspecification. The population is synthetic and all policy comparisons are conditional.
- **Low for local maintenance.** Validated on one Windows laptop. CI is configured but was not run remotely. No independent second-machine, formal accessibility, multi-browser or full-system CPU soak certification. Runtime activity and memory figures apply to the reported processes. The Starlette test-client warning is outstanding.
- **Scope decisions.** SQLite compressed JSON replaces external NPZ and Parquet artifacts. SVG replaces Canvas. Aggregate benchmark results are available in JSON and sensitivity rows in CSV. Full evidence travels by database backup. The distribution omits optional Docker, 3D rendering, ads and external publishing. Frozen or warm-started learning history is documented in the model rules. Optional participation feedback is outside this fixed-arrival design.
- **Rollback.** Stop the service and keep current data. Restore to a fresh filename and set GARDEN_DB before starting. The pre-upgrade database is preserved in data/before-economy.sqlite. Earlier engine revisions remain replayable. Their runs cannot be resumed or forked under a changed engine hash.


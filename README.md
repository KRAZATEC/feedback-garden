<div align="center">

# 🌱 Feedback Garden

**What happens to a recommendation system when the people and creators inside it adapt?**

[![Release](https://img.shields.io/github/v/release/KRAZATEC/feedback-garden?color=55d6ac&label=download)](https://github.com/KRAZATEC/feedback-garden/releases/tag/v0.2.0)
[![Checks](https://github.com/KRAZATEC/feedback-garden/actions/workflows/check.yml/badge.svg)](https://github.com/KRAZATEC/feedback-garden/actions/workflows/check.yml)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-79c4ef)](https://www.python.org/downloads/)
[![License](https://img.shields.io/badge/license-Apache--2.0-f3bb72)](LICENSE)

[**Explore 720 runs offline**](https://github.com/KRAZATEC/feedback-garden/releases/download/v0.2.0/feedback-garden-explorer.html) · [Install](#install) · [Try an experiment](#try-an-experiment) · [Compare results](#compare-results) · [Python and CLI](#headless-use)

[![Observatory showing the recorded paths between consumers, topic clusters and creators](docs/observatory.png)](docs/observatory.png)

</div>

Feedback Garden is a local laboratory for studying recommendation feedback loops. Give two policies the same synthetic population, switch one policy halfway through, then replay the decisions that led to different outcomes.

**Start with the data.** Download the [interactive HTML explorer](https://github.com/KRAZATEC/feedback-garden/releases/download/v0.2.0/feedback-garden-explorer.html) and open it in a browser. Toggle creator credits, choose a population seed and switch between utility, retention and exposure concentration. The file includes the recorded data and runs offline.

## Install

<details open>
<summary><strong>Use the verified wheel · Python 3.12</strong></summary>

With [uv](https://docs.astral.sh/uv/) installed, run this command from a writable folder. The wheel includes the compiled studio.

```sh
uvx --python 3.12 --from https://github.com/KRAZATEC/feedback-garden/releases/download/v0.2.0/feedback_garden-0.2.0-py3-none-any.whl garden serve
```

Open [Feedback Garden on localhost](http://127.0.0.1:51483/) and select **Run demo**. Keep the terminal open. Press Ctrl+C to stop the server.

[Download the wheel](https://github.com/KRAZATEC/feedback-garden/releases/download/v0.2.0/feedback_garden-0.2.0-py3-none-any.whl) · [SHA-256 checksums](https://github.com/KRAZATEC/feedback-garden/releases/download/v0.2.0/SHA256SUMS) · [Release notes](https://github.com/KRAZATEC/feedback-garden/releases/tag/v0.2.0)

</details>

<details>
<summary><strong>Build from source · Windows</strong></summary>

Install Git, uv and Node 22.20. The launcher builds the interface on first use.

```powershell
git clone https://github.com/KRAZATEC/feedback-garden.git
cd feedback-garden
& ".\Start Garden.cmd"
```

For manual setup, run these commands in the checkout.

```powershell
uv sync --frozen
npm.cmd ci --prefix frontend
npm.cmd run build --prefix frontend
uv run garden doctor
uv run garden serve
```

</details>

## Try an experiment

Choose a question to open a walkthrough.

<details>
<summary><strong>Does switching halfway through change the outcome?</strong></summary>

1. In **Policy Workshop**, choose Popularity, seed 42 and 200 ticks. Run the experiment.
2. In **Intervention Lab**, scrub to tick 100. Choose Diversity and create a branch.
3. Compare the teal control with the amber branch. Both inherit the same history through tick 100.
4. Return to the original run, branch at tick zero and choose Diversity again. Compare the last 50 ticks of the early and late switches.

[Inspect the recorded comparisons](research/branches.json) · [Run the protocol](research/protocol.py)

</details>

<details>
<summary><strong>Can the catalog recover after the original creators leave?</strong></summary>

Enable **Creator economy** in New run. Set credits per consumption to 0, replacement interval to 15 and the horizon to 30 ticks. Keep the other defaults. Open **Evolution Timeline** and compare active creators with original creator retention at ticks 14, 15 and 30.

![Ledger with eight active replacements and zero original retention](docs/economy.png)

Branch at tick 15 and raise the payout to 5. Follow income, paid costs and exits in the journal. [Read the accounting rules](docs/ADR-002.md).

</details>

<details>
<summary><strong>Why did a served item earn zero credits?</strong></summary>

In **Ecosystem Observatory**, select a consumer and move between Served, Examined and Consumed. Open **Exposure Atlas** for the recorded session. Each session can consume at most one item. A creator earns the configured payout only when an item is consumed.

The observer shows past clicks and examinations. Switch to Researcher to inspect hidden interests. The privileged oracle uses the current utility matrix.

</details>

<details>
<summary><strong>What happens inside one tick?</strong></summary>

```mermaid
flowchart LR
    A[Active creators] --> B[Publish and expire]
    B --> C[Rank eligible items]
    C --> D[Examine and choose]
    D --> E[Learn from clicks]
    D --> F[Settle credits]
    E --> G[Update preferences and strategy]
    F --> G
    G --> H[Save checkpoint]
    H -->|Next tick| A
```

[Engine](feedback_garden/engine.py) · [Credit ledger](feedback_garden/economy.py) · [Checkpoint storage](feedback_garden/storage.py)

</details>

## Compare results

With reinforcing preferences, adaptive creators and credits enabled, exploration retained more original creators than diversity reranking. Diversity delivered higher modeled utility. These values average 30 ticks across ten matched population seeds under the simulated rules.

| Ranking policy | Utility per offered session | Mean original retention | Creator exposure HHI |
|---|---:|---:|---:|
| Popularity | 0.3281 | 58.33% | 0.3741 |
| Exploration | 0.4465 | 99.33% | 0.1553 |
| Diversity | 0.4899 | 74.67% | 0.2538 |
| Random | 0.2671 | 100% | 0.1335 |
| Affinity | 0.5096 | 82.71% | 0.2410 |
| Privileged oracle | 0.7295 | 94.12% | 0.1884 |

<details>
<summary><strong>How were these values calculated?</strong></summary>

Utility averages consumed-item utility across offered sessions, including zero for outside choices. Retention tracks the fraction of original creators still active at each tick. Higher HHI indicates more concentrated position-weighted creator exposure. Uncertainty intervals use paired differences across independent population seeds.

[Study and intervals](research/RELEASE_RESULTS.md) · [Credits on](research/release-economy.json) · [Credits off](research/release-fixed.json) · [130 sensitivity runs](research/sensitivity.csv) · [Literature](research/LITERATURE.md)

</details>

## Headless use

```powershell
uv run garden demo
uv run garden run --config fixtures/economy.json
uv run garden benchmark --economy --split release --output release-new.json
uv run garden run --config fixtures/research.json --policy popularity
uv run garden fork RUN_ID --tick 100 --policy diversity
uv run garden compare RUN_ID CHILD_ID --output aligned.json
uv run garden replay CHILD_ID --tick 110
uv run garden export CHILD_ID --output branch.json
uv run garden benchmark --split train --output results.json
uv run garden backup garden-copy.sqlite
uv run garden restore garden-copy.sqlite restored.sqlite
uv run garden verify
```

Replace IDs with those printed by the run commands. Outputs require unused filenames. Use one writer at a time for controlled experiments. The browser service automatically picks up queued jobs. For isolated CLI sessions set `$env:GARDEN_DB="data/isolated.sqlite"`. Restore by setting GARDEN_DB to a verified backup copy before starting. Keep local files trusted. Only loopback HTTP is supported. See /openapi.json for the API schema. Mutations require the X-Garden header with value studio. POST /api/v1/experiments creates a job, optionally with ?queue=true. Simulation runs and experiments share one ID. Creation and fork accept Idempotency-Key.

```python
from feedback_garden.engine import RunConfig, simulate
for state, metrics, events in simulate(RunConfig(policy="exploration")):
    print(state["tick"], metrics["ctr"], metrics["baseUtility"])
```

## Checks

```powershell
uv run pytest -q
uv run ruff check feedback_garden tests frontend/e2e scripts research
uv run mypy feedback_garden
uv run python scripts/contracts.py --check
uv run python frontend/e2e/check.py
uv run python research/protocol.py
uv run python research/sensitivity.py
uv build --wheel
uv run python scripts/check_release.py
uv run python scripts/build_explorer.py
```

The browser check needs Edge or an installed Playwright Chromium channel set via GARDEN_BROWSER. The protocol writes the signature comparisons and refreshes research/branches.json. Read [research notes](research/REPORT.md), [architecture](docs/ADR-001.md) and [verification status](docs/IMPLEMENTATION_STATUS.md).

## License

Feedback Garden’s original software is licensed under the [Apache License, Version 2.0](LICENSE). See [NOTICE](NOTICE) and the [third-party license texts](THIRD_PARTY_NOTICES.txt) for the compiled studio. Python dependencies are installed separately under their respective licenses.


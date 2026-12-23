"""Run the bounded signature experiment and persist branch summaries."""

import json
import time
from pathlib import Path

import psutil

from feedback_garden.bench import KEYS, provenance
from feedback_garden.engine import RunConfig, simulate
from feedback_garden.storage import Store, compare

db = Store()
measurements = []
for fixture in ["demo", "research"]:
    c = RunConfig.model_validate_json(Path(f"fixtures/{fixture}.json").read_bytes())
    start = time.perf_counter()
    for _ in simulate(c):
        pass
    measurements.append(
        {
            "fixture": fixture,
            "elapsed": time.perf_counter() - start,
            "peakWorkingSet": getattr(
                psutil.Process().memory_info(), "peak_wset", None
            ),
        }
    )


def run(c, parent=None, tick=0):
    j = db.create(
        c,
        parent,
        tick,
        key="protocol-v2-"
        + provenance()["engine"][:12]
        + str(parent)
        + "-"
        + c.policy
        + "-"
        + str(c.adaptive)
        + "-"
        + str(c.shock)
        + (f"-after-{tick}" if tick else ""),
    )
    if j["status"] == "queued":
        db.work(j["id"])
    assert db.get(j["id"])["status"] == "succeeded"
    return j["id"]


baseline = RunConfig(ticks=200, policy="popularity")
control = run(baseline)
summary = []
for policy, adaptive, shock, tick in [
    ("exploration", True, 0, 0),
    ("diversity", True, 0, 0),
    ("diversity", True, 0, 100),
    ("diversity", False, 0, 100),
    ("popularity", True, 101, 100),
]:
    branch = run(
        baseline.change(policy=policy, adaptive=adaptive, shock=shock), control, tick
    )
    pairs = compare(db, control, branch)

    def delta(r, k):
        return r["treatment"][k] - r["control"][k]

    summary.append(
        {
            "branch": branch,
            "policy": policy,
            "adaptive": adaptive,
            "shock": shock,
            "start": tick,
            "immediate": {k: delta(pairs[0], k) for k in KEYS},
            "final50": {k: sum(delta(r, k) for r in pairs[-50:]) / 50 for k in KEYS},
        }
    )
result = {
    "control": control,
    "config": baseline.model_dump(),
    "runtime": provenance(),
    "measurements": measurements,
    "branches": summary,
}
Path("research/branches.json").write_text(json.dumps(result, indent=2))
print(measurements)
for row in summary:
    print(row["policy"], row["start"], row["final50"]["utility"], row["final50"]["hhi"])

"""Predeclared matched stress cases. Score on the entire initial population."""

import csv
import json
import time
from pathlib import Path

import numpy as np
from scipy.stats import t as student

from feedback_garden.bench import SPLIT, provenance
from feedback_garden.engine import RunConfig, digest, initial, step

cases = {
    "control": {},
    "early": {"policy": "diversity"},
    "late": {"policy": "diversity"},
    "freeze": {"adaptive": False},
    "skew": {"skew": True},
    "slow": {"inertia": 0.95, "rho": 0.02},
    "diffuse": {"concentration": 2.0},
    "choice": {"theta": 2.0},
    "shock": {"shock": 31},
    "effort": {"adjust_effort": True},
    "entry": {"entry_interval": 10},
    "grace": {"grace": 6},
    "exposure": {"policy": "exposure"},
}
start = time.perf_counter()
rows = []
for seed in SPLIT["release"]:
    control = RunConfig(seed=seed, ticks=60, economy=True, policy="popularity")
    for case, changes in cases.items():
        config = control.change(**changes)
        state = initial(config)
        series = []
        for tick in range(1, 61):
            state, m, _ = step(
                control if case == "late" and tick <= 30 else config, state
            )
            series.append(m)
        tail = [m["perUser"] for m in series[-20:]]
        rows.append(
            {
                "case": case,
                "seed": seed,
                "hash": digest(config.model_dump()),
                "immediate": series[30]["perUser"],
                "mean": np.mean(tail),
                "slope": np.polyfit(np.arange(20), tail, 1)[0],
                "retention": series[-1]["retention"],
                "credits": series[-1]["credits"],
                "base": np.mean([m["basePerUser"] for m in series[-20:]]),
                "empty": sum(m["empty"] for m in series),
            }
        )


def values(case, k):
    return np.array([r[k] for r in rows if r["case"] == case])


def interval(x):
    half = student.ppf(0.975, len(x) - 1) * x.std(ddof=1) / np.sqrt(len(x))
    return [x.mean() - half, x.mean(), x.mean() + half]


summary = {
    case: {
        k: interval(values(case, k) - values("control", k))
        for k in ("mean", "retention", "base", "slope", "immediate")
    }
    for case in cases
}
summary["late-minus-early"] = {
    "mean": interval(values("late", "mean") - values("early", "mean"))
}
with Path("research/sensitivity.csv").open("w", newline="") as out:
    writer = csv.DictWriter(out, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
Path("research/sensitivity.json").write_text(
    json.dumps(
        {
            "seconds": time.perf_counter() - start,
            "runtime": provenance(),
            "baseline": control.model_dump(exclude={"seed"}),
            "cases": cases,
            "seeds": SPLIT["release"],
            "lateAfter": 30,
            "summary": summary,
        },
        indent=2,
    )
)
for case, metrics in summary.items():
    print(case, np.round(metrics["mean"], 4))

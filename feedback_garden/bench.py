import platform
import time
from hashlib import sha256
from pathlib import Path

import numpy as np
import psutil

from .engine import RunConfig, digest, simulate

SPLIT = {
    "train": [1, 2, 3, 4, 5],
    "validation": [11, 12, 13, 14, 15],
    "test": [101, 102, 103, 104, 105],
    "release": list(range(201, 211)),
}
KEYS = [
    "utility",
    "baseUtility",
    "diversity",
    "hhi",
    "retention",
    "ctr",
    "drift",
    "perUser",
    "basePerUser",
]


def provenance():
    return {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "platform": platform.platform(),
        "cpu": platform.processor(),
        "ram": psutil.virtual_memory().total,
        "engine": sha256(
            b"".join(
                Path(__file__).with_name(f).read_bytes().replace(b"\r\n", b"\n")
                for f in ("engine.py", "economy.py")
            )
        ).hexdigest(),
        "benchmark": sha256(Path(__file__).read_bytes()).hexdigest(),
        "rng": "PCG64(seed,tick,sha256 stream low 64 LE), fixed entity rows",
        "metricsVersion": 2,
        "window": "tick",
    }


def pareto(rows):
    directions = {"utility": 1, "diversity": 1, "hhi": -1, "retention": 1}
    valid = [
        i for i, x in enumerate(rows) if all(x.get(k) is not None for k in directions)
    ]

    def better(a, b):
        delta = [(rows[a][k] - rows[b][k]) * v for k, v in directions.items()]
        return min(delta) >= 0 and max(delta) > 0

    return [i for i in valid if not any(better(j, i) for j in valid)]


def benchmark(check=lambda: None, split="train", economy=False):
    from scipy.stats import t

    start = time.perf_counter()
    rows = []
    groups = {}
    for seed in SPLIT[split]:
        for behavior in ("fixed", "reinforcement", "satiation"):
            for adaptive in (False, True):
                for policy in (
                    "popularity",
                    "exploration",
                    "diversity",
                    "random",
                    "affinity",
                    "oracle",
                ):
                    check()
                    c = RunConfig(
                        seed=seed,
                        behavior=behavior,
                        adaptive=adaptive,
                        policy=policy,
                        economy=economy,
                    )
                    series = [m for _, m, _ in simulate(c)]
                    key = (
                        f"{behavior} / {'adaptive' if adaptive else 'fixed'} / {policy}"
                    )
                    row = dict(
                        arm=key,
                        finalRetention=series[-1]["retention"],
                        finalCredits=series[-1].get("credits"),
                        empty=sum(m["empty"] for m in series),
                        seed=seed,
                        config=c.model_dump(),
                        hash=digest(c.model_dump()),
                        **{
                            k: float(
                                np.mean([m[k] for m in series if m[k] is not None])
                            )
                            for k in KEYS
                        },
                    )
                    groups.setdefault(key, []).append(row)
                    rows.append(row)
    summary = []
    for key, group in groups.items():
        ref = groups[key.rsplit(" / ", 1)[0] + " / popularity"]
        diffs = {}
        for k in KEYS:
            x = np.array([a[k] - b[k] for a, b in zip(group, ref, strict=True)])
            half = t.ppf(0.975, len(x) - 1) * x.std(ddof=1) / np.sqrt(len(x))
            diffs[k] = [float(x.mean() + i * half) for i in (-1, 0, 1)]
        summary.append(
            dict(
                arm=key,
                paired=diffs,
                **{k: float(np.mean([r[k] for r in group])) for k in KEYS},
            )
        )
    return {
        "summary": summary,
        "frontier": pareto(summary),
        "rows": rows,
        "seconds": time.perf_counter() - start,
        "split": split,
        "economy": economy,
        "seeds": SPLIT,
        "splitHash": digest(SPLIT),
        "runtime": provenance(),
        "rss": psutil.Process().memory_info().rss,
        "peakWorkingSet": getattr(psutil.Process().memory_info(), "peak_wset", None),
    }

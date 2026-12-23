"""Make the offline GitHub release companion from recorded GARDEN-BENCH rows."""

import json
from pathlib import Path

metrics = {
    "utility": "Utility per offered session",
    "baseUtility": "Base-interest utility",
    "retention": "Mean original creator retention",
    "finalRetention": "Final original creator retention",
    "hhi": "Creator exposure HHI",
    "diversity": "Effective topics",
    "ctr": "Click-through rate",
    "drift": "Preference drift",
}
rows = []
for scenario in ("fixed", "economy"):
    evidence = json.loads(Path(f"research/release-{scenario}.json").read_text())
    for record in evidence["rows"]:
        behavior, supply, policy = record["arm"].split(" / ")
        rows.append(
            {
                "scenario": scenario,
                "behavior": behavior,
                "supply": supply,
                "policy": policy,
                "seed": record["seed"],
                **{key: record[key] for key in metrics},
            }
        )

template = Path("docs/explorer-template.html").read_text(encoding="utf8")
payload = json.dumps({"rows": rows, "metrics": metrics}, allow_nan=False).replace(
    "<", r"\u003c"
)
target = Path("dist/feedback-garden-explorer.html")
target.parent.mkdir(exist_ok=True)
target.write_text(template.replace("/*DATA*/", payload), encoding="utf8")
print(target, len(rows))

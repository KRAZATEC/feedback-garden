import argparse
import json
from pathlib import Path

from .bench import benchmark, provenance
from .engine import Policy, RunConfig
from .storage import Store, compare, restore, verify


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "command",
        choices=[
            "init",
            "doctor",
            "serve",
            "run",
            "demo",
            "benchmark",
            "pause",
            "resume",
            "cancel",
            "replay",
            "fork",
            "compare",
            "export",
            "backup",
            "verify",
            "restore",
        ],
    )
    parser.add_argument("id", nargs="?")
    parser.add_argument("other", nargs="?")
    parser.add_argument("--config", type=Path)
    parser.add_argument(
        "--economy",
        action="store_true",
        help="Enable the synthetic creator credit model",
    )
    parser.add_argument("--tick", type=int)
    parser.add_argument("--policy", choices=Policy.__args__)
    parser.add_argument(
        "--split", choices=["train", "validation", "test", "release"], default="train"
    )
    parser.add_argument("--output", type=Path)
    a = parser.parse_args()
    if a.command == "restore":
        if not a.id or not a.other:
            parser.error("Specify source and new destination")
        return restore(a.id, a.other)
    db = Store()
    cmd = a.command
    if cmd == "serve":
        import uvicorn

        from .api import create_app

        return uvicorn.run(create_app(db), host="127.0.0.1", port=51483)
    if cmd == "verify":
        with db.db() as d:
            verify(d)
        result = {"verified": True, "jobs": len(db.all())}
    elif cmd in ("init", "doctor"):
        result = {
            "database": str(db.path),
            "jobs": len(db.all()),
            "runtime": provenance(),
        }
    elif cmd == "benchmark":
        result = benchmark(split=a.split, economy=a.economy)
    elif cmd == "compare":
        result = compare(db, a.id, a.other)
    elif cmd == "backup":
        return db.backup(a.id)
    elif cmd == "replay":
        result = db.frame(a.id, a.tick)
    elif cmd == "export":
        result = db.export(a.id)
    elif cmd in ("pause", "cancel"):
        result = db.action(a.id, cmd)
    else:
        if cmd == "resume":
            job = db.action(a.id, cmd)
        else:
            c = (
                RunConfig.model_validate_json(a.config.read_bytes())
                if a.config
                else RunConfig()
            )
            if cmd == "fork":
                if a.tick is None:
                    parser.error("Specify --tick")
                c = RunConfig.model_validate_json(json.dumps(db.get(a.id)["config"]))
            if a.economy:
                c = c.change(economy=True)
            if a.policy:
                c = c.change(policy=a.policy)
            job = db.create(
                c, a.id if cmd == "fork" else None, a.tick if cmd == "fork" else 0
            )
        db.work(job["id"])
        result = db.get(job["id"])
        if result["status"] == "failed":
            raise SystemExit(result["error"])
        if result["status"] == "succeeded":
            result["last"] = db.metrics(job["id"])[-1]
    if a.output:
        with a.output.open("x") as f:
            json.dump(result, f, indent=2)
    else:
        print(json.dumps(result, indent=2))

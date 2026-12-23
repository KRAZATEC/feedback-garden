import json
import os
import shutil
import sqlite3
import time
import uuid
import zlib
from contextlib import closing, contextmanager
from hashlib import sha256
from pathlib import Path

from .bench import benchmark, provenance
from .engine import RunConfig, digest, encode, initial, step


class Conflict(Exception):
    pass


class Missing(Exception):
    pass


def unpack(blob, checksum):
    if sha256(blob).hexdigest() != checksum:
        raise ValueError("Checkpoint checksum mismatch")
    stream = zlib.decompressobj()
    raw = stream.decompress(blob, 8_000_000)
    if not stream.eof or stream.unused_data:
        raise ValueError("Invalid or oversized record")
    return json.loads(raw)


class Store:
    def __init__(self, path=None):
        self.path = Path(path or os.getenv("GARDEN_DB", "data/garden.sqlite"))
        if any(
            p.is_symlink() or p.is_junction() for p in (self.path, *self.path.parents)
        ):
            raise ValueError("Linked database path")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.db() as d:
            if d.execute("pragma user_version").fetchone()[0] > 2:
                raise Conflict("Unsupported database version")
            d.execute("pragma journal_mode=WAL")
            d.executescript("""
            CREATE TABLE IF NOT EXISTS jobs(
              id TEXT PRIMARY KEY,kind TEXT,config TEXT,hash TEXT,parent TEXT REFERENCES jobs(id),
              start INTEGER,tick INTEGER,status TEXT,error TEXT,key TEXT UNIQUE,fingerprint TEXT,
              runtime TEXT,created REAL,lease REAL DEFAULT 0,owner TEXT);
            CREATE TABLE IF NOT EXISTS frames(
              job TEXT REFERENCES jobs(id) ON DELETE CASCADE,tick INTEGER,metrics TEXT,
              blob BLOB,checksum TEXT, PRIMARY KEY(job,tick));
            """)
            d.execute("begin immediate")
            if d.execute("pragma user_version").fetchone()[0] < 2:
                d.execute("alter table frames add column metric_hash text")
                for r in d.execute("select rowid,metrics from frames"):
                    d.execute(
                        "update frames set metric_hash=? where rowid=?",
                        (sha256(r[1]).hexdigest(), r[0]),
                    )
                d.execute("pragma user_version=2")

    @contextmanager
    def db(self, write=False):
        with closing(sqlite3.connect(self.path, timeout=10)) as d, d:
            d.row_factory = sqlite3.Row
            d.execute("pragma foreign_keys=ON")
            if write:
                d.execute("begin immediate")
            yield d

    def info(self, row):
        if row is None:
            raise Missing("Unknown run")
        out = dict(row)
        for k in ("owner", "key", "fingerprint", "lease"):
            out.pop(k)
        for k in ("runtime", "config"):
            out[k] = json.loads(out[k])
        return out

    def get(self, id):
        with self.db() as d:
            return self.info(
                d.execute("select * from jobs where id=?", (id,)).fetchone()
            )

    def all(self):
        with self.db() as d:
            return [
                self.info(r)
                for r in d.execute("select * from jobs order by created desc")
            ]

    def save(self, d, id, t, metrics, data):
        blob = zlib.compress(encode(data), 2)
        met = encode(metrics)
        size = (
            d.execute("pragma page_count").fetchone()[0]
            - d.execute("pragma freelist_count").fetchone()[0]
        ) * d.execute("pragma page_size").fetchone()[0]
        if (
            size + len(blob) + len(met) > 2_000_000_000
            or shutil.disk_usage(self.path.parent).free < 64_000_000
        ):
            raise Conflict("Local database limit reached")
        d.execute(
            "insert into frames values(?,?,?,?,?,?)",
            (id, t, met, blob, sha256(blob).hexdigest(), sha256(met).hexdigest()),
        )

    def frame(self, id, t=None):
        if t is None:
            t = self.get(id)["tick"]
        with self.db() as d:
            row = d.execute(
                "select blob,checksum from frames where job=? and tick=?", (id, t)
            ).fetchone()
            if not row:
                raise Missing("No stored evidence at this tick")
            return unpack(*row)

    def metrics(self, id):
        self.get(id)
        with self.db() as d:
            return [
                read_metric(*r)
                for r in d.execute(
                    "select metrics,metric_hash from frames join jobs on jobs.id=frames.job where frames.job=? and frames.tick>jobs.start and jobs.kind='simulation' order by frames.tick",
                    (id,),
                )
            ]

    def create(
        self,
        c: RunConfig,
        parent=None,
        start=0,
        key=None,
        kind="simulation",
        queue=True,
    ):
        id = uuid.uuid4().hex[:12]
        cfg = c.model_dump()
        fp = digest([cfg, parent, start, kind, queue])
        with self.db(True) as d:
            old = d.execute("select * from jobs where key=?", (key,)).fetchone()
            if old:
                if old["fingerprint"] != fp:
                    raise Conflict("Key reused with different input")
                return self.info(old)
            if (
                d.execute(
                    "select count(*) from jobs where status in ('queued','running')"
                ).fetchone()[0]
                >= 8
                or d.execute("select count(*) from jobs").fetchone()[0] >= 200
            ):
                raise Conflict("Queue or storage limit reached")
            if start >= c.ticks:
                raise Conflict("Select a checkpoint before the last tick")
            runtime = provenance()
            if parent:
                source_job = self.get(parent)
                if source_job["runtime"]["engine"] != runtime["engine"]:
                    raise Conflict("Engine revision changed")
                if source_job["kind"] != "simulation" or start < source_job["start"]:
                    raise Conflict("Invalid checkpoint")
                mutable = {
                    "payout",
                    "fixed_cost",
                    "entry_interval",
                    "creator_cap",
                    "policy",
                    "behavior",
                    "adaptive",
                    "epsilon",
                    "bonus",
                    "penalty",
                    "shock",
                }
                if any(
                    v != source_job["config"][k]
                    for k, v in c.model_dump(mode="json").items()
                    if k not in mutable
                ):
                    raise Conflict("Fork changed fixed population or schedule")
            elif start != 0:
                raise Conflict("A root run must start at tick zero")
            d.execute(
                "insert into jobs values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    id,
                    kind,
                    encode(cfg),
                    digest(cfg),
                    parent,
                    start,
                    start,
                    "queued" if queue else "created",
                    None,
                    key,
                    fp,
                    encode(runtime),
                    time.time(),
                    0,
                    None,
                ),
            )
            if kind == "simulation":
                source = (
                    self.frame(parent, start)
                    if parent
                    else {"state": initial(c), "events": []}
                )
                self.save(d, id, start, None, source)
        return self.get(id)

    def action(self, id, action):
        allowed = {
            "start": ["created"],
            "resume": ["paused"],
            "pause": ["queued", "running"],
            "cancel": ["created", "queued", "running", "paused"],
        }
        with self.db(True) as d:
            job = self.info(
                d.execute("select * from jobs where id=?", (id,)).fetchone()
            )
            if job["status"] not in allowed[action]:
                raise Conflict("Invalid transition")
            if action == "pause" and job["kind"] == "benchmark":
                raise Conflict("Benchmark supports cancellation only")
            status = {"pause": "paused", "cancel": "cancelled"}.get(action, "queued")
            if (
                status == "queued"
                and d.execute(
                    "select count(*) from jobs where status in ('queued','running')"
                ).fetchone()[0]
                >= 8
            ):
                raise Conflict("Queue full")
            d.execute(
                "update jobs set status=?,owner=null,lease=0 where id=?", (status, id)
            )
        return self.get(id)

    def work(self, id=None, stop=lambda: False):
        token = uuid.uuid4().hex
        with self.db(True) as d:
            row = d.execute(
                "select * from jobs where (status='queued' or (status='running' and lease<?)) and (? is null or id=?) order by created limit 1",
                (time.time(), id, id),
            ).fetchone()
            if not row:
                return False
            job = self.info(row)
            id = job["id"]
            d.execute(
                "update jobs set status='running',owner=?,lease=? where id=?",
                (token, time.time() + 15, id),
            )

        def check():
            with self.db(True) as d:
                if not d.execute(
                    "update jobs set lease=? where id=? and owner=?",
                    (time.time() + 15, id, token),
                ).rowcount:
                    raise Conflict("Interrupted")

        try:
            c = RunConfig.model_validate_json(row["config"])
            if (
                digest(c.model_dump()) != job["hash"]
                or job["runtime"]["engine"] != provenance()["engine"]
            ):
                raise ValueError("Config or engine revision mismatch")
            bench = job["kind"] == "benchmark"
            if not bench:
                state = self.frame(id)["state"]
            end = 1 if bench else c.ticks
            for tick in range(job["tick"] + 1, end + 1):
                if stop():
                    with self.db(True) as d:
                        d.execute(
                            "update jobs set status='queued',owner=null where owner=?",
                            (token,),
                        )
                    return True
                if bench:
                    data = benchmark(check, economy=c.economy)
                    metrics = None
                else:
                    state, metrics, events = step(c, state)
                    data = {
                        "state": state,
                        "events": events,
                        "decision": {
                            "policy": c.policy,
                            "version": 2,
                            "configHash": job["hash"],
                            "candidates": metrics["candidates"],
                            "information": "privileged"
                            if c.policy == "oracle"
                            else "observed",
                        },
                    }
                with self.db(True) as d:
                    if not d.execute(
                        "update jobs set tick=?,status=?,lease=? where owner=?",
                        (
                            tick,
                            "succeeded" if tick == end else "running",
                            time.time() + 15,
                            token,
                        ),
                    ).rowcount:
                        return True
                    self.save(d, id, tick, metrics, data)
        except Exception as exc:
            with self.db(True) as d:
                d.execute(
                    "update jobs set status='failed',error=? where owner=?",
                    (str(exc)[:200], token),
                )
        return True

    def delete(self, id):
        with self.db(True) as d:
            if d.execute(
                "select 1 from jobs where parent=? or (id=? and status in ('running','queued'))",
                (id, id),
            ).fetchone():
                raise Conflict("Cancel active job or remove branches first")
            if not d.execute("delete from jobs where id=?", (id,)).rowcount:
                raise Missing("Unknown run")

    def export(self, id):
        job = self.get(id)
        if job["kind"] == "benchmark":
            return self.frame(id)
        return {
            "manifest": job,
            "metrics": [m for m in self.metrics(id) if m["tick"] <= job["tick"]],
            "checkpoint": self.frame(id, job["tick"]),
        }

    def backup(self, path):
        if any(
            p.is_symlink() or p.is_junction() for p in (Path(path), *Path(path).parents)
        ):
            raise ValueError("Linked backup path")
        with Path(path).open("xb"):
            pass
        with self.db() as src, closing(sqlite3.connect(path)) as target:
            src.backup(target)
            if target.execute("pragma integrity_check").fetchone()[0] != "ok":
                raise ValueError("Corrupt backup")
            verify(target)


def read_metric(raw, checksum):
    if sha256(raw).hexdigest() != checksum:
        raise ValueError("Metric checksum mismatch")
    return json.loads(raw)


def verify(d):
    schema = d.execute("pragma user_version").fetchone()[0]
    if schema not in (1, 2):
        raise ValueError("Unsupported schema")
    if (
        d.execute("pragma integrity_check").fetchone()[0] != "ok"
        or d.execute("pragma foreign_key_check").fetchone()
    ):
        raise ValueError("Database integrity failure")
    for cfg, checksum in d.execute("select config,hash from jobs"):
        if digest(json.loads(cfg)) != checksum:
            raise ValueError("Config checksum mismatch")
    for job, start, tick, kind, status in d.execute(
        "select id,start,tick,kind,status from jobs"
    ):
        expected = (
            tick - start + 1 if kind == "simulation" else int(status == "succeeded")
        )
        frames = d.execute(
            (
                "select tick,blob,checksum,metrics,metric_hash from frames where job=? order by tick"
                if schema == 2
                else "select tick,blob,checksum,metrics,null from frames where job=? order by tick"
            ),
            (job,),
        )
        count = 0
        for t, blob, checksum, raw, mh in frames:
            f = unpack(blob, checksum)
            m = read_metric(raw, mh) if schema == 2 else json.loads(raw)
            if kind == "simulation" and (
                t != start + count
                or f["state"]["tick"] != t
                or (count and (not m or m["tick"] != t))
            ):
                raise ValueError("Inconsistent tick")
            count += 1
        if count != expected:
            raise ValueError("Missing frames")


def restore(source, destination):
    src = Path(source)
    if not src.is_file() or any(
        p.is_symlink() or p.is_junction() for p in (src, *src.parents)
    ):
        raise ValueError("Invalid backup source")
    with closing(sqlite3.connect(src.resolve().as_uri() + "?mode=ro", uri=True)) as d:
        verify(d)
        target = Path(destination)
        if any(p.is_symlink() or p.is_junction() for p in (target, *target.parents)):
            raise ValueError("Linked restore path")
        with target.open("xb"):
            pass
        with closing(sqlite3.connect(target)) as restored:
            d.backup(restored)
            verify(restored)


def compare(store, a, b):
    first, second = store.get(a), store.get(b)
    if (
        first["kind"] != "simulation"
        or second["kind"] != "simulation"
        or first["runtime"]["engine"] != second["runtime"]["engine"]
        or any(
            first["config"][k] != second["config"][k]
            for k in (
                "seed",
                "users",
                "creators",
                "topics",
                "ticks",
                "weights",
                "arrival",
                "concentration",
                "skew",
            )
        )
    ):
        raise Conflict("Mismatched population, budget or engine")
    left = {m["tick"]: m for m in store.metrics(a)}
    return [
        {"tick": m["tick"], "control": left[m["tick"]], "treatment": m}
        for m in store.metrics(b)
        if m["tick"] in left
    ]

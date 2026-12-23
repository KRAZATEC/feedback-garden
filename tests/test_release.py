import subprocess
import sys
import time
from unittest.mock import patch

import numpy as np
import pytest
from fastapi.testclient import TestClient
from hypothesis import given, settings
from hypothesis import strategies as st

from feedback_garden.api import create_app
from feedback_garden.engine import RunConfig, simulate
from feedback_garden.storage import Conflict, Store, restore, verify


@settings(max_examples=12, deadline=None)
@given(payout=st.integers(0, 10), effort=st.integers(0, 100), seed=st.integers(0, 999))
def test_ledger(payout, effort, seed):
    c = RunConfig(
        economy=True,
        capital=5,
        payout=payout,
        effort=effort,
        adjust_effort=True,
        entry_interval=4,
        grace=1,
        ticks=12,
        seed=seed,
    )
    retired = set()
    previous = 1.0
    for s, m, _events in simulate(c):
        a = s["accounts"]
        assert (
            m["credits"]
            == m["earned"] + m["injected"] - m["spent"]
            == sum(a["balance"])
        )
        assert m["tickIncome"] == payout * m["consumed"]
        assert m["injected"] == (c.creators + m["entries"]) * c.capital
        assert 0 <= m["retention"] <= previous
        previous = m["retention"]
        assert m["activeCreators"] == c.creators + m["entries"] - m["exits"]
        assert m["empty"] + m["sessions"] + m["inactive"] == c.users
        assert min(a["balance"]) >= 0 and all(0 <= v <= 100 for v in a["effort"])
        for item in s["catalog"]:
            assert item[3] >= a["born"][int(item[1])]
            assert 0 <= item[4] <= 1
        for row in a["journal"]:
            assert row["creator"] not in retired
            assert row["opening"] + row["income"] == row["paid"] + row["closing"]
            assert (
                row["fixed"] + row["publication"] + row["effortCost"]
                == row["paid"] + row["unpaid"]
            )
            if row["exit"]:
                retired.add(row["creator"])


def test_grace_extinction_reentry():
    c = RunConfig(
        ticks=5,
        payout=0,
        capital=1,
        grace=2,
        entry_interval=4,
        economy=True,
        arrival=1.0,
    )
    seq = list(simulate(c))
    assert [m["retention"] for _, m, _ in seq] == [1, 0, 0, 0, 0]
    assert [m["activeCreators"] for _, m, _ in seq] == [8, 0, 0, 8, 0]
    s, m, ev = seq[2]
    assert not s["catalog"] and m["sessions"] == 0 and m["empty"] == 40
    assert m["coverage"] is None and m["utility"] is None and m["perUser"] == 0
    assert all(e["outcome"] == "empty" and not e["items"] for e in ev)
    assert seq[3][1]["entries"] == 8 and seq[3][1]["injected"] == 16
    assert np.sum(seq[3][0]["published"]) == 8


def test_effort_and_cap():
    c = RunConfig(ticks=4, creators=1, creator_cap=1, economy=True, effort=0)
    low = list(simulate(c))
    high = list(simulate(c.change(effort=100)))
    assert high[0][0]["catalog"][0][4] == pytest.approx(
        low[0][0]["catalog"][0][4] + 0.5
    )
    assert high[0][1]["tickCost"] - low[0][1]["tickCost"] == c.effort_cost
    assert low[-1][1]["capFallbacks"] == low[-1][1]["sessions"] * 2
    assert all(len(set(e["items"])) == 3 for e in low[-1][2])
    feasible = list(simulate(c.change(creators=4)))[-1]
    assert feasible[1]["capFallbacks"] == 0


def test_fork_ledger(tmp_path):
    db = Store(tmp_path / "lab")
    c = RunConfig(
        ticks=20, entry_interval=5, economy=True, capital=1, adjust_effort=True
    )
    root = db.create(c)["id"]
    db.work(root)
    fork = db.create(c, root, 8)["id"]
    db.work(fork)
    assert db.frame(root) == db.frame(fork)
    change = db.create(c.change(payout=0), root, 8)["id"]
    db.work(change)
    assert db.frame(root, 8) == db.frame(change, 8)
    assert db.metrics(change)[0]["tickIncome"] == 0
    with pytest.raises(Conflict):
        db.create(c.change(seed=99), root, 8)
    db.backup(tmp_path / "snapshot")
    restore(tmp_path / "snapshot", tmp_path / "restored")
    assert Store(tmp_path / "restored").frame(root) == db.frame(root)
    with pytest.raises(FileExistsError):
        restore(tmp_path / "snapshot", tmp_path / "restored")
    with db.db(True) as d:
        d.execute("update frames set metrics=? where tick=2", (b"{}",))
    with pytest.raises(ValueError):
        db.metrics(root)


def test_v1_migration(tmp_path):
    path = tmp_path / "lab"
    db = Store(path)
    job = db.create(RunConfig(ticks=1))["id"]
    db.work()
    expected = db.export(job)
    with db.db(True) as d:
        d.execute("alter table frames drop column metric_hash")
        d.execute("pragma user_version=1")
    restore(path, tmp_path / "legacy-restored")
    assert Store(tmp_path / "legacy-restored").export(job) == expected
    assert Store(path).export(job) == expected
    with db.db() as d:
        verify(d)
    with db.db(True) as d:
        d.execute("pragma user_version=99")
    with pytest.raises(Conflict):
        Store(path)


def test_real_worker_crash(tmp_path):
    path = tmp_path / "lab"
    db = Store(path)
    c = RunConfig(economy=True, users=100, ticks=100, entry_interval=10)
    job = db.create(c)["id"]
    proc = subprocess.Popen(
        [
            sys.executable,
            "-c",
            "from feedback_garden.storage import Store;import sys; Store(sys.argv[1]).work()",
            str(path),
        ]
    )
    try:
        until = time.monotonic() + 20
        while db.get(job)["tick"] < 2 and time.monotonic() < until:
            time.sleep(0.01)
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.wait(timeout=10)
    db = Store(path)
    assert 0 < db.get(job)["tick"] < c.ticks
    assert not db.work()
    with db.db(True) as d:
        d.execute("update jobs set lease=0")
    assert db.work()
    assert db.get(job)["status"] == "succeeded"
    assert db.frame(job)["state"] == list(simulate(c))[-1][0]
    assert len(db.metrics(job)) == 100


def test_limits_and_atomic_failure(tmp_path):
    db = Store(tmp_path / "lab")
    for _ in range(8):
        db.create(RunConfig(ticks=1))
    with pytest.raises(Conflict):
        db.create(RunConfig())
    with patch("feedback_garden.storage.shutil.disk_usage") as disk:
        disk.return_value.free = 1
        db.work()
    failed = next(j for j in db.all() if j["status"] == "failed")
    assert failed["tick"] == 0 and not db.metrics(failed["id"])
    with TestClient(create_app(db, False), base_url="http://localhost") as client:
        assert (
            client.get("/healthz", headers={"Host": "example.org"}).status_code == 403
        )
        assert (
            client.post(
                "/api/v1/experiments",
                content=b" " * 17000,
                headers={"x-garden": "studio"},
            ).status_code
            == 413
        )
        assert client.get("/api/v1/artifacts/%2e%2e%2fsecrets").status_code == 404
        assert client.get("/api/v1/artifacts/unknown").status_code == 404
        assert (
            client.get("/openapi.json").json()["components"]["schemas"]["RunConfig"][
                "properties"
            ]["economy"]["default"]
            is False
        )

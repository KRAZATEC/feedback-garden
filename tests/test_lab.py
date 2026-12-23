import json

import numpy as np
import pytest
from fastapi.testclient import TestClient
from hypothesis import given, settings
from hypothesis import strategies as st

from feedback_garden.api import create_app
from feedback_garden.bench import pareto
from feedback_garden.engine import (
    RunConfig,
    adapt,
    digest,
    drift,
    entropy,
    gini,
    hhi,
    initial,
    rank,
    rng,
    simulate,
    softmax,
    step,
)
from feedback_garden.storage import Conflict, Store, compare


@pytest.mark.parametrize(
    "bad",
    [
        {"users": 301},
        {"weights": [0.1, 1]},
        {"seed": -1},
        {"users": True},
        {"rho": 0.9, "eta": 0.2},
        {"unknown": "x"},
        {"users": 300, "ticks": 500, "weights": [1] * 5},
    ],
)
def test_caps(bad):
    with pytest.raises(ValueError):
        RunConfig(**bad)


def test_math():
    assert hhi([1, 1, 1, 1]) == 0.25 and hhi([0, 9]) == 1
    assert gini([1, 1]) == 0 and gini([0, 1]) == 0.5
    assert entropy([1, 0]) == 0 and hhi([0]) is None and gini([0]) is None
    assert drift(np.eye(2), np.eye(2)[::-1]).tolist() == [1, 1]
    assert np.allclose(softmax(np.array([[999.0, 999.0]])), 0.5)
    a = {"utility": 1, "hhi": 0.5, "diversity": 2, "retention": 1}
    assert pareto([a, {**a, "utility": 0}, {**a, "utility": 0.9, "hhi": 0.25}]) == [
        0,
        2,
    ]


def test_streams():
    c = RunConfig()
    assert rng(c, 1, "a").random() == rng(c, 1, "a").random() != rng(c, 1, "b").random()
    assert digest(c.model_dump()) == digest(json.loads(c.model_dump_json()))


@pytest.mark.parametrize(
    "policy",
    [
        "diversity",
        "exposure",
        "random",
        "affinity",
        "learned",
        "exploration",
        "popularity",
        "oracle",
    ],
)
@settings(max_examples=4, deadline=None)
@given(seed=st.integers(0, 1000))
def test_world(policy, seed):
    c = RunConfig(policy=policy, seed=seed, ticks=5, capacity=11, lifetime=2)
    a = list(simulate(c))
    assert a == list(simulate(c))
    for s, m, events in a:
        assert np.allclose(np.sum(s["preferences"], axis=1), 1)
        assert np.allclose(np.sum(s["strategy"], axis=1), 1)
        assert len(s["catalog"]) <= 11
        assert all(i[3] > m["tick"] - 2 for i in s["catalog"])
        assert m["consumed"] <= m["examined"] <= m["served"] == len(events) * 3
        assert sum(m["creatorExposure"]) == pytest.approx(m["weighted"])
        assert sum(m["demand"]) == m["consumed"]
        for e in events:
            assert len(set(e["items"])) == 3
            assert set(e["items"]) <= {i[0] for i in s["catalog"]}
            assert e["choice"] == -1 or e["examined"][e["choice"]]
            assert 0 <= e["utility"] <= 1


def test_ablation():
    c = RunConfig(adaptive=False, rho=0.0, eta=0.0, arrival=1.0, weights=(1.0, 0.0))
    s = initial(c)
    x, m, events = step(c, s)
    assert x["strategy"] == s["strategy"] and x["preferences"] == s["base"]
    assert all(e["examined"] == [True, False] for e in events)
    assert np.sum(x["seen"]) == m["examined"] and np.sum(x["hits"]) == m["consumed"]
    for k in ["ctr", "utility", "gini", "diversity"]:
        assert step(c.change(arrival=0.0), s)[1][k] is None
    z = step(c.change(weights=(0.0,)), s)[1]
    assert z["utility"] == 0 and z["perClick"] is None
    p = np.array([[0.5, 0.5]])
    for variant, target in [("reinforcement", 0.75), ("satiation", 2 / 3)]:
        q = adapt(
            c.change(topics=2, behavior=variant, rho=0.5),
            p,
            p,
            np.array([0 if variant == "reinforcement" else 1]),
            np.array([True]),
        )
        assert q[0, 0] == pytest.approx(target)


def test_information():
    c = RunConfig(policy="learned", ticks=3)
    s = initial(c)
    a = step(c, s)
    s["preferences"] = np.roll(s["preferences"], 1, axis=1).tolist()
    b = step(c, s)
    assert (
        [e["items"] for e in a[2]]
        == [e["items"] for e in b[2]]
        == [[0, 1, 2]] * len(a[2])
    )
    assert list(simulate(c)) == list(
        simulate(c.change(policy="diversity", penalty=0.0))
    )
    assert list(simulate(c)) == list(
        simulate(c.change(policy="exploration", epsilon=0.0))
    )
    assert "preferences" not in rank.__code__.co_varnames
    assert [[e["user"] for e in ev] for _, _, ev in simulate(c)] == [
        [e["user"] for e in ev] for _, _, ev in simulate(c.change(policy="oracle"))
    ]


def test_storage(tmp_path):
    path = tmp_path / "db"
    db = Store(path)
    c = RunConfig(ticks=8)
    id = db.create(c)["id"]
    db.work(id, lambda: db.get(id)["tick"] == 3)
    assert db.get(id)["tick"] == 3
    db.action(id, "pause")
    db.action(id, "resume")
    with db.db(True) as d:
        d.execute("update jobs set status='running',lease=1")
    db = Store(path)
    db.work()
    original = db.frame(id)
    assert original["state"] == list(simulate(c))[-1][0]
    child = db.create(c, id, 3)["id"]
    db.work(child)
    assert db.frame(child) == original and len(compare(db, id, child)) == 5
    with pytest.raises(Conflict):
        db.delete(id)
    backup = tmp_path / "backup"
    db.backup(backup)
    assert Store(backup).frame(id) == original
    with db.db(True) as d:
        d.execute("update frames set checksum='bad'")
    with pytest.raises(ValueError):
        db.frame(id)


def test_service(tmp_path):
    db = Store(tmp_path / "lab")
    with TestClient(create_app(db, False), base_url="http://127.0.0.1") as client:
        assert client.get("/healthz").json()["ok"]
        url = "/api/v1/experiments"
        assert client.post(url, json={}).status_code == 403
        client.headers["x-garden"] = "studio"
        assert (
            client.post(
                url, json={}, headers={"Origin": "https://example.org"}
            ).status_code
            == 403
        )
        assert client.post(url, json={"users": 999}).status_code == 422
        data = {"weights": [1, 0.7, 0.4]}
        h = {"Idempotency-Key": "a"}
        j = client.post(url, json=data, headers=h).json()
        assert client.post(url, json=data, headers=h).json() == j
        assert (
            client.post(url, json={}, headers={**h, "Idempotency-Key": "b"}).status_code
            == 201
        )
        assert client.post(url, json={"ticks": 1}, headers=h).status_code == 409
        path = "/api/v1/runs/" + j["id"] + "/"
        for action in ["start", "pause", "resume"]:
            assert client.post(path + action).status_code == 202
        db.work()
        assert len(client.get(path + "metrics").json()) == 30
        assert client.get(path + "snapshot?tick=31").status_code == 404
        assert client.get(path + "network?tick=1").json()
        assert client.get("/api/v1/artifacts/" + j["id"]).status_code == 200
        changes = {
            k: j["config"][k]
            for k in ["adaptive", "behavior", "epsilon", "penalty", "bonus"]
        }
        branch = client.post(
            path + "fork", json=dict(tick=9, policy="random", **changes)
        ).json()
        db.work()
        assert (
            len(
                client.post(
                    "/api/v1/comparisons",
                    json={"control": j["id"], "treatment": branch["id"]},
                ).json()
            )
            == 21
        )
        cancel = db.create(RunConfig())["id"]
        db.action(cancel, "cancel")
        assert not db.work(cancel)

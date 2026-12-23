"""One pure transition per tick. Random arrays always include inactive rows."""

import json
from hashlib import sha256
from typing import Annotated, Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .economy import begin, open_accounts, settle

Rate = Annotated[float, Field(ge=0, le=1)]
Policy = Literal[
    "random",
    "popularity",
    "affinity",
    "learned",
    "exploration",
    "diversity",
    "exposure",
    "oracle",
]
Behavior = Literal["fixed", "reinforcement", "satiation"]
Credit = Annotated[int, Field(ge=0, le=1000000)]


class RunConfig(BaseModel):
    model_config = ConfigDict(
        strict=True, extra="forbid", frozen=True, allow_inf_nan=False
    )
    version: Literal[1] = 1
    seed: int = Field(42, ge=0, le=2147483647)
    users: int = Field(40, ge=1, le=300)
    creators: int = Field(8, ge=1, le=30)
    topics: int = Field(4, ge=2, le=12)
    ticks: int = Field(30, ge=1, le=500)
    lifetime: int = Field(10, ge=1, le=50)
    capacity: int = Field(1500, ge=1, le=1500)
    weights: tuple[Rate, ...] = Field(
        (1.0, 0.7, 0.4), min_length=1, max_length=8, strict=False
    )
    policy: Policy = "diversity"
    behavior: Behavior = "reinforcement"
    adaptive: bool = True
    skew: bool = False
    rho: Rate = 0.08
    eta: Rate = 0.02
    inertia: Rate = 0.75
    epsilon: Rate = 0.2
    penalty: Rate = 0.35
    bonus: Rate = 0.5
    arrival: Rate = 0.9
    theta: float = Field(4.0, ge=0, le=12)
    outside: float = Field(2.0, ge=-10, le=12)
    concentration: float = Field(10.0, ge=1, le=100)
    shock: int = Field(0, ge=0, le=500)
    economy: bool = False
    capital: Credit = 40
    fixed_cost: Credit = 2
    publish_cost: Credit = 2
    payout: Credit = 2
    grace: int = Field(3, ge=1, le=100)
    effort: int = Field(50, ge=0, le=100)
    effort_cost: Credit = 4
    adjust_effort: bool = False
    entry_interval: int = Field(0, ge=0, le=500)
    creator_cap: int = Field(0, ge=0, le=8)

    @model_validator(mode="after")
    def validate_design(self):
        if (
            self.rho + self.eta > 1
            or tuple(sorted(self.weights, reverse=True)) != self.weights
        ):
            raise ValueError("Require rho + eta ≤ 1 and descending position weights")
        if (
            self.shock > self.ticks
            or self.users * self.ticks * len(self.weights) > 600000
        ):
            raise ValueError("Shock beyond horizon or over 600,000 slots")
        return self

    def change(self, **updates):
        return RunConfig.model_validate({**self.model_dump(), **updates})


def encode(x):
    return json.dumps(
        x, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def digest(x):
    return sha256(encode(x)).hexdigest()


def rng(c, t, name):
    key = int.from_bytes(sha256(name.encode()).digest()[:8], "little")
    return np.random.default_rng([c.seed, t, key])


def norm(a):
    return a / a.sum(axis=-1, keepdims=True)


def softmax(z):
    return norm(np.exp(z - z.max(axis=-1, keepdims=True)))


def initial(c: RunConfig):
    u, m, n = c.users, c.creators, c.topics
    eye = np.eye(n)
    cohort = np.arange(u) % n
    center = 0.65 * eye[cohort] + 0.35 / n
    base = norm(rng(c, 0, "population").gamma(center * c.concentration))
    strategy = 0.8 * eye[np.zeros(m, int) if c.skew else np.arange(m) % n] + 0.2 / n
    return {
        "tick": 0,
        "cohort": cohort.tolist(),
        "base": base.tolist(),
        "preferences": base.tolist(),
        "strategy": strategy.tolist(),
        "reward": np.zeros((m, n)).tolist(),
        "published": np.zeros((m, n), int).tolist(),
        "seen": np.zeros((u, n), int).tolist(),
        "hits": np.zeros((u, n), int).tolist(),
        "window": [],
        "catalog": [],
        **({"accounts": open_accounts(c)} if c.economy else {}),
    }


def rank(
    policy,
    topic,
    owner,
    clicks,
    hits,
    seen,
    share,
    k,
    random_scores,
    explore,
    penalty,
    bonus,
    oracle=None,
    cap=0,
    fallback=None,
):
    """Only observable features, plus a separate privileged reference matrix."""
    u = len(hits)
    if not k:
        return np.empty((u, 0), dtype=int)
    scores = ((hits + 1) / (seen + 2))[:, topic]
    if policy == "oracle":
        if oracle is None:
            raise ValueError("Missing privileged utilities")
        scores = oracle.copy()
    elif policy == "random":
        scores = random_scores.copy()
    elif policy == "popularity":
        scores = np.tile((clicks + 1) / (clicks.sum() + len(clicks)), (u, 1))
    elif policy == "affinity":
        scores = norm(hits + 1.0)[:, topic]
    elif policy == "exploration":
        scores[explore] = random_scores[explore]
    elif policy == "exposure":
        scores += bonus * np.clip(1 - len(share) * share[owner], 0, 1)
    rows = np.arange(u)
    out = []
    used = np.zeros_like(hits, bool)
    taken = np.zeros((u, len(share)), int)
    for _ in range(k):
        adjusted = scores - (penalty * used[:, topic] if policy == "diversity" else 0)
        if cap:
            allowed = np.where(taken[:, owner] < cap, adjusted, -np.inf)
            failed = ~np.isfinite(allowed).any(axis=1)
            if fallback is not None:
                fallback[failed] += 1
            adjusted = np.where(failed[:, None], adjusted, allowed)
        pick = np.argmax(adjusted, axis=1)
        taken[rows, owner[pick]] += 1
        out.append(pick)
        used[rows, topic[pick]] = True
        scores[rows, pick] = -np.inf
    return np.stack(out, axis=1)


def ratio(x, y):
    return float(x / y) if y else None


def hhi(x):
    return ratio(np.square(x).sum(), np.sum(x) ** 2)


def gini(x):
    return ratio(np.abs(np.subtract.outer(x, x)).sum(), 2 * len(x) * np.sum(x))


def entropy(x):
    if not np.sum(x):
        return None
    p = np.array(x) / np.sum(x)
    return float(-p @ np.log(np.maximum(p, 1e-300)))


def effective(x):
    return float(np.exp(entropy(x))) if np.sum(x) else None


def drift(p, b):
    return 0.5 * np.abs(p - b).sum(axis=1)


def adapt(c, p, b, choices, consume):
    if c.behavior == "fixed" or c.rho + c.eta == 0:
        return p
    x = np.eye(c.topics)[choices]
    if c.behavior == "reinforcement":
        q = (1 - c.rho - c.eta) * p + c.rho * x + c.eta * b
    else:
        q = (1 - c.eta) * norm(np.maximum(1e-9, p * (1 - c.rho * x))) + c.eta * b
    return np.where(consume[:, None], norm(q), p)


def step(c: RunConfig, s: dict):
    t = s["tick"] + 1
    if t > c.ticks:
        raise ValueError("End of run")
    u, m, n = c.users, c.creators, c.topics
    users, creators = np.arange(u), np.arange(m)
    b, p, hits, seen, strategy, reward, pub, cohort = [
        np.array(s[key])
        for key in (
            "base",
            "preferences",
            "hits",
            "seen",
            "strategy",
            "reward",
            "published",
            "cohort",
        )
    ]

    def draws(name, *shape):
        return rng(c, t, name).random(shape)

    publishing = np.ones(m, bool)
    window = np.array(s["window"], float).reshape(-1, m)
    quality = draws("quality", m)
    if c.economy:
        accounts, entered = begin(c, s["accounts"], t)
        publishing = np.array(accounts["active"])
        for slot in entered:
            strategy[slot] = 0.2 / n
            strategy[slot, slot % n] += 0.8
            reward[slot] = 0
            pub[slot] = 0
            window[:, slot] = 0
        quality = 0.5 * quality + 0.005 * np.array(accounts["effort"])

    supply = (
        (draws("creation", m, 1) > strategy.cumsum(axis=1)).sum(axis=1).clip(max=n - 1)
    )
    if t == 1:
        supply[:] = 0 if c.skew else creators % n
    if t == c.shock:
        supply[:] = 0
    pub[creators[publishing], supply[publishing]] += 1
    # id, creator, topic, birth, latent quality, appeal, historical clicks
    new = np.column_stack(
        (
            (t - 1) * m + creators,
            creators,
            supply,
            np.full(m, t),
            quality,
            draws("appeal", m),
            np.zeros(m),
        )
    )
    catalog = np.array(
        [
            a
            for a in s["catalog"]
            if a[3] > t - c.lifetime
            and publishing[int(a[1])]
            and (not c.economy or a[3] >= accounts["born"][int(a[1])])
        ]
        + new[publishing].tolist()
    ).reshape(-1, 7)[-c.capacity :]
    ids, owner, topic = catalog[:, :3].T.astype(int)
    k = min(len(ids), len(c.weights))
    active = draws("arrival", u) < c.arrival
    truth = 0.65 * p[:, topic] + 0.35 * catalog[:, 4]
    prev = window.sum(axis=0)
    fallback = np.zeros(u, int)
    explore = draws("epsilon", u) < c.epsilon
    picks = rank(
        c.policy,
        topic,
        owner,
        catalog[:, 6],
        hits,
        seen,
        prev / (prev.sum() or 1.0),
        k,
        draws("ranking", u, len(ids)),
        explore,
        c.penalty,
        c.bonus,
        truth if c.policy == "oracle" else None,
        c.creator_cap,
        fallback,
    )
    rows = users[:, None]
    topics = topic[picks]
    owners = owner[picks]
    served = np.broadcast_to(active[:, None], picks.shape)
    weight = served * np.array(c.weights[:k])
    examined = served & (draws("examination", u, len(c.weights))[:, :k] < c.weights[:k])
    logits = np.where(
        examined, c.theta * truth[rows, picks] + catalog[picks, 5], -np.inf
    )
    probs = softmax(np.column_stack((np.full(u, c.outside), logits)))
    choice = (draws("choice", u, 1) >= probs.cumsum(axis=1)).sum(axis=1).clip(max=k) - 1
    clicked = choice[:, None] == np.arange(k)
    consume = choice >= 0
    if k:
        chosen = picks[users, choice]
        chosen_topic = topic[chosen]
        utility = truth[users, chosen] * consume
        base = (0.65 * b[users, chosen_topic] + 0.35 * catalog[chosen, 4]) * consume
    else:
        chosen_topic = np.zeros(u, int)
        utility = base = np.zeros(u)
    # All decisions are final before any learning.
    np.add.at(catalog[:, 6], picks[clicked], 1)
    np.add.at(seen, (np.nonzero(examined)[0], topics[examined]), 1)
    np.add.at(hits, (users[consume], chosen_topic[consume]), 1)
    exposure = np.bincount(owners.ravel(), weight.ravel(), minlength=m).astype(float)
    p = adapt(c, p, b, chosen_topic, consume)
    gain = np.zeros_like(reward)
    np.add.at(gain, (owners[clicked], topics[clicked]), 1)
    stock = np.zeros_like(reward)
    np.add.at(stock, (owner, topic), 1)
    finance = settle(c, accounts, gain.sum(axis=1), entered) if c.economy else {}
    reward = np.where(
        publishing[:, None], 0.8 * reward + 0.2 * gain / np.maximum(stock, 1), reward
    )
    if c.adaptive:
        strategy = np.where(
            publishing[:, None],
            norm(
                c.inertia * strategy
                + (1 - c.inertia) * (0.9 * softmax(3 * reward) + 0.1 / n)
            ),
            strategy,
        )
    assert (
        np.isfinite(p).all()
        and np.allclose(p.sum(1), 1)
        and not (clicked & ~examined).any()
    )
    state = {
        "tick": t,
        "base": s["base"],
        "cohort": s["cohort"],
        "preferences": p.tolist(),
        "strategy": strategy.tolist(),
        "published": pub.tolist(),
        "reward": reward.tolist(),
        "seen": seen.tolist(),
        "hits": hits.tolist(),
        "catalog": catalog.tolist(),
        "window": (window.tolist() + [exposure.tolist()])[-10:],
        **({"accounts": accounts} if c.economy else {}),
    }

    def counts(w):
        return np.bincount(topics.ravel(), w.ravel(), minlength=n)

    invitations = int(active.sum())
    offered = invitations if k else 0
    consumed = int(consume.sum())
    tv = drift(p, b)
    groups = []
    shares = []
    for g in range(n):
        mask = cohort == g
        e = counts(weight * mask[:, None])
        if e.sum():
            shares.append(norm(e))
        groups.append(
            {
                "size": int(mask.sum()),
                "sessions": int(active[mask].sum()) if k else 0,
                "utility": ratio(utility[mask].sum(), active[mask].sum() if k else 0),
                "drift": ratio(tv[mask].sum(), mask.sum()),
                "exposure": e.tolist(),
            }
        )
    js = [
        entropy(a + d) - 0.5 * (entropy(a) + entropy(d))
        for i, a in enumerate(shares)
        for d in shares[:i]
    ]
    metrics = {
        "tick": t,
        "sessions": offered,
        "inactive": u - invitations,
        "empty": invitations - offered,
        "capFallbacks": int(fallback[active].sum()),
        "served": int(served.sum()),
        "weighted": float(weight.sum()),
        "examined": int(examined.sum()),
        "consumed": consumed,
        "ctr": ratio(consumed, offered),
        "utility": ratio(utility.sum(), offered),
        "baseUtility": ratio(base.sum(), offered),
        "perUser": float(utility.mean()),
        "basePerUser": float(base.mean()),
        "perClick": ratio(utility.sum(), consumed),
        "hhi": hhi(exposure),
        "topicHHI": hhi(counts(weight)),
        "gini": gini(exposure),
        "diversity": effective(counts(served)),
        "examinedTopics": effective(counts(examined)),
        "consumedTopics": effective(counts(clicked)),
        "coverage": ratio(len(np.unique(picks[served])), len(ids)),
        "retention": 1.0,
        "survival": len(np.unique(topic)) / n,
        "drift": float(tv.mean()),
        "specialization": float(np.mean([entropy(x) for x in pub])),
        "divergence": float(np.mean(js)) if js else None,
        "creatorExposure": exposure.tolist(),
        "topicExposure": counts(weight).tolist(),
        "supply": np.bincount(topic, minlength=n).tolist(),
        "demand": counts(clicked).tolist(),
        "cohorts": groups,
        "candidates": len(ids),
        **finance,
    }
    events = [
        {
            "user": i,
            "items": ids[picks[i]].tolist(),
            "examined": examined[i].tolist(),
            "choice": int(choice[i]),
            "fallbacks": int(fallback[i]),
            "outcome": "empty"
            if not k
            else "consumed"
            if consume[i]
            else "outside"
            if examined[i].any()
            else "unexamined",
            "utility": float(utility[i]),
            "base": float(base[i]),
            "explored": bool(c.policy == "exploration" and explore[i]),
        }
        for i in range(u)
        if active[i]
    ]
    return state, metrics, events


def simulate(config: RunConfig):
    state = initial(config)
    for _ in range(config.ticks):
        state, metrics, events = step(config, state)
        yield state, metrics, events

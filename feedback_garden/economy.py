"""Integer minor credits. Only the scheduler handles private state."""

import numpy as np


def open_accounts(c):
    return {
        "ids": list(range(c.creators)),
        "active": [True] * c.creators,
        "balance": [c.capital] * c.creators,
        "arrears": [0] * c.creators,
        "born": [1] * c.creators,
        "effort": [c.effort] * c.creators,
        "injected": c.capital * c.creators,
        "earned": 0,
        "spent": 0,
        "unpaid": 0,
        "entries": 0,
        "exits": 0,
        "journal": [],
    }


def begin(c, previous, t):
    a = {
        key: value.copy() if isinstance(value, list) else value
        for key, value in previous.items()
    }
    a["journal"] = []
    entered = []
    for i, active in enumerate(a["active"]):
        if not active and c.entry_interval and t % c.entry_interval == 0:
            a["ids"][i] = (t - 1) * c.creators + i
            a["active"][i] = True
            a["balance"][i] = c.capital
            a["born"][i] = t
            a["arrears"][i] = 0
            a["effort"][i] = c.effort
            a["injected"] += c.capital
            a["entries"] += 1
            entered.append(i)
    return a, entered


def settle(c, a, clicks, entered):
    for i, active in enumerate(a["active"]):
        if not active:
            continue
        income = int(clicks[i]) * c.payout
        effort = a["effort"][i]
        # nearest integer, half up. Effort is a percentage.
        variable = (c.effort_cost * effort**2 + 5000) // 10000
        due = c.fixed_cost + c.publish_cost + variable
        opening = a["balance"][i]
        paid = min(opening + income, due)
        a["balance"][i] = opening + income - paid
        a["earned"] += income
        a["spent"] += paid
        a["unpaid"] += due - paid
        a["arrears"][i] = a["arrears"][i] + 1 if paid < due else 0
        exit_now = a["arrears"][i] >= c.grace
        a["active"][i] = not exit_now
        a["exits"] += int(exit_now)
        if c.adjust_effort:
            a["effort"][i] = int(np.clip(effort + 5 * np.sign(income - due), 0, 100))
        a["journal"].append(
            {
                "slot": i,
                "creator": a["ids"][i],
                "opening": opening,
                "entry": i in entered,
                "clicks": int(clicks[i]),
                "income": income,
                "effort": effort,
                "effortCost": variable,
                "fixed": c.fixed_cost,
                "publication": c.publish_cost,
                "paid": paid,
                "unpaid": due - paid,
                "closing": a["balance"][i],
                "exit": exit_now,
            }
        )
    if sum(a["balance"]) + a["spent"] != a["injected"] + a["earned"]:
        raise ValueError("Credit ledger does not balance")
    return {
        "credits": sum(a["balance"]),
        "injected": a["injected"],
        "earned": a["earned"],
        "spent": a["spent"],
        "unpaid": a["unpaid"],
        "entries": a["entries"],
        "exits": a["exits"],
        "activeCreators": sum(a["active"]),
        "creatorIds": a["ids"].copy(),
        "retention": sum(
            alive and identity < c.creators
            for alive, identity in zip(a["active"], a["ids"], strict=True)
        )
        / c.creators,
        "tickIncome": sum(r["income"] for r in a["journal"]),
        "tickCost": sum(r["paid"] for r in a["journal"]),
    }

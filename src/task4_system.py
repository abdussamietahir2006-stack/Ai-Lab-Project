"""Task 4 - Integrated control tower: daily simulation loop and configuration comparison.

Each simulated day: the CSP makes the schedule, the planner routes every vehicle (risk-aware in
C2), vehicles drive (slips, chaser rival), and the instance's three disruption events trigger a
reschedule. C0 = OEL planner only (parcels handed out in window order, no CSP), C1 = C0 + CSP
scheduling, C2 = C1 + risk-aware costs.
"""
import random

import numpy as np

from core import CELL_COST, DEPOT, INFO, N, PROJECT, STAMP, ci95, free, plan, save, table
from task2_csp import FleetCSP, make_parcels
from task3_risk import pdelay_map

P = PROJECT
SLIP = INFO["slip_probability"]
RUSH_SLOTS = {2, 3, 7, 8}
SLOT_TIME = 260.0           # travel cost a vehicle can drive inside one slot
INTERCEPT_LOSS = 20.0       # cost lost when the rival catches a vehicle
_MAPS = {}


def maps(weather, rush):
    lam = P["risk_lambda"]
    if (weather, rush, lam) not in _MAPS:
        p = pdelay_map(weather, rush)
        _MAPS[(weather, rush, lam)] = (p, 1 + lam * p)
    return _MAPS[(weather, rush, lam)]


def naive_schedule(parcels, fleet, down):
    """C0: no CSP. Each parcel goes to the next working vehicle in turn, at the start of its window."""
    out, i = {}, 0
    for p in sorted(parcels, key=lambda p: p["window"][0]):
        for _ in range(fleet):
            v = i % fleet
            i += 1
            if (v, p["window"][0]) not in down:
                out[p["id"]] = (v, p["window"][0])
                break
    return out


def csp_schedule(parcels, down):
    csp = FleetCSP(parcels, down=down)
    sol, st = csp.backtracking(limit=5_000, time_limit=3)
    if sol is None:
        sol, st = csp.min_conflicts(max_steps=3000, time_limit=3)
    return sol or {}, st


def rival_step(rival, target, rng):
    """Chaser: one step that reduces the Manhattan distance to the target (ties at random)."""
    best = [rival]
    bd = abs(rival[0] - target[0]) + abs(rival[1] - target[1])
    for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        n = (rival[0] + dr, rival[1] + dc)
        if free(n):
            d = abs(n[0] - target[0]) + abs(n[1] - target[1])
            if d < bd:
                best, bd = [n], d
            elif d == bd:
                best.append(n)
    return rng.choice(best)


def random_free(rng):
    while True:
        c = (int(rng.randrange(N)), int(rng.randrange(N)))
        if free(c):
            return c


def simulate_day(day, config, extra_events=(), trace=False, disruptions=True):
    rng = random.Random(1000 * day + {"C0": 0, "C1": 1, "C2": 2}[config])
    wrng = random.Random(day)                          # same weather, parcels and rival start for every config
    weather = int(wrng.random() < 0.3)
    parcels = make_parcels(P["parcels_per_day"], seed=day)
    fleet = P["fleet_size"]
    down = set()
    events = {}
    for e in (list(P["disruptions"]) if disruptions else []) + list(extra_events):
        events.setdefault(e["slot"], []).append(e)
    schedule = naive_schedule(parcels, fleet, down) if config == "C0" else csp_schedule(parcels, down)[0]
    rival = random_free(wrng)
    done, late = set(), set()
    cost, intercepts, reschedules, slips = 0.0, 0, 0, 0
    timeline, routes = [], []
    for t in range(P["horizon_slots"]):
        extra_rival = 0
        for ev in events.get(t, []):                    # disruption -> reschedule
            if ev["type"] == "vehicle_breakdown":
                down |= {(ev["target"], s) for s in range(t, P["horizon_slots"])}
            elif ev["type"] == "rush_parcel":
                new = make_parcels(ev["target"], seed=day * 77 + t, start_slot=t)
                for k, p in enumerate(new):
                    p["id"] = len(parcels) + k
                parcels = parcels + new
            elif ev["type"] == "rival_swarm":
                extra_rival = ev["target"]
            left = [p for p in parcels if p["id"] not in done and p["id"] not in late]
            for p in left:                              # a window in the past moves to now
                p["window"] = (max(p["window"][0], t), max(p["window"][1], t))
            schedule = naive_schedule(left, fleet, down) if config == "C0" else csp_schedule(left, down)[0]
            reschedules += 1
            timeline.append({"slot": t, "event": ev["type"], "target": ev["target"]})
        pdel, mult = maps(weather, int(t in RUSH_SLOTS))
        risk = mult if config == "C2" else None
        for v in range(fleet):
            if (v, t) in down:
                continue
            todo = [p for p in parcels if schedule.get(p["id"]) == (v, t) and p["id"] not in done]
            if not todo:
                continue
            route = plan(DEPOT, [p["cell"] for p in todo], risk=risk)
            clock, rtrack, hits = 0.0, [rival], []
            for cell in route["path"][1:]:
                base = CELL_COST[cell] if np.isfinite(CELL_COST[cell]) else 6.0
                step = base * (1 + P["risk_lambda"]) if rng.random() < pdel[cell] * 0.35 else base   # real delay
                if rng.random() < INFO["slip_probability"] / 4:                                           # slip + replan
                    step += base
                    slips += 1
                clock += step
                for _ in range(1 + extra_rival):
                    rival = rival_step(rival, cell, rng)
                if rival == cell:
                    intercepts += 1
                    clock += INTERCEPT_LOSS
                    hits.append(cell)
                    rival = random_free(rng)
                rtrack.append(rival)
                for p in todo:
                    if p["cell"] == cell and p["id"] not in done and p["id"] not in late:
                        ok = clock <= SLOT_TIME and p["window"][0] <= t <= p["window"][1]
                        (done if ok else late).add(p["id"])
            cost += clock
            if trace:
                routes.append({"slot": t, "vehicle": v, "path": route["path"], "parcels": [p["id"] for p in todo],
                               "rival": rtrack, "intercepts": hits, "time": clock, "order": route["order"],
                               "late": [p["id"] for p in todo if p["id"] in late]})
    out = {"day": day, "config": config, "weather": "rain" if weather else "clear", "parcels": len(parcels),
           "delivered_on_time": len(done), "on_time": len(done) / len(parcels), "cost": cost,
           "intercepts": intercepts, "reschedules": reschedules, "slips": slips, "events": timeline}
    if trace:
        out["routes"], out["schedule"], out["parcel_list"] = routes, schedule, parcels
    return out


def compare(days=10):
    print(STAMP)
    rows = {c: [simulate_day(d, c) for d in range(1, days + 1)] for c in ("C0", "C1", "C2")}
    summary = []
    for c, rs in rows.items():
        m = {k: ci95([r[k] for r in rs]) for k in ("on_time", "cost", "intercepts")}
        summary.append({"config": c, **{f"{k}_mean": v[0] for k, v in m.items()}, **{f"{k}_ci": v[1] for k, v in m.items()}})
    print(table(f"Task 4: configurations over {days} simulated days (mean +- 95% CI)",
                ["config", "on-time rate", "route cost", "interceptions"],
                [[s["config"], f"{s['on_time_mean']:.3f} +- {s['on_time_ci']:.3f}",
                  f"{s['cost_mean']:,.0f} +- {s['cost_ci']:,.0f}",
                  f"{s['intercepts_mean']:.2f} +- {s['intercepts_ci']:.2f}"] for s in summary]))
    return save("task4_configs", {"days": days, "summary": summary, "per_day": rows, "slot_time": SLOT_TIME})


if __name__ == "__main__":
    compare()

"""Task 3 - Delivery risk with a Bayesian network.

Graph:  Weather -> Congestion <- RushHour,  Roadworks -> Congestion,
        Congestion -> Delay <- Weather,  SensorOutage -> Delay.
(The two extra causes of our instance are sensor_outage and roadworks.)
1. A simulator with hidden "true" probabilities produces >= 2,000 delivery records; every table
   is estimated by counting (with +1 smoothing).
2. Exact inference with pgmpy (variable elimination); our own rejection sampling is compared at
   1,000 and 100,000 samples. One query shows explaining away.
3. Risk-aware costs: cost x (1 + lambda * P(delay | the situation of that cell)).
"""
import itertools
import random

import numpy as np

from core import DEPOT, GRID, N, PROJECT, STAMP, STOPS, plan, save, table

LAM = PROJECT["risk_lambda"]
NODES = ["Weather", "RushHour", "Roadworks", "SensorOutage", "Congestion", "Delay"]
PARENTS = {"Weather": [], "RushHour": [], "Roadworks": [], "SensorOutage": [],
           "Congestion": ["Weather", "RushHour", "Roadworks"], "Delay": ["Congestion", "Weather", "SensorOutage"]}
STATES = {n: [0, 1] for n in NODES}      # Weather 1 = rain, others 1 = yes / high

# hidden truth of the simulator (P(node = 1 | parents)); the network never sees these numbers
TRUE = {"Weather": 0.30, "RushHour": 0.25, "Roadworks": 0.15, "SensorOutage": 0.10,
        "Congestion": lambda w, r, k: min(0.95, 0.10 + 0.25 * w + 0.45 * r + 0.35 * k),
        "Delay": lambda c, w, s: min(0.95, 0.05 + 0.50 * c + 0.15 * w + 0.30 * s)}

# zones of the city (for the risk map): east corridor = rush hour, roadworks strips, sensor outage area
EAST = N * 2 // 3
ROADWORKS = [(r, c) for r in range(N) for c in range(N) if (12 <= r <= 14 and 5 <= c <= 30) or (24 <= c <= 25 and 15 <= r <= 33)]
SENSOR = [(r, c) for r in range(0, 9) for c in range(0, 16)]


def simulate(n, seed=502364):
    rng = random.Random(seed)
    rows = []
    for _ in range(n):
        w = int(rng.random() < TRUE["Weather"])
        r = int(rng.random() < TRUE["RushHour"])
        k = int(rng.random() < TRUE["Roadworks"])
        s = int(rng.random() < TRUE["SensorOutage"])
        c = int(rng.random() < TRUE["Congestion"](w, r, k))
        d = int(rng.random() < TRUE["Delay"](c, w, s))
        rows.append({"Weather": w, "RushHour": r, "Roadworks": k, "SensorOutage": s, "Congestion": c, "Delay": d})
    return rows


def estimate(rows):
    """Count-based tables with +1 (Laplace) smoothing. cpt[node][parent values] = P(node = 1)."""
    cpt = {}
    for node in NODES:
        par = PARENTS[node]
        cpt[node] = {}
        for vals in itertools.product([0, 1], repeat=len(par)):
            match = [r for r in rows if all(r[p] == v for p, v in zip(par, vals))]
            cpt[node][vals] = (sum(r[node] for r in match) + 1) / (len(match) + 2)
    return cpt


def to_pgmpy(cpt):
    try:
        from pgmpy.models import DiscreteBayesianNetwork as BN
    except ImportError:
        from pgmpy.models import BayesianNetwork as BN
    from pgmpy.factors.discrete import TabularCPD
    model = BN([(p, n) for n in NODES for p in PARENTS[n]])
    for node in NODES:
        par = PARENTS[node]
        combos = list(itertools.product([0, 1], repeat=len(par)))
        p1 = [cpt[node][c] for c in combos]
        model.add_cpds(TabularCPD(node, 2, [[1 - x for x in p1], p1], evidence=par or None,
                                  evidence_card=[2] * len(par) or None))
    model.check_model()
    return model


def exact(model, var, evidence):
    from pgmpy.inference import VariableElimination
    return float(VariableElimination(model).query([var], evidence=evidence, show_progress=False).values[1])


def rejection(cpt, var, evidence, n, seed=0):
    """Our own rejection sampling: ancestral samples, keep those that match the evidence."""
    rng = random.Random(seed)
    kept = hits = 0
    for _ in range(n):
        s = {}
        for node in NODES:                        # NODES is a topological order
            s[node] = int(rng.random() < cpt[node][tuple(s[p] for p in PARENTS[node])])
        if all(s[k] == v for k, v in evidence.items()):
            kept += 1
            hits += s[var]
    return (hits / kept if kept else float("nan")), kept


QUERIES = [("Q1 delay on a rainy rush-hour day", "Delay", {"Weather": 1, "RushHour": 1}),
           ("Q2 delay with a sensor outage", "Delay", {"SensorOutage": 1}),
           ("Q3a roadworks given high congestion", "Roadworks", {"Congestion": 1}),
           ("Q3b ... and it is rush hour (explaining away)", "Roadworks", {"Congestion": 1, "RushHour": 1}),
           ("Q4 delay with no information", "Delay", {})]

_MODEL = {}


def model():
    if "m" not in _MODEL:
        cpt = estimate(simulate(2000))
        _MODEL["cpt"], _MODEL["m"] = cpt, to_pgmpy(cpt)
    return _MODEL["m"], _MODEL["cpt"]


def risk_map(weather=0, rush=1, lam=None):
    """Multiplier per cell = 1 + lambda * P(Delay | weather, the cell's rush/roadworks/sensor zone)."""
    lam = PROJECT["risk_lambda"] if lam is None else lam
    m, _ = model()
    cache, out = {}, np.ones(GRID.shape)
    rw, sn = set(ROADWORKS), set(SENSOR)
    for r in range(N):
        for c in range(N):
            if GRID[r, c] < 0:
                continue
            ev = {"Weather": weather, "RushHour": int(rush and c >= EAST), "Roadworks": int((r, c) in rw)}
            if (r, c) in sn:
                ev["SensorOutage"] = 1
            key = tuple(sorted(ev.items()))
            if key not in cache:
                cache[key] = exact(m, "Delay", ev)
            out[r, c] = 1 + lam * cache[key]
    return out


def pdelay_map(weather=0, rush=1):
    return risk_map(weather, rush, lam=1.0) - 1


def run():
    print(STAMP)
    rows = simulate(2000)
    cpt = estimate(rows)
    m = to_pgmpy(cpt)
    _MODEL["cpt"], _MODEL["m"] = cpt, m
    cpt_rows = [[node, ",".join(PARENTS[node]) or "-", str(vals), round(p, 3)]
                for node in NODES for vals, p in cpt[node].items()]
    print(table("Task 3a: estimated tables P(node=1 | parents) from 2,000 simulated deliveries",
                ["node", "parents", "parent values", "P(=1)"], cpt_rows))
    q = []
    for name, var, ev in QUERIES:
        ex = exact(m, var, ev)
        r1, k1 = rejection(cpt, var, ev, 1000)
        r2, k2 = rejection(cpt, var, ev, 100_000)
        q.append({"query": name, "exact": round(ex, 4), "rs1k": round(r1, 4), "kept1k": k1,
                  "rs100k": round(r2, 4), "kept100k": k2, "err1k": round(abs(r1 - ex), 4), "err100k": round(abs(r2 - ex), 4)})
    print(table("Task 3b: exact (pgmpy) vs our rejection sampling", ["query", "exact", "RS 1k", "kept", "RS 100k", "kept"],
                [[x["query"], x["exact"], x["rs1k"], x["kept1k"], x["rs100k"], x["kept100k"]] for x in q]))
    # route that changes because of risk: depot to the stop whose plain route crosses the east corridor
    risk = risk_map(weather=1, rush=1)
    example = None
    for s in STOPS:
        a, b = plan(DEPOT, [s]), plan(DEPOT, [s], risk=risk)
        if a["path"] != b["path"]:
            pa = (risk[tuple(zip(*a["path"][1:]))]).mean()
            pb = (risk[tuple(zip(*b["path"][1:]))]).mean()
            example = {"goal": s, "plain_cost": a["cost"], "plain_path": a["path"], "risk_path": b["path"],
                       "risk_cost": b["cost"], "plain_mean_mult": round(float(pa), 3), "risk_mean_mult": round(float(pb), 3),
                       "plain_len": len(a["path"]), "risk_len": len(b["path"]),
                       "plain_risky_cost": float(sum(GRID[c] >= 0 and risk[c] for c in a["path"][1:]))}
            break
    if example:
        print(f"Risk example to {example['goal']}: plain route {example['plain_len']} cells, mean multiplier "
              f"{example['plain_mean_mult']} -> risk-aware route {example['risk_len']} cells, mean multiplier {example['risk_mean_mult']}")
    print(STAMP)
    return save("task3", {"cpt": {n: {str(k): v for k, v in t.items()} for n, t in cpt.items()},
                          "parents": PARENTS, "queries": q, "lambda": PROJECT["risk_lambda"], "example": example,
                          "n_records": len(rows), "true_delay_rate": sum(r["Delay"] for r in rows) / len(rows)})


if __name__ == "__main__":
    run()

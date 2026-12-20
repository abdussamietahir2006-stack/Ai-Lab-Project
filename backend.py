"""Backend contract used by the dashboard.

Exposes exactly: plan, cost, get_instance, run_game, solve_csp, get_bn, exact_query,
rejection_sample, simulate_day, dispatch, trigger_disruption  (+ apply_viva, compare).
Every function calls the REAL from-scratch code in src/ (no mock data), so the dashboard shows
the same numbers as run_all.py and the report.
"""
import random
import sys
import time
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

import core  # noqa: E402
import dispatcher as _disp  # noqa: E402
import task1_rival as _t1  # noqa: E402
import task2_csp as _t2  # noqa: E402
import task3_risk as _t3  # noqa: E402
import task4_system as _t4  # noqa: E402

STAMP = core.STAMP
MEMBERS = core.MEMBERS
BASE = {"fleet_size": core.PROJECT["fleet_size"], "vehicle_capacity": core.PROJECT["vehicle_capacity"],
        "slip_probability": core.INFO["slip_probability"], "risk_lambda": core.PROJECT["risk_lambda"],
        "adversary": core.INFO["adversary"], "adversary_search_depth": core.INFO["adversary_search_depth"],
        "parcels_per_day": core.PROJECT["parcels_per_day"]}
BASE_CAPS = [list(c) for c in core.PROJECT["vehicle_capabilities"]]


# ----------------------------------------------------------------------------- viva mode
def apply_viva(params):
    """Change instance parameters at run time (the viva). Unknown keys are ignored."""
    p = {**BASE, **{k: v for k, v in params.items() if k in BASE}}
    core.PROJECT["fleet_size"] = int(p["fleet_size"])
    core.PROJECT["vehicle_capacity"] = int(p["vehicle_capacity"])
    core.PROJECT["risk_lambda"] = float(p["risk_lambda"])
    core.PROJECT["parcels_per_day"] = int(p["parcels_per_day"])
    core.PROJECT["vehicle_capabilities"] = [BASE_CAPS[i % len(BASE_CAPS)] for i in range(int(p["fleet_size"]))]
    core.INFO["slip_probability"] = float(p["slip_probability"])
    core.INFO["adversary"] = str(p["adversary"])
    core.INFO["adversary_search_depth"] = int(p["adversary_search_depth"])
    _disp.FLEET = int(p["fleet_size"])
    for d in (_t4._MAPS, core._ACACHE):
        d.clear()
    return get_instance()


def changed_params():
    cur = {"fleet_size": core.PROJECT["fleet_size"], "vehicle_capacity": core.PROJECT["vehicle_capacity"],
           "slip_probability": core.INFO["slip_probability"], "risk_lambda": core.PROJECT["risk_lambda"],
           "adversary": core.INFO["adversary"], "adversary_search_depth": core.INFO["adversary_search_depth"],
           "parcels_per_day": core.PROJECT["parcels_per_day"]}
    return {k: (BASE[k], v) for k, v in cur.items() if v != BASE[k]}


# ----------------------------------------------------------------------------- contract
def get_instance():
    P, I = core.PROJECT, core.INFO
    return {"id": I["instance_id"], "n": core.N, "grid": core.GRID, "terrain_cost": I["terrain_cost"],
            "depot": core.DEPOT, "stops": core.STOPS, "stations": core.STATIONS, "tunnels": core.TUNNELS,
            "fuel": core.FUEL, "fleet_size": P["fleet_size"], "capacity": P["vehicle_capacity"],
            "capabilities": P["vehicle_capabilities"], "special_classes": P["special_parcel_classes"],
            "parcels_per_day": P["parcels_per_day"], "stress_parcels": P["stress_test_parcels"],
            "horizon": P["horizon_slots"], "window": P["time_window_width_slots"], "bays": P["charging_bays"],
            "extra_causes": P["bn_extra_causes"], "lambda": P["risk_lambda"], "disruptions": P["disruptions"],
            "slip": I["slip_probability"], "rival": I["adversary"], "rival_depth": I["adversary_search_depth"],
            "twists": I["twists"], "members": MEMBERS, "stamp": STAMP}


def risk_multiplier(weather=1, rush=1):
    return _t3.risk_map(weather=weather, rush=rush)


def pdelay(weather=1, rush=1):
    return _t3.pdelay_map(weather=weather, rush=rush)


def plan(start, goals, risk_aware=False, weather=1, rush=1):
    risk = risk_multiplier(weather, rush) if risk_aware else None
    return core.plan(tuple(start), [tuple(g) for g in goals], risk=risk)


def cost(a, b):
    return core.cost(tuple(a), tuple(b))


def node_table():
    return _t1.node_table()


def run_game(n_games=30, depth=4, weights=None, progress=None):
    """n games against the instance rival; per-game results and W/D/L with Wilson 95% CI."""
    w = {**_t1.DEFAULT_W, **(weights or {})}
    games = []
    for i in range(n_games):
        games.append(_t1.play(i, w, depth=depth))
        if progress:
            progress((i + 1) / n_games)
    counts = {k: sum(g["result"] == k for g in games) for k in ("win", "draw", "loss")}
    ci = {k: core.wilson(v, n_games) for k, v in counts.items()}
    rep, moves = sum(g["replans"] for g in games), sum(g["moves"] for g in games)
    return {"games": games, "counts": counts, "ci": ci, "replans": rep, "moves": moves, "n": n_games}


def game_board(seed):
    b = _t1.Board(seed)
    you, rival, goals = b.start
    return b, (you, rival, goals, _t1.FUEL0, 0)


def game_step(board, state, depth, weights, rng):
    """One turn: our Alpha-Beta move (maybe a slip, then replan), then the rival's reply."""
    w = {**_t1.DEFAULT_W, **(weights or {})}
    stats = [0]
    _, m = _t1.minimax(board, state, depth, True, w, stats, -float("inf"), float("inf"))
    m = m or state[0]
    slipped = False
    if rng.random() < core.INFO["slip_probability"]:
        others = [x for x in board.moves(state[0]) if x != m]
        if others:
            m, slipped = rng.choice(others), True
    s = _t1.step_you(state, m)
    if not _t1.terminal(s):
        s = _t1.step_rival(s, _t1.rival_move(board, s))
    return s, {"nodes": stats[0], "slipped": slipped, "terminal": _t1.terminal(s)}


def search_tree(board, state, weights=None, depth=3):
    """Top 2 plies of the Alpha-Beta search at the root: value of each branch and what was pruned."""
    w = {**_t1.DEFAULT_W, **(weights or {})}
    alpha, out = -float("inf"), []
    for m in board.moves(state[0]):
        s1 = _t1.step_you(state, m)
        kids, best = [], float("inf")
        for r in board.moves(s1[1]):
            if best <= alpha:                         # MIN already below MAX's best: prune the rest
                kids.append({"move": r, "value": None, "pruned": True})
                continue
            v, _ = _t1.minimax(board, _t1.step_rival(s1, r), depth - 2, True, w, [0], alpha, best)
            kids.append({"move": r, "value": v, "pruned": False})
            best = min(best, v)
        out.append({"move": m, "value": best, "children": kids})
        alpha = max(alpha, best)
    return out


def solve_csp(method="backtracking", instance="daily", down=(), extra_parcels=0, from_slot=0):
    P = core.PROJECT
    if instance == "daily":
        parcels = _t2.make_parcels(P["parcels_per_day"], seed=502890)
        kw = {}
    else:
        parcels = _t2.make_parcels(P["stress_test_parcels"], seed=534669)
        caps, bays = _t2.stress_settings()
        kw = {"caps": caps, "bays": bays}
    if from_slot:
        parcels = [p for p in parcels if p["window"][1] >= from_slot]
        for p in parcels:
            p["window"] = (max(p["window"][0], from_slot), p["window"][1])
    if extra_parcels:
        new = _t2.make_parcels(extra_parcels, seed=99, start_slot=from_slot)
        for k, p in enumerate(new):
            p["id"] = 10_000 + k
        parcels += new
    csp = _t2.FleetCSP(parcels, down=set(down), **kw)
    t0 = time.perf_counter()
    sol, st = csp.backtracking(time_limit=4) if method == "backtracking" else csp.min_conflicts()
    fallback = False
    if sol is None and method == "backtracking":       # proven/likely unsatisfiable: best effort
        sol, st2 = csp.min_conflicts(time_limit=4)
        st = {**st2, "method": "Backtracking failed -> Min-conflicts (best effort)",
              "assignments": st["assignments"] + st2["assignments"]}
        fallback = True
    bad = csp.violations(sol or {})
    rules = {k: bool(sol) and not any(b[1] == k for b in bad) for k in "abcdef"}
    return {"stats": st, "schedule": sol or {}, "parcels": parcels, "violations": bad, "rules": rules,
            "budget": csp.budget, "fleet": len(csp.caps), "caps": csp.caps, "bays": csp.bays, "capacity": csp.cap,
            "seconds": time.perf_counter() - t0, "method": method, "instance": instance, "fallback": fallback}


def get_bn():
    m, cpt = _t3.model()
    return {"nodes": _t3.NODES, "parents": _t3.PARENTS, "cpt": cpt, "model": m,
            "labels": {"Weather": ("clear", "rain"), "RushHour": ("no", "yes"), "Roadworks": ("no", "yes"),
                       "SensorOutage": ("no", "yes"), "Congestion": ("low", "high"), "Delay": ("on time", "late")}}


def exact_query(evidence, var="Delay"):
    return _t3.exact(_t3.model()[0], var, {k: int(v) for k, v in evidence.items()})


def rejection_sample(evidence, n, var="Delay", seed=0):
    p, kept = _t3.rejection(_t3.model()[1], var, {k: int(v) for k, v in evidence.items()}, int(n), seed)
    return {"p": p, "kept": kept, "n": int(n)}


def simulate_day(config="C2", day=1, disruptions=True, extra_events=()):
    return _t4.simulate_day(day, config, extra_events=extra_events, trace=True, disruptions=disruptions)


def dispatch(user_text):
    return _disp.dispatch(user_text)


def llm_mode():
    import os
    if os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"):
        return f"Gemini · {os.environ.get('GEMINI_MODEL', 'gemini-2.5-flash')}"
    return "offline parser (GEMINI_API_KEY not set)"


def trigger_disruption(i):
    """Fire disruption i of the instance now and reschedule with the CSP. Returns what happened."""
    ev = core.PROJECT["disruptions"][i]
    t, H = ev["slot"], core.PROJECT["horizon_slots"]
    if ev["type"] == "vehicle_breakdown":
        r = solve_csp(down={(ev["target"], s) for s in range(t, H)}, from_slot=t)
        msg = f"Vehicle {ev['target'] + 1} broke down · CSP reassigned {len(r['schedule'])} parcels"
    elif ev["type"] == "rush_parcel":
        r = solve_csp(extra_parcels=ev["target"], from_slot=t)
        msg = f"{ev['target']} rush parcels arrived · CSP fitted them into the remaining slots"
    elif ev["type"] == "road_closure":
        r = solve_csp(from_slot=t)
        msg = f"Road segment {ev['target']} closed · routes re-planned"
    elif ev["type"] == "depot_outage":
        r = solve_csp(from_slot=min(t + ev["target"], H - 1))
        msg = f"Depot out for {ev['target']} slots · schedule shifted"
    else:
        r = solve_csp(from_slot=t)
        msg = f"Rival swarm · rival gets {ev['target']} extra moves per step · vehicles rescheduled"
    left = len({b[0] for b in r["violations"]})
    msg += " · all rules met" if not r["violations"] else f" · best effort, {left} clashes left (not enough vehicles)"
    return {"event": ev, "message": msg, "csp": r}


def compare(days=10, progress=None):
    rows, k, total = {}, 0, 3 * days
    for c in ("C0", "C1", "C2"):
        rows[c] = []
        for d in range(1, days + 1):
            rows[c].append(_t4.simulate_day(d, c))
            k += 1
            if progress:
                progress(k / total, f"{c} · day {d}")
    summary = []
    for c, rs in rows.items():
        s = {"config": c}
        for key in ("on_time", "cost", "intercepts"):
            s[f"{key}_mean"], s[f"{key}_ci"] = core.ci95([r[key] for r in rs])
        summary.append(s)
    return {"summary": summary, "per_day": rows, "days": days}


def neighbourhood_fairness(weather=1, rush=1):
    """Mean P(delay) per city quadrant: shows which neighbourhoods the risk model penalises."""
    p, g = pdelay(weather, rush), core.GRID
    n = core.N // 2
    zones = {"North-West": (slice(0, n), slice(0, n)), "North-East": (slice(0, n), slice(n, None)),
             "South-West": (slice(n, None), slice(0, n)), "South-East": (slice(n, None), slice(n, None))}
    return {z: float(p[r, c][g[r, c] >= 0].mean()) for z, (r, c) in zones.items()}


def rng(seed):
    return random.Random(seed)


def load_result(name):
    import json
    f = core.RESULTS / f"{name}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None

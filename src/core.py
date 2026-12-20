"""Core shared by every task: the project instance, the OEL city, plan(start, goals) and cost(a, b).

The city, terrain costs, charging stations and tunnels come from the OEL project
(copied into ./oel), so the same grid and twists are reused.
Every output carries STAMP (names + CMS IDs of all members).
"""
import heapq
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OEL = ROOT / "oel"          # given instance script + twists, copied from the OEL project
RESULTS = ROOT / "results"
RESULTS.mkdir(exist_ok=True)
sys.path.insert(0, str(OEL))
from oel_instance import make_instance, make_project_extension, stamp  # noqa: E402  (given script)

MEMBERS = [
    ("Raja Muhammad Abdussamie Tahir", "502890"),
    ("Arsal Zaheer", "534669"),
    ("M Usman", "502542"),
    ("Naveera Farhan", "502364"),
]
CMS_IDS = [c for _, c in MEMBERS]
STAMP = stamp(MEMBERS)

# ------------------------------------------------------------------ instance (viva: edit OVERRIDES)
OVERRIDES = {}          # e.g. {"risk_lambda": 1.0, "fleet_size": 4, "vehicle_capacity": 3}
INFO, GRID = make_instance(CMS_IDS)
PROJECT = {**make_project_extension(CMS_IDS), **OVERRIDES}
GRID = np.asarray(GRID, dtype=int)
N = GRID.shape[0]
TERRAINS = ["road", "grass", "mud", "ford"]
COST_LUT = np.array([INFO["terrain_cost"][t] for t in TERRAINS], dtype=float)
CELL_COST = np.where(GRID >= 0, COST_LUT[np.clip(GRID, 0, 3)], np.inf)
DEPOT = tuple(INFO["start"])
STOPS = [tuple(s) for s in INFO["delivery_stops"]]

_tw = json.loads((OEL / "data" / f"twists_{INFO['instance_id']}.json").read_text())
STATIONS = [tuple(s) for s in _tw["charging_stations"]]
TUNNELS = [(tuple(a), tuple(b)) for a, b in _tw["tunnels"]]
TUNNEL_COST = float(_tw["tunnel_cost"])
FUEL = int(_tw["fuel_capacity"])
PARTNER = {}
for a, b in TUNNELS:
    PARTNER[a], PARTNER[b] = b, a
FREE = [tuple(map(int, c)) for c in np.argwhere(GRID >= 0)]
MIN_STEP = float(COST_LUT.min())
MOVES = ((1, 0), (-1, 0), (0, 1), (0, -1))

# multiplier per cell; Task 3 sets it to 1 + lambda * P(delay)
RISK = np.ones_like(CELL_COST)


def free(c):
    return 0 <= c[0] < N and 0 <= c[1] < N and GRID[c] >= 0


def neighbours(c, use_tunnels=True, blocked=frozenset()):
    r, k = c
    for dr, dc in MOVES:
        n = (r + dr, k + dc)
        if free(n) and n not in blocked:
            yield n, CELL_COST[n]
    if use_tunnels and c in PARTNER and PARTNER[c] not in blocked:
        yield PARTNER[c], TUNNEL_COST


def _h(c, b):
    """Admissible: Manhattan x cheapest step, allowing a shortcut through any tunnel."""
    d = abs(c[0] - b[0]) + abs(c[1] - b[1])
    for x, y in TUNNELS:
        d = min(d, abs(c[0] - x[0]) + abs(c[1] - x[1]) + abs(y[0] - b[0]) + abs(y[1] - b[1]),
                abs(c[0] - y[0]) + abs(c[1] - y[1]) + abs(x[0] - b[0]) + abs(x[1] - b[1]))
    return d * MIN_STEP


_ACACHE = {}


def astar(a, b, risk=None, blocked=frozenset()):
    """Our own A* from the OEL (cell level). Returns (cost, path). Results are cached per
    (start, goal, cost map), because the simulation asks for the same legs many times."""
    risk = RISK if risk is None else risk
    a, b = tuple(a), tuple(b)
    key = (a, b, id(risk), blocked)
    if key not in _ACACHE:
        if len(_ACACHE) > 200_000:
            _ACACHE.clear()
        _ACACHE[key] = _astar(a, b, risk, blocked)
    return _ACACHE[key]


def _astar(a, b, risk, blocked):
    if a == b:
        return 0.0, [a]
    g, parent = {a: 0.0}, {a: None}
    pq = [(_h(a, b), 0.0, a)]
    while pq:
        _, gc, c = heapq.heappop(pq)
        if gc > g[c]:
            continue
        if c == b:
            path = [c]
            while parent[path[-1]] is not None:
                path.append(parent[path[-1]])
            return gc, path[::-1]
        for n, step in neighbours(c, True, blocked):
            ng = gc + step * risk[n]
            if ng < g.get(n, math.inf):
                g[n], parent[n] = ng, c
                heapq.heappush(pq, (ng + _h(n, b), ng, n))
    return math.inf, []


def cost(a, b, risk=None):
    """Travel cost between two cells (used by the CSP travel-time rule)."""
    return astar(a, b, risk)[0]


def dijkstra_from(src, risk=None):
    """Cost from src to every cell (one pass, for cost tables)."""
    risk = RISK if risk is None else risk
    dist = np.full(GRID.shape, np.inf)
    dist[src] = 0
    pq = [(0.0, tuple(src))]
    while pq:
        d, c = heapq.heappop(pq)
        if d > dist[c]:
            continue
        for n, step in neighbours(c):
            nd = d + step * risk[n]
            if nd < dist[n]:
                dist[n] = nd
                heapq.heappush(pq, (nd, n))
    return dist


def plan(start, goals, risk=None, blocked=frozenset()):
    """Route from start through every goal: nearest-next order improved by 2-opt, each leg by A*.
    Returns dict(order, path, cost)."""
    goals = [tuple(g) for g in goals]
    if not goals:
        return {"order": [], "path": [tuple(start)], "cost": 0.0}
    pts = [tuple(start)] + goals
    D = [[0.0 if i == j else astar(pts[i], pts[j], risk, blocked)[0] for j in range(len(pts))]
         for i in range(len(pts))]
    order, left = [0], set(range(1, len(pts)))
    while left:
        nxt = min(left, key=lambda j: D[order[-1]][j])
        order.append(nxt)
        left.remove(nxt)
    tour = lambda o: sum(D[x][y] for x, y in zip(o, o[1:]))
    improved = True
    while improved:
        improved = False
        for i in range(1, len(order) - 1):
            for j in range(i + 1, len(order)):
                new = order[:i] + order[i:j + 1][::-1] + order[j + 1:]
                if tour(new) + 1e-9 < tour(order):
                    order, improved = new, True
    path, total = [pts[0]], 0.0
    for x, y in zip(order, order[1:]):
        c, p = astar(pts[x], pts[y], risk, blocked)
        total += c
        path += p[1:]
    return {"order": [pts[i] for i in order[1:]], "path": path, "cost": total}


def ci95(values):
    """Mean and 95% t-interval half-width."""
    v = np.asarray(values, dtype=float)
    if len(v) < 2:
        return float(v.mean()), 0.0
    from scipy import stats
    return float(v.mean()), float(stats.t.ppf(0.975, len(v) - 1) * v.std(ddof=1) / math.sqrt(len(v)))


def wilson(k, n, z=1.96):
    """Proportion with its 95% Wilson interval."""
    if n == 0:
        return 0.0, 0.0, 0.0
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, max(0.0, c - h), min(1.0, c + h)


def save(name, obj):
    obj = {"stamp": STAMP, **obj}
    (RESULTS / f"{name}.json").write_text(json.dumps(obj, indent=2, default=str), encoding="utf-8")
    return obj


def table(title, headers, rows):
    """Stamped fixed-width table string (also written to results/<title>.txt by callers)."""
    cells = [[str(x) for x in r] for r in rows]
    w = [max(len(h), *(len(r[i]) for r in cells)) for i, h in enumerate(headers)]
    line = lambda r: "  ".join(x.ljust(w[i]) if i == 0 else x.rjust(w[i]) for i, x in enumerate(r))
    return "\n".join([STAMP, title, line(headers), "-" * (sum(w) + 2 * len(w))]
                     + [line(r) for r in cells] + [STAMP])


if __name__ == "__main__":
    print(STAMP)
    print("instance", INFO["instance_id"], "grid", N, "fleet", PROJECT["fleet_size"], "lambda", PROJECT["risk_lambda"])
    r = plan(DEPOT, STOPS)
    print("OEL tour cost", r["cost"], "order", r["order"])

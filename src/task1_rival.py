"""Task 1 - Rival agent: Minimax and Alpha-Beta in a 7x7 window of our city.

Our vehicle (MAX) must deliver 1 parcel inside the window; the CHASER rival (MIN, depth from the
instance) tries to land on the vehicle. Turns alternate. Win = parcel delivered,
loss = intercepted or fuel empty, draw = 60 plies without either. The vehicle slips with the
instance probability: it moves in a random other direction and then replans from where it is.
"""
import random
import time
from collections import deque

from core import GRID, INFO, N, PROJECT, STAMP, save, table, wilson

W = 7
SLIP = INFO["slip_probability"]
RIVAL_DEPTH = INFO["adversary_search_depth"]
ACTS = ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))
MAX_PLIES = 60
FUEL0 = 30
DEFAULT_W = {"goal": 10.0, "rival": 3.0, "fuel": 0.5, "delivered": 60.0}


class Board:
    def __init__(self, seed):
        rng = random.Random(seed)
        while True:
            r0, c0 = rng.randrange(0, N - W), rng.randrange(0, N - W)
            cells = [(r, c) for r in range(W) for c in range(W) if GRID[r0 + r, c0 + c] >= 0]
            if len(cells) < 30:
                continue
            self.free = set(cells)
            you, rival, *goals = rng.sample(cells, 3)
            if all(self.dist(you, g) < 99 for g in goals) and self.dist(you, rival) >= 5:
                self.origin, self.start = (r0, c0), (you, rival, tuple(goals))
                break
        self._d = {g: self._bfs(g) for g in self.free}

    def _bfs(self, src):
        d, q = {src: 0}, deque([src])
        while q:
            c = q.popleft()
            for dr, dc in ACTS[1:]:
                n = (c[0] + dr, c[1] + dc)
                if n in self.free and n not in d:
                    d[n] = d[c] + 1
                    q.append(n)
        return d

    def dist(self, a, b):
        d = getattr(self, "_d", None)
        if d is not None:
            return d[a].get(b, 99)
        return self._bfs(a).get(b, 99)

    def moves(self, c):
        return [m for m in ((c[0] + dr, c[1] + dc) for dr, dc in ACTS) if m in self.free]


# state = (you, rival, goals_left(tuple), fuel, delivered)
def terminal(s):
    you, rival, goals, fuel, _ = s
    if you == rival:
        return -1
    if not goals:
        return 1
    if fuel <= 0:
        return -1
    return 0


def evaluate(b, s, w):
    """Our evaluation function: 4 features."""
    t = terminal(s)
    if t:
        return 1000 * t
    you, rival, goals, fuel, done = s
    dg = min(b.dist(you, g) for g in goals)
    dr = min(b.dist(you, rival), 6)
    v = -w["goal"] * dg + w["rival"] * dr + w["fuel"] * fuel + w["delivered"] * done
    if w.get("block"):          # blocker rival: guard the parcel (MIN lowers the rival-goal distance)
        v += w["block"] * min(b.dist(rival, g) for g in goals)
    if w.get("intercept"):      # interceptor: stand on the vehicle's shortest path to the parcel
        v += w["intercept"] * min(b.dist(rival, you) + b.dist(rival, g) - b.dist(you, g) for g in goals)
    return v


def step_you(s, m):
    you, rival, goals, fuel, done = s
    goals2 = tuple(g for g in goals if g != m)
    return (m, rival, goals2, fuel - (m != you), done + (len(goals2) < len(goals)))


def step_rival(s, m):
    return (s[0], m, s[2], s[3], s[4])


def minimax(b, s, depth, maxing, w, stats, alpha=None, beta=None):
    """alpha/beta None -> plain Minimax; numbers -> Alpha-Beta pruning."""
    stats[0] += 1
    if depth == 0 or terminal(s):
        # + t*depth: a win found sooner scores higher, a loss found later scores higher,
        # otherwise the vehicle keeps postponing a win it can already see (horizon tie)
        return evaluate(b, s, w) + terminal(s) * depth, None
    prune = alpha is not None
    best_m = None
    if maxing:
        best = -float("inf")
        for m in b.moves(s[0]):
            v, _ = minimax(b, step_you(s, m), depth - 1, False, w, stats, alpha, beta)
            if v > best:
                best, best_m = v, m
            if prune:
                alpha = max(alpha, best)
                if alpha >= beta:
                    break
    else:
        best = float("inf")
        for m in b.moves(s[1]):
            v, _ = minimax(b, step_rival(s, m), depth - 1, True, w, stats, alpha, beta)
            if v < best:
                best, best_m = v, m
            if prune:
                beta = min(beta, best)
                if alpha >= beta:
                    break
    return best, best_m


RIVAL_POLICY = {   # what the rival (MIN) minimises, for each rival type of the brief
    "chaser": {"goal": 0.0, "rival": 1.0, "fuel": 0.0, "delivered": 0.0},
    "blocker": {"goal": 0.0, "rival": 0.3, "fuel": 0.0, "delivered": 0.0, "block": 1.0},
    "interceptor": {"goal": 0.0, "rival": 0.5, "fuel": 0.0, "delivered": 0.0, "intercept": 1.0},
}


def rival_move(b, s, kind=None, depth=None):
    """Rival: Alpha-Beta to the instance depth with the policy of its type (chaser by default)."""
    kind = kind or INFO["adversary"]
    depth = depth or INFO["adversary_search_depth"]
    _, m = minimax(b, s, depth, False, RIVAL_POLICY.get(kind, RIVAL_POLICY["chaser"]), [0], -float("inf"), float("inf"))
    return m or s[1]


def play(seed, w=DEFAULT_W, depth=4, slip=None, log=False):
    slip = INFO["slip_probability"] if slip is None else slip
    b = Board(seed)
    rng = random.Random(seed * 7 + 1)
    you, rival, goals = b.start
    s = (you, rival, goals, FUEL0, 0)
    replans, trace = 0, [s]
    for _ in range(MAX_PLIES // 2):
        _, m = minimax(b, s, depth, True, w, [0], -float("inf"), float("inf"))
        m = m or s[0]
        if rng.random() < slip:                       # slip: another legal move, then replan
            others = [x for x in b.moves(s[0]) if x != m]
            if others:
                m = rng.choice(others)
                replans += 1
        s = step_you(s, m)
        trace.append(s)
        if terminal(s):
            break
        s = step_rival(s, rival_move(b, s))
        trace.append(s)
        if terminal(s):
            break
    t = terminal(s)
    res = "win" if t == 1 else "loss" if t == -1 else "draw"
    return {"result": res, "replans": replans, "moves": len(trace) // 2, "origin": b.origin,
            "trace": trace if log else None, "board": sorted(b.free) if log else None}


def node_table():
    b = Board(1)
    you, rival, goals = b.start
    s = (you, rival, goals, FUEL0, 0)
    rows = []
    for d in range(1, 7):
        st1, st2 = [0], [0]
        t0 = time.perf_counter()
        v1, m1 = minimax(b, s, d, True, DEFAULT_W, st1)
        t1 = time.perf_counter()
        v2, m2 = minimax(b, s, d, True, DEFAULT_W, st2, -float("inf"), float("inf"))
        t2 = time.perf_counter()
        assert v1 == v2, "alpha-beta must return the minimax value"
        rows.append({"depth": d, "minimax": st1[0], "alphabeta": st2[0],
                     "saved_pct": round(100 * (1 - st2[0] / st1[0]), 1),
                     "minimax_s": round(t1 - t0, 3), "alphabeta_s": round(t2 - t1, 3), "same_move": m1 == m2})
    return rows


def tune(n=30):
    """Small weight experiment: try 6 weight sets on the same n seeds, keep the best win rate."""
    sets = [DEFAULT_W,
            {"goal": 10, "rival": 0, "fuel": 0.5, "delivered": 60},
            {"goal": 10, "rival": 8, "fuel": 0.5, "delivered": 60},
            {"goal": 5, "rival": 3, "fuel": 0.5, "delivered": 60},
            {"goal": 20, "rival": 3, "fuel": 0.5, "delivered": 60},
            {"goal": 10, "rival": 3, "fuel": 2.0, "delivered": 30},
            {"goal": 5, "rival": 12, "fuel": 0.5, "delivered": 60},
            {"goal": 2, "rival": 10, "fuel": 0.5, "delivered": 60},
            {"goal": 10, "rival": 15, "fuel": 0.5, "delivered": 60}]
    out = []
    for w in sets:
        wins = sum(play(1000 + i, w, depth=2)["result"] == "win" for i in range(n))
        out.append({"weights": w, "wins": wins, "games": n})
    best = max(out, key=lambda r: r["wins"])
    return out, best["weights"]


def run(n_games=30):
    SLIP, RIVAL_DEPTH = INFO["slip_probability"], INFO["adversary_search_depth"]
    print(STAMP)
    nodes = node_table()
    print(table("Task 1a: nodes searched from the same position", ["depth", "Minimax", "Alpha-Beta", "saved %", "MM s", "AB s"],
                [[r["depth"], f"{r['minimax']:,}", f"{r['alphabeta']:,}", r["saved_pct"], r["minimax_s"], r["alphabeta_s"]] for r in nodes]))
    tuning, best_w = tune()
    print(table("Task 1b: weight tuning (30 games, depth 2)", ["goal", "rival", "fuel", "delivered", "wins"],
                [[w["weights"]["goal"], w["weights"]["rival"], w["weights"]["fuel"], w["weights"]["delivered"], f"{w['wins']}/{w['games']}"] for w in tuning]))
    games = [play(i, best_w, depth=4) for i in range(n_games)]
    counts = {k: sum(g["result"] == k for g in games) for k in ("win", "draw", "loss")}
    ci = {k: [round(x, 3) for x in wilson(v, n_games)] for k, v in counts.items()}
    rep = sum(g["replans"] for g in games)
    moves = sum(g["moves"] for g in games)
    print(table(f"Task 1c: {n_games} games vs {INFO['adversary']} (depth {RIVAL_DEPTH}), slip {SLIP}",
                ["result", "count", "rate", "95% CI"],
                [[k, counts[k], ci[k][0], f"[{ci[k][1]}, {ci[k][2]}]"] for k in counts]))
    print(f"replans: {rep} in {moves} vehicle moves ({100 * rep / max(moves, 1):.1f}%)\n{STAMP}")
    return save("task1", {"nodes": nodes, "tuning": tuning, "best_weights": best_w, "games": n_games,
                          "counts": counts, "ci": ci, "replans": rep, "moves": moves,
                          "replan_rate": rep / max(moves, 1), "slip": SLIP, "rival": INFO["adversary"],
                          "rival_depth": RIVAL_DEPTH})


if __name__ == "__main__":
    run()

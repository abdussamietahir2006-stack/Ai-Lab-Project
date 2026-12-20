"""Task 2 - Fleet scheduling as a CSP.

Variable: each parcel p.  Value: (vehicle v, time slot t).
Rules: (a) t inside p's time window; (b) special classes only on capable vehicles;
(c) at most `vehicle_capacity` parcels per vehicle per slot; (d) parcels of one vehicle in one
slot must be within SLOT_BUDGET travel cost of each other (cost() of the OEL planner);
(e) at most `charging_bays` vehicles load at the depot in one slot;
(f) twist rule (fuel limit with charging stations): a vehicle works at most MAX_RUN consecutive
slots, then must spend a slot recharging.
Solvers: backtracking + MRV + forward checking (daily), min-conflicts (stress test).
"""
import math
import random
import time

import numpy as np

from core import DEPOT, FREE, PROJECT, STAMP, dijkstra_from, save, table

P = PROJECT
CLASSES = P["special_parcel_classes"]
MAX_RUN = 4
_DIST = {}            # cell -> Dijkstra cost map (cached)


def make_parcels(n, seed, start_slot=0):
    rng = random.Random(seed)
    cells = [c for c in FREE if c != DEPOT]
    out = []
    for i in range(n):
        cls = "standard" if rng.random() < 0.7 else rng.choice(CLASSES)
        e = rng.randrange(start_slot, P["horizon_slots"] - P["time_window_width_slots"] + 1)
        out.append({"id": i, "cell": rng.choice(cells), "cls": cls,
                    "window": (e, e + P["time_window_width_slots"] - 1)})
    return out


def cost_table(parcels):
    """Pairwise travel cost between parcel cells, one Dijkstra per distinct cell."""
    cells = sorted({p["cell"] for p in parcels})
    for c in cells:
        if c not in _DIST:
            _DIST[c] = dijkstra_from(c)
    dist = _DIST
    # travel cost is asymmetric (entering-cell costs), so the rule uses the slower direction
    return {(a["id"], b["id"]): max(dist[a["cell"]][b["cell"]], dist[b["cell"]][a["cell"]])
            for a in parcels for b in parcels}


class FleetCSP:
    def __init__(self, parcels, caps=None, capacity=None, bays=None, horizon=None, budget=None, down=()):
        self.parcels = {p["id"]: p for p in parcels}
        self.caps = caps or P["vehicle_capabilities"]
        self.cap = capacity or P["vehicle_capacity"]
        self.bays = bays or P["charging_bays"]
        self.H = horizon or P["horizon_slots"]
        self.C = cost_table(parcels)
        vals = sorted(v for k, v in self.C.items() if k[0] < k[1] and np.isfinite(v))
        self.budget = budget or (vals[len(vals) // 2] if vals else 1e9)     # median pair cost
        self.down = set(down)               # (vehicle, slot) unavailable (breakdowns)
        self.dom0 = {pid: [(v, t) for t in range(p["window"][0], min(p["window"][1], self.H - 1) + 1)
                           for v in range(len(self.caps))
                           if p["cls"] in self.caps[v] and (v, t) not in self.down]
                     for pid, p in self.parcels.items()}
        self.assigned = 0

    # ------------------------------------------------------------- constraint checks
    def busy_run(self, busy, v, t):
        """Length of the run of busy slots through t for vehicle v if t were busy."""
        n, s = 1, t - 1
        while (v, s) in busy:
            n, s = n + 1, s - 1
        s = t + 1
        while (v, s) in busy:
            n, s = n + 1, s + 1
        return n

    def conflicts(self, pid, val, bucket, exclude=None):
        """Number of rules broken if pid takes val, given the other parcels in `bucket`."""
        v, t = val
        mates = [q for q in bucket.get(val, ()) if q != exclude and q != pid]
        c = max(0, len(mates) + 1 - self.cap)                                       # (c)
        c += sum(self.C[(pid, q)] > self.budget for q in mates)                      # (d)
        loading = {vv for (vv, tt), qs in bucket.items()
                   if tt == t and vv != v and any(q not in (exclude, pid) for q in qs)}
        c += len(loading) >= self.bays                                               # (e)
        busy = {k for k, qs in bucket.items() if any(q not in (exclude, pid) for q in qs)}
        c += self.busy_run(busy, v, t) > MAX_RUN                                     # (f)
        return c

    # ------------------------------------------------------------- backtracking + MRV + FC
    def backtracking(self, limit=200_000, time_limit=60):
        self.assigned, t0 = 0, time.perf_counter()
        domains = {k: list(v) for k, v in self.dom0.items()}
        if any(not d for d in domains.values()):
            return None, self._stats("Backtracking+MRV+FC", t0, False)
        bucket, assign = {}, {}

        def bt(domains):
            if len(assign) == len(self.parcels):
                return True
            if self.assigned > limit or time.perf_counter() - t0 > time_limit:
                return False
            pid = min((p for p in domains if p not in assign), key=lambda p: (len(domains[p]), p))   # MRV
            for val in sorted(domains[pid], key=lambda x: (len(bucket.get(x, ())) == 0, x[1])):
                self.assigned += 1
                assign[pid] = val
                bucket.setdefault(val, []).append(pid)
                new = {}
                ok = True
                for q, dq in domains.items():                                        # forward checking
                    if q in assign:
                        new[q] = dq
                        continue
                    keep = [x for x in dq if self.conflicts(q, x, bucket) == 0]
                    if not keep:
                        ok = False
                        break
                    new[q] = keep
                if ok and bt(new):
                    return True
                bucket[val].remove(pid)
                if not bucket[val]:
                    del bucket[val]
                del assign[pid]
                if self.assigned > limit or time.perf_counter() - t0 > time_limit:
                    return False
            return False

        found = bt(domains)
        return (dict(assign) if found else None), self._stats("Backtracking+MRV+FC", t0, found)

    # ------------------------------------------------------------- min-conflicts
    def min_conflicts(self, max_steps=50_000, seed=0, time_limit=60):
        rng = random.Random(seed)
        self.assigned, t0 = 0, time.perf_counter()
        if any(not d for d in self.dom0.values()):
            return None, self._stats("Min-conflicts", t0, False)
        assign, bucket = {}, {}
        for pid, dom in self.dom0.items():                           # greedy start
            val = min(dom, key=lambda x: (self.conflicts(pid, x, bucket), rng.random()))
            assign[pid] = val
            bucket.setdefault(val, []).append(pid)
            self.assigned += 1
        best = None
        for step in range(max_steps):
            conflicted = [p for p in assign if self.conflicts(p, assign[p], bucket, exclude=None) > 0]
            if best is None or len(conflicted) < best:
                best = len(conflicted)
            if not conflicted or time.perf_counter() - t0 > time_limit:
                break
            pid = rng.choice(conflicted)
            old = assign[pid]
            bucket[old].remove(pid)
            if not bucket[old]:
                del bucket[old]
            scores = [(self.conflicts(pid, x, bucket), rng.random(), x) for x in self.dom0[pid]]
            val = min(scores)[2]
            assign[pid] = val
            bucket.setdefault(val, []).append(pid)
            self.assigned += 1
        left = sum(self.conflicts(p, assign[p], bucket) > 0 for p in assign)
        st = self._stats("Min-conflicts", t0, left == 0)
        st["conflicted_left"] = left
        return (assign if left == 0 else assign), st

    def _stats(self, name, t0, found):
        return {"method": name, "solved": found, "assignments": self.assigned,
                "seconds": round(time.perf_counter() - t0, 3), "parcels": len(self.parcels)}

    def violations(self, assign):
        """Independent check of a schedule: list of broken rules."""
        bad, bucket = [], {}
        for pid, val in assign.items():
            bucket.setdefault(val, []).append(pid)
        for pid, (v, t) in assign.items():
            p = self.parcels[pid]
            if not p["window"][0] <= t <= p["window"][1]:
                bad.append((pid, "a"))
            if p["cls"] not in self.caps[v]:
                bad.append((pid, "b"))
        for (v, t), qs in bucket.items():
            if len(qs) > self.cap:
                bad.append(((v, t), "c"))
            if any(self.C[(a, b)] > self.budget for a in qs for b in qs if a < b):
                bad.append(((v, t), "d"))
        for t in range(self.H):
            if len({v for (v, tt) in bucket if tt == t}) > self.bays:
                bad.append((t, "e"))
        busy = set(bucket)
        for v in range(len(self.caps)):
            run = 0
            for t in range(self.H):
                run = run + 1 if (v, t) in busy else 0
                if run > MAX_RUN:
                    bad.append(((v, t), "f"))
        return bad


def stress_settings():
    """The stress test keeps every ratio of the daily instance: fleet and bays grow with parcels."""
    k = math.ceil(P["stress_test_parcels"] / P["parcels_per_day"])
    caps = [P["vehicle_capabilities"][i % P["fleet_size"]] for i in range(P["fleet_size"] * k)]
    return caps, P["charging_bays"] * k


RULES = [("a", "Time window", "e_p <= t_p <= l_p", "unary"),
         ("b", "Special parcels", "class_p in caps(v_p)", "unary"),
         ("c", "Capacity", "|{p : (v_p,t_p) = (v,t)}| <= K", "global"),
         ("d", "Travel time", "cost(p,q) <= budget if (v_p,t_p) = (v_q,t_q)", "binary"),
         ("e", "Depot bays", "|{v busy in t}| <= bays", "global"),
         ("f", "Fuel (twist)", "busy run of v <= 4 slots", "global")]


def run():
    print(STAMP)
    daily = make_parcels(P["parcels_per_day"], seed=502890)
    stress = make_parcels(P["stress_test_parcels"], seed=534669)
    caps_s, bays_s = stress_settings()
    rows, out = [], {}
    for name, parcels, kw in (("daily", daily, {}), ("stress", stress, {"caps": caps_s, "bays": bays_s})):
        for method in ("bt", "mc"):
            csp = FleetCSP(parcels, **kw)
            sol, st = csp.backtracking() if method == "bt" else csp.min_conflicts()
            st["violations"] = len(csp.violations(sol)) if sol else None
            st["instance"] = name
            st["budget"] = round(csp.budget, 1)
            rows.append(st)
            if name == "daily" and method == "bt" and sol:
                out["daily_schedule"] = {str(k): v for k, v in sol.items()}
    print(table("Task 2: CSP solvers", ["instance", "method", "parcels", "solved", "assignments", "seconds", "violations"],
                [[r["instance"], r["method"], r["parcels"], r["solved"], f"{r['assignments']:,}", r["seconds"], r["violations"]] for r in rows]))
    return save("task2", {"rows": rows, "rules": RULES, "max_run": MAX_RUN, "stress_fleet": len(caps_s),
                          "stress_bays": bays_s, "daily_parcels": daily, **out})


if __name__ == "__main__":
    run()

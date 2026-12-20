"""Task 4 - LLM dispatcher (Google Gemini, function calling).

The user types a request in plain language; Gemini picks one of four tools and its arguments;
we CHECK the arguments before anything runs (unknown tool, missing or out-of-range values,
values the user never said = invented) and only then execute the tool.

Key: set GEMINI_API_KEY in the environment (model: GEMINI_MODEL, default gemini-2.5-flash).
Without a key the dispatcher falls back to a small keyword parser and says so ("offline").
Gemini is called through its REST API with the standard library, so nothing extra is installed.
"""
import json
import os
import re
import time
import urllib.error
import urllib.request

from core import DEPOT, PROJECT, STAMP, STOPS, plan, save, table

P = PROJECT
FLEET, H = P["fleet_size"], P["horizon_slots"]
ZONES = {"east": (20, 33), "north": (4, 8), "roadworks": (13, 20), "centre": (19, 19), "depot": DEPOT}

TOOLS = [
    {"name": "plan_route",
     "description": f"Plan a delivery route from the depot through delivery stops (numbered 1..{len(STOPS)}). "
                    "Use first_stop when the user wants one stop served first.",
     "parameters": {"type": "OBJECT", "properties": {
         "stops": {"type": "ARRAY", "items": {"type": "INTEGER"}, "description": f"stop numbers 1..{len(STOPS)}; empty = all stops"},
         "first_stop": {"type": "INTEGER", "description": "stop to deliver first (optional)"},
         "risk_aware": {"type": "BOOLEAN", "description": "use risk-aware costs"}}, "required": []}},
    {"name": "simulate",
     "description": "Run the daily simulation for some days with a configuration: C0 planner only, C1 + CSP scheduling, C2 + risk-aware costs.",
     "parameters": {"type": "OBJECT", "properties": {
         "days": {"type": "INTEGER", "description": "1..10"},
         "config": {"type": "STRING", "enum": ["C0", "C1", "C2"]}}, "required": ["days", "config"]}},
    {"name": "reschedule",
     "description": f"Re-run the fleet CSP after a disruption: a broken vehicle (1..{FLEET}) and/or extra rush parcels, from a time slot (0..{H - 1}).",
     "parameters": {"type": "OBJECT", "properties": {
         "broken_vehicle": {"type": "INTEGER", "description": f"vehicle number 1..{FLEET} (optional)"},
         "rush_parcels": {"type": "INTEGER", "description": "number of new rush parcels 0..10"},
         "from_slot": {"type": "INTEGER", "description": f"slot 0..{H - 1}"}}, "required": ["from_slot"]}},
    {"name": "query_risk",
     "description": "Probability of a delivery delay in a zone of the city (Bayesian network).",
     "parameters": {"type": "OBJECT", "properties": {
         "zone": {"type": "STRING", "enum": list(ZONES)},
         "weather": {"type": "STRING", "enum": ["clear", "rain"]},
         "rush_hour": {"type": "BOOLEAN"}}, "required": ["zone"]}},
]
SYSTEM = ("You are the dispatcher of a delivery control tower. Always answer by calling exactly one tool. "
          "Never invent values the user did not give: leave optional arguments out instead. "
          f"The city has {len(STOPS)} stops (1..{len(STOPS)}), {FLEET} vehicles (1..{FLEET}) and slots 0..{H - 1}.")


# ------------------------------------------------------------------ LLM call
def gemini(request, timeout=40):
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not key:
        return None
    model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
    body = {"systemInstruction": {"parts": [{"text": SYSTEM}]},
            "contents": [{"role": "user", "parts": [{"text": request}]}],
            "tools": [{"functionDeclarations": TOOLS}],
            "toolConfig": {"functionCallingConfig": {"mode": "ANY"}}}
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": key})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = json.loads(r.read())
            break
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 503) and attempt < 2:
                time.sleep(4 * (attempt + 1))
                continue
            return {"error": f"HTTP {e.code}: {e.read()[:300].decode(errors='ignore')}"}
        except Exception as e:                       # network trouble
            return {"error": str(e)}
    for part in data.get("candidates", [{}])[0].get("content", {}).get("parts", []):
        if "functionCall" in part:
            return {"tool": part["functionCall"]["name"], "args": part["functionCall"].get("args", {}), "model": model}
    return {"tool": None, "args": {}, "model": model, "text": json.dumps(data)[:300]}


def offline(request):
    """Fallback keyword parser (used only when no Gemini key is set)."""
    t = request.lower()
    nums = [int(x) for x in re.findall(r"\d+", t)]
    if "risk" in t or "danger" in t or "delay" in t:
        zone = next((z for z in ZONES if z in t), "centre")
        return {"tool": "query_risk", "args": {"zone": zone, "weather": "rain" if "rain" in t else "clear",
                                               "rush_hour": "rush" in t or "now" in t}, "model": "offline"}
    if "simulat" in t or "day" in t or "week" in t:
        cfg = next((c for c in ("C0", "C1", "C2") if c.lower() in t), "C2")
        return {"tool": "simulate", "args": {"days": 7 if "week" in t else (nums[0] if nums else 1), "config": cfg}, "model": "offline"}
    if "broke" in t or "breakdown" in t or "reschedul" in t or "rush parcel" in t:
        a = {"from_slot": 0}
        m = re.search(r"vehicle (\d+)", t)
        if m:
            a["broken_vehicle"] = int(m.group(1))
        m = re.search(r"(\d+) (?:new |extra )?(?:rush )?parcels", t)
        if m:
            a["rush_parcels"] = int(m.group(1))
        m = re.search(r"slot (\d+)", t)
        if m:
            a["from_slot"] = int(m.group(1))
        return {"tool": "reschedule", "args": a, "model": "offline"}
    a = {"risk_aware": "risk" in t or "safe" in t}
    m = re.search(r"stop (\d+) first", t)
    if m:
        a["first_stop"] = int(m.group(1))
    return {"tool": "plan_route", "args": a, "model": "offline"}


# ------------------------------------------------------------------ argument checks
def validate(call, request):
    """Return a list of problems. 'invented' = a number the user never wrote."""
    errs, name, a = [], call.get("tool"), call.get("args", {})
    spec = {t["name"]: t for t in TOOLS}.get(name)
    if spec is None:
        return [f"unknown or missing tool: {name}"]
    props = spec["parameters"]["properties"]
    for k in a:
        if k not in props:
            errs.append(f"unknown argument {k}")
    for k in spec["parameters"].get("required", []):
        if k not in a:
            errs.append(f"missing required argument {k}")
    said = set(int(x) for x in re.findall(r"\d+", request))
    words = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "week": 7, "a": 1}
    said |= {v for w, v in words.items() if re.search(rf"\b{w}\b", request.lower())}

    def check_int(k, lo, hi, must_be_said=True):
        if k in a:
            try:
                v = int(a[k])
            except (TypeError, ValueError):
                errs.append(f"{k} is not a number")
                return
            if not lo <= v <= hi:
                errs.append(f"{k}={v} outside {lo}..{hi}")
            elif must_be_said and v not in said:
                errs.append(f"invented value {k}={v}")
    if name == "plan_route":
        for s in a.get("stops", []) or []:
            if not 1 <= int(s) <= len(STOPS):
                errs.append(f"stop {s} does not exist")
            elif int(s) not in said:
                errs.append(f"invented value stop {s}")
        check_int("first_stop", 1, len(STOPS))
    elif name == "simulate":
        check_int("days", 1, 10)
    elif name == "reschedule":
        check_int("broken_vehicle", 1, FLEET)
        check_int("rush_parcels", 0, 10)
        check_int("from_slot", 0, H - 1, must_be_said=False)
    elif name == "query_risk" and a.get("zone") not in ZONES:
        errs.append(f"unknown zone {a.get('zone')}")
    return errs


# ------------------------------------------------------------------ tools
def tool_plan_route(stops=None, first_stop=None, risk_aware=False):
    from task3_risk import risk_map
    idx = [int(s) for s in (stops or range(1, len(STOPS) + 1))]
    risk = risk_map(weather=0, rush=1) if risk_aware else None
    cells = [STOPS[i - 1] for i in idx]
    if first_stop:
        a = plan(DEPOT, [STOPS[int(first_stop) - 1]], risk=risk)
        rest = [c for c in cells if c != STOPS[int(first_stop) - 1]]
        b = plan(STOPS[int(first_stop) - 1], rest, risk=risk)
        res = {"order": a["order"] + b["order"], "path": a["path"] + b["path"][1:], "cost": a["cost"] + b["cost"]}
    else:
        res = plan(DEPOT, cells, risk=risk)
    order = [STOPS.index(c) + 1 for c in res["order"]]
    return {"order": order, "cost": round(res["cost"], 1), "cells": len(res["path"]), "path": res["path"],
            "summary": f"Route depot -> stops {order}, cost {res['cost']:.0f}, {len(res['path'])} cells"
                       + (" (risk-aware)" if risk_aware else "")}


def tool_simulate(days=1, config="C2"):
    from core import ci95
    from task4_system import simulate_day
    rs = [simulate_day(d, config) for d in range(1, int(days) + 1)]
    m = {k: ci95([r[k] for r in rs]) for k in ("on_time", "cost", "intercepts")}
    return {"days": days, "config": config, "on_time": m["on_time"][0], "cost": m["cost"][0], "intercepts": m["intercepts"][0],
            "summary": f"{config} over {days} day(s): on-time {m['on_time'][0]:.1%}, route cost {m['cost'][0]:,.0f}, "
                       f"interceptions {m['intercepts'][0]:.1f}/day"}


def tool_reschedule(from_slot=0, broken_vehicle=None, rush_parcels=0):
    from task2_csp import FleetCSP, make_parcels
    parcels = [p for p in make_parcels(P["parcels_per_day"], seed=1) if p["window"][1] >= int(from_slot)]
    for p in parcels:
        p["window"] = (max(p["window"][0], int(from_slot)), p["window"][1])
    new = make_parcels(int(rush_parcels or 0), seed=99, start_slot=int(from_slot))
    for k, p in enumerate(new):
        p["id"] = 1000 + k
    down = {(int(broken_vehicle) - 1, s) for s in range(int(from_slot), H)} if broken_vehicle else set()
    csp = FleetCSP(parcels + new, down=down)
    sol, st = csp.backtracking(limit=20_000, time_limit=15)
    if sol is None:
        sol, st = csp.min_conflicts(time_limit=15)
    per_v = {f"vehicle {v + 1}": sum(1 for x in (sol or {}).values() if x[0] == v) for v in range(FLEET)}
    return {"solved": st["solved"], "method": st["method"], "assignments": st["assignments"], "per_vehicle": per_v,
            "schedule": sol, "summary": f"{st['method']}: {'solved' if st['solved'] else 'NOT solved'} {len(parcels) + len(new)} parcels "
                                        f"in {st['assignments']} assignments; load {per_v}"}


def tool_query_risk(zone="centre", weather="clear", rush_hour=False):
    from task3_risk import EAST, ROADWORKS, SENSOR, exact, model
    cell = ZONES[zone]
    ev = {"Weather": int(weather == "rain"), "RushHour": int(bool(rush_hour) and cell[1] >= EAST),
          "Roadworks": int(cell in set(ROADWORKS))}
    if cell in set(SENSOR):
        ev["SensorOutage"] = 1
    p = exact(model()[0], "Delay", ev)
    return {"zone": zone, "p_delay": round(p, 3), "evidence": ev,
            "summary": f"P(delay) in the {zone} zone ({weather}{', rush hour' if rush_hour else ''}) = {p:.1%}"}


EXEC = {"plan_route": tool_plan_route, "simulate": tool_simulate, "reschedule": tool_reschedule, "query_risk": tool_query_risk}


def dispatch(request):
    call = gemini(request)
    if call is None:
        call = offline(request)
    if "error" in call:
        return {"request": request, "call": call, "errors": [call["error"]], "result": None}
    errs = validate(call, request)
    hard = [e for e in errs if not e.startswith("invented")]
    result = None
    if not hard:
        args = {k: v for k, v in call["args"].items() if k in {p for t in TOOLS for p in t["parameters"]["properties"]}}
        if any(e.startswith("invented") for e in errs):           # drop invented values, run with the rest
            for e in errs:
                m = re.match(r"invented value (\w+)=", e)
                if m:
                    args.pop(m.group(1), None)
        result = EXEC[call["tool"]](**args)
    return {"request": request, "call": call, "errors": errs, "result": result}


# 10 test requests: (request, expected tool)
TESTS = [("Deliver stop 3 first, then the rest.", "plan_route"),
         ("Is the east corridor risky right now during rush hour?", "query_risk"),
         ("Vehicle 2 broke down at slot 5, please reschedule.", "reschedule"),
         ("Simulate 3 days with the risk-aware configuration.", "simulate"),
         ("Plan a safe route that avoids risky roads.", "plan_route"),
         ("What is the chance of a delay at the roadworks when it rains?", "query_risk"),
         ("Two rush parcels just arrived at slot 4, fit them in.", "reschedule"),
         ("Compare how the plain planner does over one day.", "simulate"),
         ("Send a vehicle to stop 9.", "plan_route"),
         ("Hmm, the north looks bad today, what should I do?", "query_risk")]


def run_tests():
    print(STAMP)
    log = []
    for req, expected in TESTS:
        r = dispatch(req)
        call = r["call"]
        log.append({"request": req, "expected": expected, "tool": call.get("tool"), "args": call.get("args"),
                    "model": call.get("model", "?"), "wrong_tool": call.get("tool") != expected,
                    "invented": [e for e in r["errors"] if e.startswith("invented")],
                    "errors": r["errors"], "result": (r["result"] or {}).get("summary")})
        time.sleep(1)
    print(table("Task 4: dispatcher test (10 requests)", ["#", "expected", "chosen", "args", "problems"],
                [[i + 1, x["expected"], x["tool"], json.dumps(x["args"]), "; ".join(x["errors"]) or "ok"] for i, x in enumerate(log)]))
    wrong = sum(x["wrong_tool"] for x in log)
    inv = sum(bool(x["invented"]) for x in log)
    print(f"model: {log[0]['model']}  wrong tool: {wrong}/10  invented values: {inv}/10\n{STAMP}")
    return save("task4_dispatcher", {"log": log, "wrong_tool": wrong, "invented": inv, "model": log[0]["model"]})


if __name__ == "__main__":
    run_tests()

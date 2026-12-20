"""Session state, viva parameters and cached heavy computation for the dashboard."""
import time

import streamlit as st

import backend as B

VIVA = {  # key: (label, kind, options or (min, max, step))
    "fleet_size": ("Fleet size", "int", (1, 6, 1)),
    "vehicle_capacity": ("Vehicle capacity", "int", (1, 8, 1)),
    "slip_probability": ("Slip probability", "float", (0.0, 0.5, 0.01)),
    "risk_lambda": ("Risk λ", "float", (0.0, 4.0, 0.01)),
    "adversary": ("Rival type", "choice", ["chaser", "blocker", "interceptor"]),
    "adversary_search_depth": ("Rival depth", "int", (1, 8, 1)),
    "parcels_per_day": ("Parcels per day", "int", (10, 90, 1)),
}


def init():
    ss = st.session_state
    ss.setdefault("viva", dict(B.BASE))
    ss.setdefault("day", 1)
    ss.setdefault("slot", 0)
    ss.setdefault("feed", [])
    ss.setdefault("alert", False)
    ss.setdefault("disruption", None)
    ss.setdefault("chat", [])
    ss.setdefault("fails", [])
    ss.setdefault("csp_runs", {})
    ss.setdefault("compare", B.load_result("task4_configs"))
    ss.setdefault("games", None)
    ss.setdefault("weights", dict(B._t1.DEFAULT_W))


def ensure_viva():
    key = vkey()
    if getattr(B, "_applied", None) != key:
        B.apply_viva(st.session_state.viva)
        B._applied = key


def vkey():
    return tuple(sorted(st.session_state.viva.items()))


def clock(slot):
    return f"{8 + int(slot):02d}:00"


def log(tag, text, colour=None, slot=None):
    slot = st.session_state.slot if slot is None else slot
    st.session_state.feed.insert(0, {"t": f"S{slot} · {clock(slot)}", "tag": tag, "text": text,
                                     "col": colour or "#C9A961", "wall": time.strftime("%H:%M:%S")})


# ----------------------------------------------------------------------------- cached computation
@st.cache_data(show_spinner=False, max_entries=24)
def day_run(vk, config, day):
    return B.simulate_day(config, day)


@st.cache_data(show_spinner=False, max_entries=8)
def risk_maps(vk, weather, rush):
    return B.pdelay(weather, rush), B.risk_multiplier(weather, rush)


@st.cache_data(show_spinner=False, max_entries=64)
def marginals(ev_items):
    ev = dict(ev_items)
    out = {}
    for n in B.get_bn()["nodes"]:
        out[n] = float(ev[n]) if n in ev else float(B.exact_query(ev, var=n))
    return out


@st.cache_data(show_spinner=False, max_entries=16)
def convergence(ev_items, sizes=(100, 300, 1_000, 3_000, 10_000, 30_000, 100_000)):
    ev = dict(ev_items)
    exact = float(B.exact_query(ev))
    pts = []
    for n in sizes:
        r = B.rejection_sample(ev, n, seed=7)
        pts.append({"n": n, "p": r["p"], "kept": r["kept"]})
    return exact, pts


@st.cache_data(show_spinner=False, max_entries=16)
def route_pair(vk, start, goals, weather, rush):
    plain = B.plan(start, goals, risk_aware=False)
    risky = B.plan(start, goals, risk_aware=True, weather=weather, rush=rush)
    return plain, risky


@st.cache_data(show_spinner=False, max_entries=8)
def csp(vk, method, instance):
    r = B.solve_csp(method, instance)
    r.pop("csp", None)
    return r


@st.cache_data(show_spinner=False)
def fairness(vk, weather, rush):
    return B.neighbourhood_fairness(weather, rush)


def day_feed(day):
    """Event feed built from the executed day: departures, disruptions, interceptions, late parcels."""
    items = []
    for ev in day["events"]:
        items.append((ev["slot"], 0, "Disruption", f"{ev['event'].replace('_', ' ').title()} (target {ev['target']}) · rescheduling…", "#D14B5A"))
    for rt in day["routes"]:
        t, v = rt["slot"], rt["vehicle"] + 1
        ps = ", ".join(f"P{p}" for p in rt["parcels"][:4]) + ("…" if len(rt["parcels"]) > 4 else "")
        items.append((t, 1, "Dispatch", f"V{v} departs depot with {len(rt['parcels'])} parcels ({ps})", "#C9A961"))
        for c in rt.get("intercepts", []):
            items.append((t, 2, "Rival", f"V{v} intercepted by the rival at {tuple(c)} · +20 cost", "#D14B5A"))
        if rt.get("late"):
            items.append((t, 3, "Late", f"V{v}: {len(rt['late'])} parcel(s) missed their window", "#E0A84C"))
        else:
            items.append((t, 3, "On time", f"V{v} closes slot {t} on time · {rt['time']:.0f} time units", "#3FB68B"))
    items.sort(key=lambda x: (-x[0], -x[1]))
    return [{"t": f"S{s} · {clock(s)}", "tag": tag, "text": txt, "col": col} for s, _, tag, txt, col in items]

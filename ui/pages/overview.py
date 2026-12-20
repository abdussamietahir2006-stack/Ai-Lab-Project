"""Tab 1 · Command Overview: KPI cards, city map and live event feed."""
import numpy as np
import streamlit as st

from ui import components as C
from ui import state as S
from ui import theme as T


def slot_series(day, horizon, pdel):
    on, tot, cost, inter, active, risk = ([0.0] * horizon for _ in range(6))
    for rt in day["routes"]:
        t = rt["slot"]
        n = len(rt["parcels"])
        on[t] += n - len(rt.get("late", []))
        tot[t] += n
        cost[t] += rt["time"]
        inter[t] += len(rt.get("intercepts", []))
        active[t] += 1
        risk[t] = max(risk[t], float(np.mean([pdel[c] for c in rt["path"]])))
    rate = np.array([o / t if t else np.nan for o, t in zip(on, tot)])
    rate = np.where(np.isnan(rate), np.nanmean(rate) if np.isfinite(rate).any() else 0, rate)
    return {"on": rate, "cost": np.cumsum(cost), "inter": np.cumsum(inter), "active": active, "risk": risk}


def render():
    ss = st.session_state
    import backend as B
    inst = B.get_instance()
    T.section("I", "Command Overview", f"Day {ss.day:02d} · risk-aware configuration C2 against the C0 baseline")
    with st.spinner("Simulating the day…"):
        c2 = S.day_run(S.vkey(), "C2", ss.day)
        c0 = S.day_run(S.vkey(), "C0", ss.day)
    rainy = int(c2["weather"] == "rain")
    pdel, mult = S.risk_maps(S.vkey(), rainy, 1)
    ser = slot_series(c2, inst["horizon"], pdel)

    def mean_risk(day):
        return float(np.mean([np.mean([pdel[c] for c in rt["path"]]) for rt in day["routes"]])) if day["routes"] else 0

    k = st.columns(5, gap="medium")
    with k[0]:
        C.kpi("On-time rate", f"{c2['on_time'] * 100:.1f}", "%", (c2["on_time"] - c0["on_time"]) * 100, True, ser["on"])
    with k[1]:
        C.kpi("Total route cost", C.fmt(c2["cost"]), "", (c2["cost"] / c0["cost"] - 1) * 100, False, ser["cost"],
              note="% vs C0 baseline")
    with k[2]:
        C.kpi("Rival interceptions", str(c2["intercepts"]), "", c2["intercepts"] - c0["intercepts"], False, ser["inter"])
    with k[3]:
        active = len({rt["vehicle"] for rt in c2["routes"] if rt["slot"] == ss.slot})
        C.kpi("Active vehicles", f"{active}", f" / {inst['fleet_size']}", None, spark=ser["active"],
              note=f"slot {ss.slot} · {c2['reschedules']} reschedules today")
    with k[4]:
        C.kpi("Mean delay risk", f"{mean_risk(c2) * 100:.1f}", "%", (mean_risk(c2) - mean_risk(c0)) * 100, False, ser["risk"])

    st.write("")
    left, right = st.columns([0.65, 0.35], gap="large")
    with left:
        st.markdown(f'<div class="micro" style="margin-bottom:6px">City map · executed routes · slot {ss.slot} '
                    f'({S.clock(ss.slot)}) · {c2["weather"]} day</div>', unsafe_allow_html=True)
        routes = [r for r in c2["routes"] if r["slot"] == ss.slot]
        ids = {pid for r in routes for pid in r["parcels"]}
        parcels = [p for p in c2["parcel_list"] if p["id"] in ids]
        C.show(C.render_map(inst, routes=routes, risk=mult, parcels=parcels, figsize=(10, 9.4)))
        C.legend([("Vehicle route", T.GOLD, "-"), ("Rival · 7×7 window", T.CRIMSON, "o"), ("Depot", T.GOLD, "o"),
                  ("Standard", T.CLASS_COLOURS["standard"], "d"), ("Cold-chain", T.CLASS_COLOURS["cold_chain"], "d"),
                  ("Hazmat", T.CLASS_COLOURS["hazmat"], "d"), ("Charging ⚡", T.AMBER, "o"), ("Risky road", T.CRIMSON, "-")])
    with right:
        st.markdown('<div class="micro" style="margin-bottom:6px">Live event feed</div>', unsafe_allow_html=True)
        feed = ss.feed + [f for f in S.day_feed(c2) if int(f["t"][1:].split(" ")[0]) <= ss.slot]
        if not feed:
            T.empty("No events yet · advance the slot or trigger a disruption.")
        else:
            body = "".join(f'<div class="item"><div class="t">{f["t"]}</div><div><span class="tag" style="color:{f["col"]}">'
                           f'● {f["tag"]}</span>{f["text"]}</div></div>' for f in feed[:60])
            st.markdown(f'<div class="panel feed">{body}</div>', unsafe_allow_html=True)
        b1, b2 = st.columns(2)
        if b1.button("◀ Previous slot", width="stretch", disabled=ss.slot == 0):
            ss.slot -= 1
            st.rerun()
        if b2.button("Next slot ▶", width="stretch", type="primary", disabled=ss.slot >= inst["horizon"] - 1):
            ss.slot += 1
            st.rerun()

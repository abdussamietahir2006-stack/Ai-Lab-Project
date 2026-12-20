"""Tab 2 · City Map: animated routes, risk heat map, baseline vs risk-aware route, vehicle filter."""
import time

import numpy as np
import streamlit as st

from ui import components as C
from ui import state as S
from ui import theme as T


def render():
    ss = st.session_state
    import backend as B
    inst = B.get_instance()
    T.section("II", "City Map", "Blueprint of the 39 × 39 city · road weight and glow follow the risk multiplier 1 + λ·P(delay)")
    day = S.day_run(S.vkey(), "C2", ss.day)
    rainy = int(day["weather"] == "rain")

    if ss.get("map_slot") != ss.slot:
        ss.map_slot = ss.slot
    if ss.pop("_reset_play", False):
        ss.playback = "❚❚ Pause"
    c = st.columns([2.2, 1, 1, 1.1, 1.4], gap="medium", vertical_alignment="bottom")
    c[0].slider("Time slot", 0, inst["horizon"] - 1, format="S%d", key="map_slot",
                on_change=lambda: ss.__setitem__("slot", ss.map_slot))
    speed = c[1].select_slider("Speed", ["0.5×", "1×", "2×", "4×"], value="2×")
    heat = c[2].toggle("Risk heatmap", value=True)
    compare = c[3].toggle("Baseline vs risk-aware", value=False)
    play = c[4].segmented_control("Playback", ["▶ Play", "❚❚ Pause"], default="❚❚ Pause", key="playback")
    fleet = sorted({r["vehicle"] for r in day["routes"]}) or list(range(inst["fleet_size"]))
    chosen = st.pills("Vehicles", [f"V{v + 1}" for v in fleet], selection_mode="multi",
                      default=[f"V{v + 1}" for v in fleet], key="veh_chips")
    vehicles = {int(x[1:]) - 1 for x in (chosen or [])}

    rush = int(ss.slot in (2, 3, 7, 8))
    pdel, mult = S.risk_maps(S.vkey(), rainy, rush)
    left, right = st.columns([0.7, 0.3], gap="large")
    slot_routes = [r for r in day["routes"] if r["slot"] == ss.slot]
    sched = day["schedule"]
    parcels = [p for p in day["parcel_list"] if p["id"] in {i for r in slot_routes for i in r["parcels"]}]

    base = risky = None
    if compare:
        goals = [p["cell"] for p in parcels][:4] or inst["stops"][:3]
        base, risky = S.route_pair(S.vkey(), inst["depot"], tuple(goals), rainy, 1)

    with right:
        st.markdown(f'<div class="micro">Slot {ss.slot} · {S.clock(ss.slot)}</div>'
                    f'<div class="serif-lg">{"Rush hour" if rush else "Off-peak"} · {day["weather"]}</div>',
                    unsafe_allow_html=True)
        rows = []
        for r in slot_routes:
            if r["vehicle"] in vehicles:
                rows.append([f'<span style="color:{T.VEHICLE_TINTS[r["vehicle"] % 5]}">V{r["vehicle"] + 1}</span>',
                             len(r["parcels"]), len(r["path"]) - 1, f'{r["time"]:.0f}', len(r.get("intercepts", []))])
        if rows:
            C.lux_table(["Vehicle", "Parcels", "Cells", "Time", "Hits"], rows)
        else:
            T.empty("No vehicle leaves the depot in this slot.", "◇")
        if compare and base:
            mb = float(np.mean([mult[c] for c in base["path"]]))
            mr = float(np.mean([mult[c] for c in risky["path"]]))
            st.markdown(f'<div style="margin-top:18px" class="micro">Route comparison</div>', unsafe_allow_html=True)
            C.lux_table(["Route", "Plain cost", "Mean ×risk"],
                        [["<span style='color:#F4EFE6'>- - baseline</span>", C.fmt(base["cost"]), f"{mb:.3f}"],
                         [f"<span style='color:{T.GOLD}'>━ risk-aware</span>", C.fmt(risky["cost"]), f"{mr:.3f}"]])
        C.legend([("Vehicle route", T.GOLD, "-"), ("Rival", T.CRIMSON, "o"), ("Cold-chain", T.CLASS_COLOURS["cold_chain"], "d"),
                  ("Hazmat", T.CLASS_COLOURS["hazmat"], "d"), ("Standard", T.CLASS_COLOURS["standard"], "d"),
                  ("Tunnel", T.GOLD_SOFT, "-"), ("Charging", T.AMBER, "o")])

    with left:
        holder = st.empty()

        def frame(progress, pulse):
            fig = C.render_map(inst, routes=slot_routes, progress=progress, risk=mult, heat=pdel if heat else None,
                               parcels=parcels, vehicles=vehicles, pulse=pulse,
                               baseline=base["path"] if base else None, risk_path=risky["path"] if risky else None,
                               figsize=(10.5, 10.5))
            with holder.container():
                C.show(fig)

        if play == "▶ Play":
            delay = {"0.5×": 0.5, "1×": 0.25, "2×": 0.1, "4×": 0.02}[speed]
            for t in range(ss.slot, inst["horizon"]):
                ss.slot = t
                slot_routes = [r for r in day["routes"] if r["slot"] == t]
                parcels = [p for p in day["parcel_list"] if p["id"] in {i for r in slot_routes for i in r["parcels"]}]
                for i, pr in enumerate(np.linspace(0.05, 1, 10)):
                    frame(pr, (i % 5) / 5)
                    time.sleep(delay)
            ss._reset_play = True
            st.rerun()
        else:
            frame(1.0, 0.35)

"""Tab 4 · Fleet Schedule (Task 2): Gantt, constraint checklist a-f, solver comparison."""
import time

import streamlit as st

from ui import components as C
from ui import state as S
from ui import theme as T

RULES = [("a", "Time window", "e_p ≤ t_p ≤ l_p"), ("b", "Special parcels", "class_p ∈ caps(v_p)"),
         ("c", "Capacity", "parcels per (v,t) ≤ K"), ("d", "Travel time", "pair cost ≤ budget"),
         ("e", "Depot bays", "busy vehicles per slot ≤ bays"), ("f", "Fuel twist", "busy run ≤ 4 slots, then recharge")]


def render():
    ss = st.session_state
    import backend as B
    inst = B.get_instance()
    T.section("IV", "Fleet Schedule", "Task 2 · CSP: variables = parcels, values = (vehicle, slot), constraints a–f")

    resched = ss.csp_runs.get("resched")
    c = st.columns([1.2, 1, 1, 1, 1.6], vertical_alignment="bottom")
    instance = c[0].segmented_control("Instance", ["daily", "stress"], default="daily", key="csp_inst") or "daily"
    run_bt = c[1].button("Run Backtracking", type="primary", width="stretch")
    run_mc = c[2].button("Run Min-Conflicts", width="stretch")
    show_resched = c[3].toggle("Show reschedule", value=bool(resched), disabled=not resched)
    counter = c[4].empty()

    for go, method in ((run_bt, "backtracking"), (run_mc, "min_conflicts")):
        if go:
            with st.spinner(f"Solving the {instance} instance…"):
                r = S.csp(S.vkey(), method, instance)
            ss.csp_runs[(method, instance)] = r
            n = r["stats"]["assignments"]
            for k in range(0, 21):                      # live assignment counter (count-up)
                counter.markdown(f'<div class="micro">Assignments tried</div><div class="big-num" style="font-size:44px">'
                                 f'{int(n * k / 20):,}</div>', unsafe_allow_html=True)
                time.sleep(0.02)
            S.log("CSP", f"{r['stats']['method']} on {instance}: {n:,} assignments in {r['seconds']:.2f} s · "
                  + ("all rules met" if not r["violations"] else f"{len(r['violations'])} violations"), T.EMERALD)

    if show_resched and resched:
        r = resched
        title = resched.get("message", "Reschedule")
    else:
        r = ss.csp_runs.get(("backtracking", instance)) or ss.csp_runs.get(("min_conflicts", instance))
        if r is None:
            r = S.csp(S.vkey(), "backtracking", instance)
            ss.csp_runs[("backtracking", instance)] = r
        title = f"{r['stats']['method']} · {instance} instance"
    counter.markdown(f'<div class="micro">Assignments tried</div><div class="big-num" style="font-size:44px">'
                     f'{r["stats"]["assignments"]:,}</div>', unsafe_allow_html=True)

    left, right = st.columns([0.74, 0.26], gap="large")
    with left:
        st.markdown(f'<div class="micro" style="margin-bottom:4px">{title}</div>', unsafe_allow_html=True)
        down = set()
        ev = r.get("event") if isinstance(r, dict) else None
        if ev and ev["type"] == "vehicle_breakdown":
            down = {(ev["target"], t) for t in range(ev["slot"], inst["horizon"])}
        nv = r["fleet"]
        fig = C.render_gantt(r["schedule"], r["parcels"], nv, inst["horizon"], r["capacity"], r["bays"], down=down,
                             figsize=(13, 1.6 + nv * 1.35))
        C.show(fig)
        C.legend([("Standard", T.CLASS_COLOURS["standard"], "o"), ("Cold-chain", T.CLASS_COLOURS["cold_chain"], "o"),
                  ("Hazmat", T.CLASS_COLOURS["hazmat"], "o"), ("Time window", T.MUTED, "-"),
                  ("Load bar", T.GOLD, "-"), ("Depot over limit", T.CRIMSON, "o")])
    with right:
        bad = {b[1] for b in r["violations"]}
        rows = "".join(
            f'<div class="check"><span class="mark" style="color:{T.CRIMSON if k in bad else T.EMERALD}">{"✗" if k in bad else "✓"}</span>'
            f'<div><div style="color:{T.IVORY}">({k}) {name}</div><div class="mono" style="font-size:11px;color:{T.MUTED}">{f}</div></div></div>'
            for k, name, f in RULES)
        st.markdown(f'<div class="panel"><div class="micro">Constraint checklist</div>{rows}'
                    f'<div class="mono" style="font-size:11.5px;color:{T.MUTED};margin-top:10px">'
                    f'{len(r["schedule"])} parcels · {nv} vehicles · K={r["capacity"]} · bays={r["bays"]} · budget {r["budget"]:.0f}</div></div>',
                    unsafe_allow_html=True)

    st.markdown('<div class="micro" style="margin:8px 0 6px">Backtracking + MRV + FC vs Min-Conflicts</div>', unsafe_allow_html=True)
    saved = {(x["method"], x["instance"]): x for x in B.load_result("task2")["rows"]}
    rows = []
    for inst_name in ("daily", "stress"):
        for mname, key in (("Backtracking+MRV+FC", "backtracking"), ("Min-conflicts", "min_conflicts")):
            live = ss.csp_runs.get((key, inst_name))
            if live:
                st_ = live["stats"]
                rows.append([f"{mname} <span class='badge green'>LIVE</span>", inst_name, live["parcels"].__len__(),
                             f"{st_['assignments']:,}", f"{live['seconds']:.2f} s", len(live["violations"])])
            elif (mname, inst_name) in saved:
                x = saved[(mname, inst_name)]
                rows.append([mname, inst_name, x["parcels"], f"{x['assignments']:,}", f"{x['seconds']:.2f} s", x["violations"]])
    C.lux_table(["Solver", "Instance", "Parcels", "Assignments", "Runtime", "Violations"], rows)

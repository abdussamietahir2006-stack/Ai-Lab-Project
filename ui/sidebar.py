"""Sidebar: instance dossier, Viva Mode, disruption triggers and re-schedule."""
import streamlit as st

import backend as B
from ui import state as S
from ui import theme as T


def _row(k, v):
    return (f'<div style="display:flex;justify-content:space-between;padding:6px 0;border-bottom:1px solid {T.HAIRLINE};'
            f'font-size:12.5px"><span style="color:{T.MUTED}">{k}</span>'
            f'<span class="mono" style="color:{T.IVORY}">{v}</span></div>')


def render():
    ss = st.session_state
    inst = B.get_instance()
    with st.sidebar:
        st.markdown(f'<div style="display:flex;align-items:center;gap:12px;margin-bottom:6px"><div class="ct-mono">CT</div>'
                    f'<div><div class="serif-lg" style="font-size:21px;line-height:1">Control Tower</div>'
                    f'<div class="micro">Instance dossier</div></div></div>', unsafe_allow_html=True)
        changed = B.changed_params()
        rows = [("City seed", inst["id"]), ("Grid", f'{inst["n"]} × {inst["n"]}'),
                ("Fleet size", inst["fleet_size"]), ("Capacity", inst["capacity"]),
                ("Special classes", ", ".join(c.replace("_", "-") for c in inst["special_classes"])),
                ("Parcels / day", inst["parcels_per_day"]), ("Time slots", inst["horizon"]),
                ("Charging bays", inst["bays"]), ("Slip probability", f'{inst["slip"]:.2f}'),
                ("Risk λ", f'{inst["lambda"]:.2f}'), ("Rival", f'{inst["rival"]} · depth {inst["rival_depth"]}'),
                ("BN extra causes", ", ".join(c.replace("_", " ") for c in inst["extra_causes"]))]
        st.markdown("".join(_row(k, v) for k, v in rows), unsafe_allow_html=True)
        if changed:
            st.markdown('<div style="margin-top:8px">' + "".join(
                f'<span class="badge gold">{k} {a} → {b}</span>' for k, (a, b) in changed.items()) + "</div>",
                unsafe_allow_html=True)

        # ------------------------------------------------------------------ viva mode
        st.markdown('<div class="micro" style="margin:22px 0 6px">◆ Viva mode</div>', unsafe_allow_html=True)
        key = st.selectbox("Parameter", list(S.VIVA), format_func=lambda k: S.VIVA[k][0], label_visibility="collapsed")
        label, kind, opt = S.VIVA[key]
        cur = ss.viva[key]
        if kind == "choice":
            val = st.selectbox(label, opt, index=opt.index(cur) if cur in opt else 0)
        elif kind == "int":
            val = st.slider(label, opt[0], opt[1], int(cur), opt[2])
        else:
            val = st.slider(label, float(opt[0]), float(opt[1]), float(cur), float(opt[2]))
        c1, c2 = st.columns(2)
        if c1.button("Re-run system", type="primary", width="stretch"):
            ss.viva[key] = val
            S.ensure_viva()
            ss.csp_runs, ss.games = {}, None
            S.log("Viva", f"{label} set to {val} · system re-run on the new instance", T.GOLD)
            st.toast(f"Re-running with {label} = {val}", icon=":material/tune:")
            st.rerun()
        if c2.button("Reset", width="stretch"):
            ss.viva = dict(B.BASE)
            S.ensure_viva()
            ss.csp_runs, ss.games = {}, None
            S.log("Viva", "Instance restored to the generated parameters", T.MUTED)
            st.rerun()

        # ------------------------------------------------------------------ disruptions
        st.markdown('<div class="micro" style="margin:22px 0 6px">⚡ Trigger disruption</div>', unsafe_allow_html=True)
        for i, ev in enumerate(inst["disruptions"]):
            name = ev["type"].replace("_", " ").title()
            if st.button(f"{name} · slot {ev['slot']}", key=f"dis{i}", width="stretch"):
                with st.spinner("Rescheduling with the CSP…"):
                    r = B.trigger_disruption(i)
                ss.alert, ss.disruption = True, f"Disruption · {name}"
                ss.slot = ev["slot"]
                ss.csp_runs["resched"] = {**r["csp"], "event": ev, "message": r["message"]}
                S.log("Disruption", f"{name} (target {ev['target']}) · {r['message']}", T.CRIMSON, slot=ev["slot"])
                st.toast(f"{name} at slot {ev['slot']} — {r['message']}", icon=":material/bolt:")
                st.rerun()
        c1, c2 = st.columns(2)
        if c1.button("Re-schedule", width="stretch"):
            with st.spinner("Solving…"):
                r = B.solve_csp("backtracking", "daily", from_slot=ss.slot)
            ss.csp_runs["resched"] = {**r, "event": None, "message": f"Re-scheduled from slot {ss.slot}"}
            ok = not r["violations"]
            S.log("Schedule", f"Re-scheduled from slot {ss.slot} · {r['stats']['assignments']} assignments · "
                  + ("all rules met" if ok else f"{len(r['violations'])} clashes"), T.EMERALD if ok else T.AMBER)
            st.toast("Schedule rebuilt", icon=":material/check_circle:")
            st.rerun()
        if c2.button("Clear alert", width="stretch"):
            ss.alert, ss.disruption = False, None
            ss.csp_runs.pop("resched", None)
            st.rerun()

        st.markdown(f'<div class="micro" style="margin:22px 0 6px">Simulated day</div>', unsafe_allow_html=True)
        ss.day = st.number_input("Day", 1, 30, ss.day, label_visibility="collapsed")
        st.markdown(f'<div style="font-size:11px;color:{T.MUTED};margin-top:16px;line-height:1.6">{T.stamp()}</div>',
                    unsafe_allow_html=True)

"""Tab 5 · Risk Lab (Task 3): Bayesian network, live exact inference, explaining away, sampling, route change."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

from ui import components as C
from ui import state as S
from ui import theme as T

EVID = [("Weather", ("clear", "rain")), ("RushHour", ("no", "yes")), ("Roadworks", ("no", "yes")),
        ("SensorOutage", ("no", "yes")), ("Congestion", ("low", "high"))]


def render():
    ss = st.session_state
    import backend as B
    bn = B.get_bn()
    T.section("V", "Risk Lab", "Task 3 · Bayesian network over 6 variables · CPTs estimated from 2,000 simulator runs · "
                               "exact inference with pgmpy, rejection sampling our own")
    t1, t2, t3, t4 = st.tabs(["Live inference", "Explaining away", "Sampling convergence", "Route changed by risk"])

    with t1:
        left, mid, right = st.columns([0.24, 0.46, 0.30], gap="large")
        with left:
            st.markdown('<div class="micro">Evidence</div>', unsafe_allow_html=True)
            ev = {}
            for var, labels in EVID:
                v = st.selectbox(C.BN_NAME[var], ["unknown", *labels], key=f"ev_{var}")
                if v != "unknown":
                    ev[var] = labels.index(v)
        marg = S.marginals(tuple(sorted(ev.items())))
        with mid:
            C.show(C.render_bn(bn["parents"], marg, ev))
        with right:
            p = marg["Delay"]
            st.markdown(f'<div class="panel" style="text-align:center"><div class="micro">P(Delay = late | evidence)</div>'
                        f'{C.gauge(p, "exact · variable elimination", 300)}'
                        f'<div class="mono" style="font-size:11.5px;color:{T.MUTED}">'
                        f'{", ".join(f"{k}={EVID[[e[0] for e in EVID].index(k)][1][v]}" for k, v in ev.items()) or "no evidence"}</div></div>',
                        unsafe_allow_html=True)
            lam = B.get_instance()["lambda"]
            st.markdown(f'<div class="panel"><div class="micro">Edge cost multiplier</div>'
                        f'<div class="big-num" style="font-size:54px">×{1 + lam * p:.3f}</div>'
                        f'<div class="mono" style="font-size:11.5px;color:{T.MUTED}">c · (1 + λ·P) with λ = {lam:.2f}</div></div>',
                        unsafe_allow_html=True)
        st.markdown('<div class="micro" style="margin:6px 0">Conditional probability tables</div>', unsafe_allow_html=True)
        cols = st.columns(3)
        for i, node in enumerate(bn["nodes"]):
            with cols[i % 3].expander(f"{C.BN_NAME[node]}  ·  parents: {', '.join(bn['parents'][node]) or '—'}"):
                ps = bn["parents"][node]
                rows = []
                for key, val in sorted(bn["cpt"][node].items()):
                    lab = " · ".join(f"{p}={bn['labels'][p][s]}" for p, s in zip(ps, key)) or "prior"
                    rows.append([lab, f"{1 - val:.3f}", f"{val:.3f}"])
                C.lux_table(["Parents", bn["labels"][node][0], bn["labels"][node][1]], rows)

    saved = B.load_result("task3")
    with t2:
        q = {x["query"]: x for x in saved["queries"]}
        a = B.exact_query({"Congestion": 1}, var="Roadworks")
        b = B.exact_query({"Congestion": 1, "RushHour": 1}, var="Roadworks")
        c1, c2, c3 = st.columns([0.3, 0.3, 0.4], gap="large")
        c1.markdown(f'<div class="panel"><div class="micro">Before · P(Roadworks | Congestion high)</div><div class="big-num">{a * 100:.1f}%</div>'
                    f'<div style="color:{T.MUTED};font-size:13px">Congestion is observed. Roadworks is one possible cause, so its belief rises above the prior '
                    f'{bn["cpt"]["Roadworks"][()] * 100:.1f}%.</div></div>', unsafe_allow_html=True)
        c2.markdown(f'<div class="panel"><div class="micro">After · P(Roadworks | Congestion high, Rush hour)</div><div class="big-num" style="color:{T.IVORY}">{b * 100:.1f}%</div>'
                    f'<div style="color:{T.MUTED};font-size:13px">Rush hour also explains the congestion, so the network needs roadworks less: '
                    f'belief drops by {(a - b) * 100:.1f} points. This is explaining away.</div></div>', unsafe_allow_html=True)
        with c3:
            prior = bn["cpt"]["Roadworks"][()]
            fig, ax = plt.subplots(figsize=(5.6, 3.2))
            labels = ["prior", "| congestion", "| congestion,\nrush hour"]
            vals = [prior, a, b]
            ax.bar(labels, vals, color=[T.MUTED, T.GOLD, T.IVORY], width=0.5)
            for i, v in enumerate(vals):
                ax.text(i, v + 0.01, f"{v * 100:.1f}%", ha="center", color=T.IVORY, fontsize=9)
            ax.annotate("", xy=(2, b + 0.06), xytext=(1, a + 0.06),
                        arrowprops=dict(arrowstyle="->", color=T.CRIMSON, lw=1.2, connectionstyle="arc3,rad=-0.3"))
            ax.set_ylim(0, max(vals) * 1.4)
            ax.set_title("P(Roadworks = yes)", loc="left", fontsize=9, color=T.MUTED)
            C.show(fig)
        st.markdown('<div class="micro" style="margin:8px 0">All saved queries (exact vs rejection sampling)</div>', unsafe_allow_html=True)
        C.lux_table(["Query", "Exact", "RS 1k", "Error", "RS 100k", "Error", "Kept 100k"],
                    [[x["query"], f"{x['exact']:.4f}", f"{x['rs1k']:.4f}", f"{x['err1k']:.4f}", f"{x['rs100k']:.4f}",
                      f"{x['err100k']:.4f}", f"{x['kept100k']:,}"] for x in saved["queries"]])

    with t3:
        ev = {}
        cc = st.columns(5)
        for i, (var, labels) in enumerate(EVID[:4]):
            v = cc[i].selectbox(C.BN_NAME[var], ["unknown", *labels], index=2 if var == "Weather" else 0, key=f"rs_{var}")
            if v != "unknown":
                ev[var] = labels.index(v)
        with st.spinner("Sampling…"):
            exact, pts = S.convergence(tuple(sorted(ev.items())))
        fig, ax = plt.subplots(figsize=(12, 3.8))
        ns = [p["n"] for p in pts]
        ps = [p["p"] for p in pts]
        se = [np.sqrt(max(p["p"] * (1 - p["p"]), 1e-9) / max(p["kept"], 1)) * 1.96 for p in pts]
        ax.fill_between(ns, np.array(ps) - se, np.array(ps) + se, color=T.GOLD, alpha=0.12)
        ax.plot(ns, ps, color=T.GOLD, marker="o", lw=1.4, label="rejection sampling (ours)")
        ax.axhline(exact, color=T.IVORY, lw=1, ls=(0, (4, 3)), label=f"exact = {exact:.4f}")
        for n, p in zip(ns, ps):
            if n in (1_000, 100_000):
                ax.annotate(f"{n:,}: {p:.4f}", (n, p), xytext=(0, 14), textcoords="offset points", ha="center",
                            fontsize=8, color=T.GOLD, arrowprops=dict(arrowstyle="-", color=T.GOLD_SOFT))
        ax.set_xscale("log")
        ax.set_xlabel("samples drawn")
        ax.set_ylabel("P(Delay | evidence)")
        ax.legend(loc="lower right")
        C.show(fig)
        C.lux_table(["Samples", "Kept", "Estimate", "|Error|"],
                    [[f"{p['n']:,}", f"{p['kept']:,}", f"{p['p']:.4f}", f"{abs(p['p'] - exact):.4f}"] for p in pts])

    with t4:
        inst = B.get_instance()
        ex = saved["example"]
        goal = tuple(ex["goal"])
        pdel, mult = S.risk_maps(S.vkey(), 1, 1)
        plain, risky = S.route_pair(S.vkey(), inst["depot"], (goal,), 1, 1)
        mp = float(np.mean([mult[c] for c in plain["path"]]))
        mr = float(np.mean([mult[c] for c in risky["path"]]))
        rp = sum(B.cost(a, b) * mult[b] for a, b in zip(plain["path"], plain["path"][1:]))
        rr = sum(B.cost(a, b) * mult[b] for a, b in zip(risky["path"], risky["path"][1:]))
        a, b = st.columns(2, gap="large")
        rows = sorted({c[0] for c in plain["path"] + risky["path"]})
        cols_ = sorted({c[1] for c in plain["path"] + risky["path"]})
        focus = ((max(min(rows) - 4, 0), max(min(cols_) - 4, 0)), (min(max(rows) + 4, inst["n"] - 1), min(max(cols_) + 4, inst["n"] - 1)))
        with a:
            st.markdown(f'<div class="micro">Original route · distance only</div>', unsafe_allow_html=True)
            C.show(C.render_map(inst, risk=mult, heat=pdel, baseline=plain["path"], figsize=(6.5, 6.5), focus=focus))
            st.markdown(f'<div class="panel"><span class="badge gold">plain cost {plain["cost"]:,.0f}</span>'
                        f'<span class="badge red">risk-weighted {rp:,.0f}</span><span class="badge gold">mean ×{mp:.3f}</span></div>',
                        unsafe_allow_html=True)
        with b:
            st.markdown(f'<div class="micro">Risk-aware route · c·(1 + λ·P(delay)), rain + rush hour</div>', unsafe_allow_html=True)
            C.show(C.render_map(inst, risk=mult, heat=pdel, risk_path=risky["path"], figsize=(6.5, 6.5), focus=focus))
            st.markdown(f'<div class="panel"><span class="badge gold">plain cost {sum(B.cost(x, y) for x, y in zip(risky["path"], risky["path"][1:])):,.0f}</span>'
                        f'<span class="badge green">risk-weighted {rr:,.0f}</span><span class="badge green">mean ×{mr:.3f}</span></div>',
                        unsafe_allow_html=True)
        st.markdown(f'<div class="banner" style="border-color:{T.GOLD};color:{T.GOLD};background:rgba(201,169,97,.06)">'
                    f'◆ Route to {goal} changes when risk is priced in: mean multiplier ×{mp:.3f} → ×{mr:.3f}, '
                    f'risk-weighted cost {rp:,.0f} → {rr:,.0f}.</div>', unsafe_allow_html=True)
        df = pd.DataFrame({"route": ["plain", "risk-aware"], "cells": [len(plain["path"]), len(risky["path"])],
                           "mean_multiplier": [mp, mr], "risk_weighted_cost": [rp, rr]})
        st.download_button("Export comparison CSV", f"# {T.stamp()}\n" + df.to_csv(index=False), "route_change.csv", "text/csv")

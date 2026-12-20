"""Tab 8 · Ethics & Safeguards: who is affected, safeguards in place, neighbourhood fairness check."""
import matplotlib.pyplot as plt
import numpy as np
import streamlit as st

from ui import components as C
from ui import state as S
from ui import theme as T

AFFECTED = [
    ("Residents of high-risk zones", "A biased risk model can label whole neighbourhoods as “slow”. Risk-aware routing then "
                                     "sends vehicles around them and their parcels arrive later, every day."),
    ("Customers with special parcels", "Cold-chain medicine or hazmat goods mis-scheduled by a confidently wrong dispatcher can "
                                       "spoil or become unsafe."),
    ("Drivers and the public", "A rival or breakdown handled late puts drivers on longer, riskier roads; a hallucinated "
                               "reroute can send them to a closed road."),
    ("Operators", "If the dashboard looks certain when it is not, operators stop checking and over-trust the system."),
]
SAFEGUARDS = [
    ("Argument validation", "Every LLM tool call is checked: known tool, required fields, ranges, and no number the user "
                            "never said. Invalid values are dropped before execution and logged."),
    ("Human override", "The operator can trigger, clear and re-schedule from the sidebar at any time; viva mode re-runs the "
                       "whole system on changed parameters."),
    ("Confidence banner", "Any answer not backed by a valid tool output is marked so it is not acted on blindly."),
    ("Fairness check", "Mean P(delay) per neighbourhood is measured below; a large gap means the model may penalise an area."),
    ("Transparency", "CPTs, search trees, constraint checks and failure logs are all visible and exportable."),
]


def render():
    T.section("VIII", "Ethics & Safeguards", "Who is affected when the risk model is biased or the dispatcher is confidently wrong")
    a, b, c = st.columns([0.34, 0.34, 0.32], gap="large")
    with a:
        body = "".join(f'<div style="padding:11px 0;border-bottom:1px solid {T.HAIRLINE}"><div style="color:{T.GOLD};font-size:14px">◆ {t}</div>'
                       f'<div style="color:{T.MUTED};font-size:13px;margin-top:3px;line-height:1.5">{d}</div></div>' for t, d in AFFECTED)
        st.markdown(f'<div class="panel"><h4>Who is affected</h4>{body}</div>', unsafe_allow_html=True)
    with b:
        body = "".join(f'<div style="padding:11px 0;border-bottom:1px solid {T.HAIRLINE}"><div style="color:{T.IVORY};font-size:14px">'
                       f'<span style="color:{T.EMERALD}">✓</span> {t}</div>'
                       f'<div style="color:{T.MUTED};font-size:13px;margin-top:3px;line-height:1.5">{d}</div></div>' for t, d in SAFEGUARDS)
        st.markdown(f'<div class="panel"><h4>Safeguards in place</h4>{body}</div>', unsafe_allow_html=True)
    with c:
        st.markdown('<div class="micro">Fairness · mean P(delay) per neighbourhood</div>', unsafe_allow_html=True)
        cond = st.segmented_control("Conditions", ["clear · off-peak", "rain · rush hour"], default="rain · rush hour",
                                    key="fair_cond") or "rain · rush hour"
        w, r = (1, 1) if cond.startswith("rain") else (0, 0)
        f = S.fairness(S.vkey(), w, r)
        fig, ax = plt.subplots(figsize=(4.8, 3.6))
        names, vals = list(f), [f[k] for k in f]
        mean = float(np.mean(vals))
        cols = [T.CRIMSON if v > mean * 1.15 else (T.AMBER if v > mean * 1.05 else T.EMERALD) for v in vals]
        ax.barh(names, vals, color=cols, height=0.5)
        ax.axvline(mean, color=T.IVORY, lw=0.9, ls=(0, (3, 3)))
        for i, v in enumerate(vals):
            ax.text(v + 0.01, i, f"{v * 100:.1f}%", va="center", fontsize=8.5, color=T.IVORY)
        ax.set_xlim(0, max(vals) * 1.3)
        ax.invert_yaxis()
        ax.set_xlabel("mean P(delay)")
        C.show(fig)
        gap = (max(vals) - min(vals)) * 100
        st.markdown(f'<div class="panel" style="padding:14px 18px"><div class="micro">Largest gap</div>'
                    f'<div class="big-num" style="font-size:48px;color:{T.CRIMSON if gap > 10 else T.GOLD}">{gap:.1f} pts</div>'
                    f'<div style="color:{T.MUTED};font-size:12.5px">{max(f, key=f.get)} vs {min(f, key=f.get)}. The gap comes from where '
                    f'roadworks and sensor outages sit in the simulator, so it reflects data, not people. It is still audited, because '
                    f'routing around an area shifts delay onto its residents.</div></div>', unsafe_allow_html=True)

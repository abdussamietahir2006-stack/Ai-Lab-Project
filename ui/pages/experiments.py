"""Tab 7 · Experiments (Task 4): C0 / C1 / C2 over N days, mean ± 95% CI, forest plot, CSV export."""
import pandas as pd
import streamlit as st

from ui import components as C
from ui import theme as T

DESC = {"C0": "Plain planner · greedy schedule · no risk", "C1": "CSP schedule · plain A* routes",
        "C2": "CSP schedule · risk-aware routes c·(1+λP)"}


def render():
    ss = st.session_state
    import backend as B
    T.section("VII", "Experiments", "Task 4 · three configurations on the same days, weather and disruptions · mean ± 95% t-interval")
    c = st.columns([1, 1.3, 3], vertical_alignment="bottom")
    days = c[0].number_input("Days", 2, 30, 10)
    if c[1].button(f"Run {days} days × 3 configs", type="primary", width="stretch"):
        bar = st.progress(0.0, text="Starting…")
        ss.compare = B.compare(int(days), progress=lambda f, t: bar.progress(f, text=f"Simulating {t} · {f * 100:.0f}%"))
        ss.compare_live = True
        bar.empty()
        st.toast("Experiment finished", icon=":material/check_circle:")
    res = ss.compare
    if not res:
        T.empty("No experiment yet · press Run.")
        return
    c[2].markdown(f'<div class="mono" style="color:{T.MUTED};font-size:12px">{res["days"]} days per configuration · '
                  f'{"live run" if ss.get("compare_live") else "saved run (run_all.py)"}</div>',
                  unsafe_allow_html=True)

    S = res["summary"]
    C.show(C.forest(S))
    rows = []
    for s in S:
        rows.append([f'<b style="color:{T.GOLD if s["config"] == "C2" else T.IVORY}">{s["config"]}</b> '
                     f'<span style="color:{T.MUTED};font-family:Inter;font-size:12px">{DESC[s["config"]]}</span>',
                     f'{s["on_time_mean"] * 100:.1f}% ± {s["on_time_ci"] * 100:.1f}', f'{s["cost_mean"]:,.0f} ± {s["cost_ci"]:,.0f}',
                     f'{s["intercepts_mean"]:.2f} ± {s["intercepts_ci"]:.2f}'])
    C.lux_table(["Configuration", "On-time rate", "Total route cost", "Rival interceptions"], rows)
    df = pd.DataFrame([{"config": c_, "day": i + 1, "on_time": d["on_time"], "cost": float(d["cost"]), "intercepts": d["intercepts"],
                        "reschedules": d.get("reschedules"), "weather": d.get("weather")}
                       for c_, ds in res["per_day"].items() for i, d in enumerate(ds)])
    summ = pd.DataFrame(S)
    st.write("")
    a, b = st.columns(2)
    a.download_button("Download per-day results CSV", f"# {T.stamp()}\n" + df.to_csv(index=False), "experiments_per_day.csv",
                      "text/csv", width="stretch")
    b.download_button("Download summary CSV", f"# {T.stamp()}\n" + summ.to_csv(index=False), "experiments_summary.csv",
                      "text/csv", width="stretch")
    with st.expander("Per-day table"):
        st.dataframe(df, hide_index=True)

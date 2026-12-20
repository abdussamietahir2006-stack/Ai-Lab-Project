"""Tab 6 · Dispatcher (Task 4): LLM chat with a tool-call inspector, validation badges and a failure log."""
import json
import re

import pandas as pd
import streamlit as st

from ui import components as C
from ui import state as S
from ui import theme as T

CHIPS = ["Deliver stop 3 first", "Is the east corridor risky now?", "Vehicle 2 broke down at slot 5, reschedule",
         "Simulate 3 days with C2", "Plan a safe route avoiding risky roads", "Chance of delay at roadworks in rain?",
         "Two rush parcels arrived at slot 4", "Compare the plain planner over one day", "Send a vehicle to stop 9",
         "The north looks bad today, what now?"]
EXPECTED = {"stop 3": "plan_route", "east corridor": "query_risk", "broke down": "reschedule", "simulate": "simulate",
            "safe route": "plan_route", "roadworks": "query_risk", "rush parcels": "reschedule", "compare": "simulate",
            "stop 9": "plan_route", "north": "query_risk"}


def _expected(text):
    t = text.lower()
    return next((tool for k, tool in EXPECTED.items() if k in t), None)


def _clean(x):
    if isinstance(x, dict):
        return {k: _clean(v) for k, v in x.items() if k not in ("path", "schedule")}
    if isinstance(x, (list, tuple)):
        return [_clean(v) for v in x[:12]]
    try:
        import numpy as np
        if isinstance(x, np.generic):
            return x.item()
    except Exception:
        pass
    return x


def _answer(res):
    r = res.get("result")
    if isinstance(r, dict):
        if r.get("summary"):
            return r["summary"]
        if "order" in r:
            return f"Route planned: stops {' → '.join(map(str, r['order']))}, cost {float(r['cost']):,.0f} over {r.get('cells', len(r.get('path', [])))} cells."
        if "per_vehicle" in r:
            pv = ", ".join(f"{k}: {v}" for k, v in r["per_vehicle"].items())
            return f"Rescheduled with {r.get('method')} ({r.get('assignments', 0):,} assignments). Load per vehicle — {pv}."
    return None


def _run(text):
    import backend as B
    ss = st.session_state
    res = B.dispatch(text)
    call = res.get("call") or {}
    exp = _expected(text)
    errs = [str(e) for e in res.get("errors", [])]
    badges = []
    if exp and call.get("tool") != exp:
        badges.append("WRONG TOOL")
    if any("invent" in e.lower() for e in errs):
        badges.append("HALLUCINATED ARG")
    m = re.search(r"stop (\d+)", text.lower())
    if m and int(m.group(1)) > len(B.get_instance()["stops"]):
        badges.append("HALLUCINATED ARG")
        errs.append(f"stop {m.group(1)} does not exist (city has {len(B.get_instance()['stops'])} stops)")
    entry = {"user": text, "tool": call.get("tool"), "args": call.get("args"), "model": call.get("model"),
             "errors": errs, "badges": sorted(set(badges)), "result": _clean(res.get("result")), "answer": _answer(res),
             "expected": exp}
    ss.chat.append(entry)
    for b in entry["badges"]:
        ss.fails.append({"request": text, "flag": b, "tool": entry["tool"], "expected": exp,
                         "args": json.dumps(entry["args"], default=str), "detail": "; ".join(errs) or "-", "model": entry["model"]})
    S.log("Dispatcher", f"“{text}” → {entry['tool']} " + (" ".join(f"[{b}]" for b in entry["badges"]) or "✓"),
          T.CRIMSON if entry["badges"] else T.GOLD)


def render():
    ss = st.session_state
    import backend as B
    T.section("VI", "Dispatcher", "Task 4 · natural-language requests → one of four tools · every argument validated before execution")
    mode = B.llm_mode()
    st.markdown(f'<span class="pill {"gold" if "Gemini" in mode else "alert"}"><span class="dot"></span>{mode}</span>',
                unsafe_allow_html=True)
    st.write("")
    chips = st.pills("Quick prompts", CHIPS, selection_mode="single", key="chip", label_visibility="collapsed")
    if chips and ss.get("_last_chip") != chips:
        ss._last_chip = chips
        with st.spinner("Dispatching…"):
            _run(chips)
    elif not chips:
        ss._last_chip = None

    left, right = st.columns([0.6, 0.4], gap="large")
    with left:
        if not ss.chat:
            T.empty("Ask the control tower anything · or pick a quick prompt above.", "◇")
        for e in ss.chat[-12:]:
            st.markdown(f'<div class="chat-user">{e["user"]}</div>', unsafe_allow_html=True)
            badges = "".join(f'<span class="badge red">{b}</span>' for b in e["badges"]) or '<span class="badge green">✓ VALID</span>'
            ans = e["answer"] or "I could not ground an answer in a tool output."
            st.markdown(f'<div class="chat-bot"><div class="micro" style="margin-bottom:4px">Control tower · {e["tool"] or "no tool"}</div>'
                        f'{ans}<div style="margin-top:8px">{badges}</div></div>', unsafe_allow_html=True)
            if not e["answer"] or e["errors"]:
                st.markdown('<div class="banner">⚠ Confidence · this answer is not fully backed by a valid tool output. Check before acting.</div>',
                            unsafe_allow_html=True)
        prompt = st.chat_input("Ask the dispatcher · e.g. “reroute vehicle 1 around the roadworks”")
        if prompt:
            with st.spinner("Dispatching…"):
                _run(prompt)
            st.rerun()
    with right:
        st.markdown('<div class="micro">Tool call inspector · latest</div>', unsafe_allow_html=True)
        if ss.chat:
            e = ss.chat[-1]
            ok = not e["badges"] and not e["errors"]
            val = f'<span style="color:{T.EMERALD}">✓ valid</span>' if ok else \
                  f'<span style="color:{T.CRIMSON}">✗ rejected: {"; ".join(e["errors"]) or ", ".join(e["badges"])}</span>'
            out = json.dumps(e["result"], default=str, indent=1)[:900]
            st.markdown(f'<div class="inspector"><span class="k">tool      </span>{e["tool"]}\n'
                        f'<span class="k">expected  </span>{e["expected"] or "—"}\n'
                        f'<span class="k">model     </span>{e["model"]}\n'
                        f'<span class="k">arguments </span>{json.dumps(e["args"], default=str)}\n'
                        f'<span class="k">validation</span> {val}\n'
                        f'<span class="k">output    </span>\n{out}</div>', unsafe_allow_html=True)
        else:
            T.empty("The raw tool call appears here.")
        st.markdown('<div class="micro" style="margin-top:8px">Failure log</div>', unsafe_allow_html=True)
        if ss.fails:
            df = pd.DataFrame(ss.fails)
            st.dataframe(df, hide_index=True, height=220)
            st.download_button("Export failure log CSV", f"# {T.stamp()}\n" + df.to_csv(index=False), "failure_log.csv", "text/csv")
        else:
            T.empty("No failures logged yet.", "✓")
        if st.button("Run the 10 test requests", width="stretch", type="primary"):
            bar = st.progress(0.0)
            for i, c in enumerate(CHIPS):
                _run(c)
                bar.progress((i + 1) / len(CHIPS))
            st.rerun()
        saved = B.load_result("task4_dispatcher")
        if saved:
            st.markdown(f'<div class="mono" style="font-size:11.5px;color:{T.MUTED};margin-top:8px">Saved test run ({saved["model"]}): '
                        f'wrong tool {saved["wrong_tool"]}/10 · invented values {saved["invented"]}/10</div>', unsafe_allow_html=True)

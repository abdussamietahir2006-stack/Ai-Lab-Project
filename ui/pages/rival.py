"""Tab 3 · Rival Arena (Task 1): 7x7 game, Alpha-Beta search-tree preview, node counts, weights, 30+ games."""
import matplotlib.pyplot as plt
import numpy as np
import streamlit as st

from ui import components as C
from ui import theme as T


def _new_game(seed):
    import backend as B
    b, s = B.game_board(seed)
    st.session_state.game = {"seed": seed, "board": b, "state": s, "trail": [s[0]], "log": [], "rng": B.rng(seed * 7 + 1),
                             "result": None, "nodes": 0, "slips": 0}


def _step(depth):
    import backend as B
    g = st.session_state.game
    if g["result"]:
        return
    s, info = B.game_step(g["board"], g["state"], depth, st.session_state.weights, g["rng"])
    g["state"], g["nodes"] = s, g["nodes"] + info["nodes"]
    g["trail"].append(s[0])
    g["slips"] += info["slipped"]
    g["log"].insert(0, f"move {len(g['trail']) - 1:>2} · V→{s[0]} R→{s[1]} · {info['nodes']} nodes"
                       + (" · SLIP → replan" if info["slipped"] else ""))
    t = info["terminal"]
    if t or len(g["trail"]) > 60:
        g["result"] = "win" if t == 1 else ("loss" if t == -1 else "draw")


def render():
    ss = st.session_state
    import backend as B
    inst = B.get_instance()
    T.section("III", "Rival Arena", f"Task 1 · Minimax and Alpha-Beta vs a {inst['rival']} rival (depth {inst['rival_depth']}) · "
                                    f"slip {inst['slip']:.2f}")
    if ss.get("game") is None:
        _new_game(3)
    g = ss.game

    left, mid, right = st.columns([0.36, 0.34, 0.30], gap="large")
    with right:
        st.markdown('<div class="micro">Evaluation weights · 4 features</div>', unsafe_allow_html=True)
        w = ss.weights
        for k, lab, mx in (("goal", "Distance to parcel", 20.0), ("rival", "Distance to rival", 10.0),
                           ("fuel", "Fuel left", 3.0), ("delivered", "Delivered", 120.0)):
            w[k] = st.slider(lab, 0.0, mx, float(w[k]), mx / 40, key=f"w_{k}")
        fig, ax = plt.subplots(figsize=(4.4, 1.9))
        names = ["goal", "rival", "fuel", "delivered"]
        norm = [w[k] / mx for k, mx in zip(names, (20, 10, 3, 120))]
        ax.barh(names, norm, color=T.GOLD, height=0.42)
        ax.barh(names, [1] * 4, color=T.HAIRLINE, height=0.42, zorder=0)
        for i, k in enumerate(names):
            ax.text(1.02, i, f"{w[k]:g}", va="center", fontsize=8, color=T.IVORY, family="DejaVu Sans Mono")
        ax.set_xlim(0, 1.18)
        ax.set_xticks([])
        ax.invert_yaxis()
        ax.grid(False)
        C.show(fig)
        depth = st.slider("Our search depth", 1, 6, 4, key="our_depth")

    with left:
        b1, b2, b3, b4 = st.columns(4)
        if b1.button("New", width="stretch"):
            _new_game(int(np.random.randint(0, 10_000)))
            st.rerun()
        if b2.button("Step", width="stretch", type="primary"):
            _step(depth)
        auto = b3.button("Auto", width="stretch")
        if b4.button("Reset", width="stretch"):
            _new_game(g["seed"])
            st.rerun()
        holder = st.empty()
        if auto:
            import time
            while not ss.game["result"]:
                _step(depth)
                with holder.container():
                    C.show(C.render_board(ss.game["board"], ss.game["state"], ss.game["trail"], pulse=(len(ss.game["trail"]) % 4) / 4))
                time.sleep(0.12)
        g = ss.game
        with holder.container():
            C.show(C.render_board(g["board"], g["state"], g["trail"], pulse=0.3))
        res = g["result"]
        col = {"win": T.EMERALD, "loss": T.CRIMSON, "draw": T.AMBER}.get(res, T.GOLD)
        st.markdown(f'<div class="panel" style="padding:14px 18px"><span class="pill" style="color:{col};border-color:{col}">'
                    f'<span class="dot"></span>{(res or "in play").upper()}</span>&nbsp; '
                    f'<span class="mono" style="color:{T.MUTED};font-size:12px">seed {g["seed"]} · moves {len(g["trail"]) - 1} · '
                    f'nodes {g["nodes"]:,} · slips {g["slips"]}</span></div>', unsafe_allow_html=True)

    with mid:
        st.markdown('<div class="micro">Alpha-Beta tree for the current move · top 2 plies · pruned branches struck</div>',
                    unsafe_allow_html=True)
        if g["result"]:
            T.empty("Game over · press New for another board.")
        else:
            tree = B.search_tree(g["board"], g["state"], ss.weights, depth=max(depth, 2))
            C.show(C.render_tree(tree))
            pruned = sum(ch["pruned"] for m in tree for ch in m["children"])
            total = sum(len(m["children"]) for m in tree)
            st.markdown(f'<div class="mono" style="font-size:12px;color:{T.MUTED}">{pruned} of {total} rival replies pruned at ply 2</div>',
                        unsafe_allow_html=True)
        st.markdown('<div class="micro" style="margin-top:12px">Move log</div>', unsafe_allow_html=True)
        st.markdown('<div class="inspector" style="max-height:170px;overflow:auto">' + ("<br>".join(g["log"][:40]) or "—") + "</div>",
                    unsafe_allow_html=True)

    st.write("")
    a, b, c = st.columns([0.36, 0.34, 0.30], gap="large")
    saved = B.load_result("task1")
    with a:
        st.markdown('<div class="micro">Nodes searched per depth · log scale</div>', unsafe_allow_html=True)
        nodes = saved["nodes"]
        fig, ax = plt.subplots(figsize=(5.2, 3.2))
        d = np.array([n["depth"] for n in nodes])
        ax.bar(d - 0.19, [n["minimax"] for n in nodes], 0.36, color=T.MUTED, label="Minimax")
        ax.bar(d + 0.19, [n["alphabeta"] for n in nodes], 0.36, color=T.GOLD, label="Alpha-Beta")
        for n in nodes:
            ax.text(n["depth"] + 0.19, n["alphabeta"] * 1.15, f"-{n['saved_pct']:.0f}%", ha="center", fontsize=7, color=T.GOLD)
        ax.set_yscale("log")
        ax.set_xlabel("depth")
        ax.legend(loc="upper left", fontsize=8)
        C.show(fig)
    with b:
        st.markdown('<div class="micro">Results vs rival · 95% Wilson CI</div>', unsafe_allow_html=True)
        res = ss.games or saved
        n = res["n"] if "n" in res else res["games"]
        fig, ax = plt.subplots(figsize=(5.0, 3.2))
        keys = ["win", "draw", "loss"]
        cols = [T.EMERALD, T.AMBER, T.CRIMSON]
        p = [res["counts"][k] / n for k in keys]
        lo = [p[i] - res["ci"][k][1] if isinstance(res["ci"][k], (list, tuple)) and len(res["ci"][k]) == 3 else p[i] - res["ci"][k][0]
              for i, k in enumerate(keys)]
        hi = [(res["ci"][k][2] if len(res["ci"][k]) == 3 else res["ci"][k][1]) - p[i] for i, k in enumerate(keys)]
        ax.bar(keys, p, color=cols, width=0.5, alpha=0.9)
        ax.errorbar(keys, p, yerr=[np.maximum(lo, 0), np.maximum(hi, 0)], fmt="none", ecolor=T.IVORY, capsize=5, lw=1)
        for i, k in enumerate(keys):
            ax.text(i, p[i] + hi[i] + 0.03, f"{res['counts'][k]}/{n}", ha="center", fontsize=9, color=T.IVORY)
        ax.set_ylim(0, 1)
        ax.set_ylabel("share of games")
        C.show(fig)
    with c:
        rate = res["replans"] / max(res["moves"], 1)
        st.markdown(f'<div class="panel"><div class="micro">Replans after slip</div><div class="big-num">{res["replans"]}</div>'
                    f'<div class="mono" style="color:{T.MUTED};font-size:12px">{res["moves"]} moves · replan rate {rate * 100:.1f}%</div></div>',
                    unsafe_allow_html=True)
        ng = st.slider("Games", 30, 60, 30, 5, key="n_games")
        if st.button(f"Run {ng} games with these weights", width="stretch", type="primary"):
            bar = st.progress(0.0, text="Playing…")
            ss.games = B.run_game(ng, depth=depth, weights=ss.weights, progress=lambda f: bar.progress(f, text=f"Playing… {f * 100:.0f}%"))
            bar.empty()
            st.rerun()
        st.markdown(f'<div style="font-size:11.5px;color:{T.MUTED}">{"Live run" if ss.games else "Saved run (run_all.py)"} · '
                    f'depth {depth if ss.games else 4}</div>', unsafe_allow_html=True)

"""Reusable dashboard components: KPI cards, status pill, gauge, map renderer, Gantt, forest plot,
Bayesian-network graph, rival board and search-tree preview. Every matplotlib figure is stamped."""
import io

import matplotlib.pyplot as plt
import numpy as np
import streamlit as st
from matplotlib.collections import LineCollection, PatchCollection
from matplotlib.colors import LinearSegmentedColormap, to_rgba
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, Rectangle
from matplotlib.path import Path as MPath

from ui import theme as T

HEAT = LinearSegmentedColormap.from_list("lux_heat", [T.OBSIDIAN, "#3A2F1F", T.AMBER, T.CRIMSON])
BOLT = MPath([(0.1, 1), (-0.45, -0.05), (0.0, -0.05), (-0.15, -1), (0.45, 0.15), (0.0, 0.15), (0.1, 1)])


# ----------------------------------------------------------------------------- helpers
def show(fig):
    T.burn_stamp(fig)
    st.pyplot(fig, width="stretch")
    plt.close(fig)


def png(fig):
    T.burn_stamp(fig)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=170, bbox_inches="tight")
    plt.close(fig)
    return buf.getvalue()


def html(s):
    st.markdown(s, unsafe_allow_html=True)


def fmt(x, d=0):
    return f"{x:,.{d}f}"


# ----------------------------------------------------------------------------- small widgets
def status_pill(alert, text=None):
    cls = "alert" if alert else "ok"
    text = text or ("Disruption active" if alert else "System nominal")
    return f'<span class="pill {cls}"><span class="dot"></span>{text}</span>'


def sparkline(values, colour=T.GOLD, w=220, h=38):
    v = np.asarray(values, float)
    if len(v) < 2:
        return ""
    lo, hi = v.min(), v.max()
    span = hi - lo or 1
    pts = [(i * (w - 4) / (len(v) - 1) + 2, h - 4 - (x - lo) / span * (h - 10)) for i, x in enumerate(v)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    area = f"2,{h} " + line + f" {w - 2},{h}"
    gid = f"g{abs(hash((tuple(v), colour))) % 10**8}"
    return (f'<svg width="100%" height="{h}" viewBox="0 0 {w} {h}" preserveAspectRatio="none">'
            f'<defs><linearGradient id="{gid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{colour}" stop-opacity=".28"/>'
            f'<stop offset="1" stop-color="{colour}" stop-opacity="0"/></linearGradient></defs>'
            f'<polygon points="{area}" fill="url(#{gid})"/>'
            f'<polyline points="{line}" fill="none" stroke="{colour}" stroke-width="1.4"/>'
            f'<circle cx="{pts[-1][0]:.1f}" cy="{pts[-1][1]:.1f}" r="2.6" fill="{colour}"/></svg>')


def kpi(label, value, unit="", delta=None, good_up=True, spark=None, note="vs C0 baseline"):
    if delta is None:
        d = f'<div class="delta flat">{note}</div>'
    else:
        up = delta >= 0
        cls = "flat" if abs(delta) < 1e-9 else ("up" if up == good_up else "down")
        d = f'<div class="delta {cls}">{"▲" if up else "▼"} {abs(delta):,.1f}{"%" if unit == "%" else ""} {note}</div>'
    html(f'<div class="kpi"><div class="micro">{label}</div><div class="value">{value}<small>{unit}</small></div>{d}'
         f'{sparkline(spark) if spark is not None else ""}</div>')


def gauge(p, label="P(delay)", size=260):
    """Half-ring gauge drawn in SVG, coloured by risk band."""
    p = float(min(max(p, 0), 1))
    col = T.EMERALD if p < 0.35 else (T.AMBER if p < 0.6 else T.CRIMSON)
    r, cx, cy = 100, 120, 118
    import math
    a = math.pi * (1 - p)
    x, y = cx + r * math.cos(a), cy - r * math.sin(a)
    ticks = "".join(
        f'<line x1="{cx + (r + 8) * math.cos(math.pi * (1 - t / 10)):.1f}" y1="{cy - (r + 8) * math.sin(math.pi * (1 - t / 10)):.1f}" '
        f'x2="{cx + (r + 14) * math.cos(math.pi * (1 - t / 10)):.1f}" y2="{cy - (r + 14) * math.sin(math.pi * (1 - t / 10)):.1f}" '
        f'stroke="{T.GOLD_SOFT}" stroke-width="1"/>' for t in range(11))
    return (f'<svg width="{size}" height="{size * 0.6:.0f}" viewBox="0 0 240 150">'
            f'<path d="M {cx - r} {cy} A {r} {r} 0 0 1 {cx + r} {cy}" fill="none" stroke="{T.HAIRLINE}" stroke-width="10" stroke-linecap="round"/>'
            f'<path d="M {cx - r} {cy} A {r} {r} 0 0 1 {x:.1f} {y:.1f}" fill="none" stroke="{col}" stroke-width="10" stroke-linecap="round"/>'
            f'{ticks}<circle cx="{x:.1f}" cy="{y:.1f}" r="6" fill="{T.OBSIDIAN}" stroke="{col}" stroke-width="2"/>'
            f'<text x="{cx}" y="{cy - 22}" text-anchor="middle" font-family="Cormorant Garamond, serif" font-size="46" fill="{T.IVORY}">{p * 100:.1f}%</text>'
            f'<text x="{cx}" y="{cy + 22}" text-anchor="middle" font-family="Inter, sans-serif" font-size="9" letter-spacing="2" fill="{T.MUTED}">{label.upper()}</text></svg>')


def lux_table(headers, rows, first_left=True):
    head = "".join(f"<th>{h}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    html(f'<table class="lux"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>')


def legend(items):
    html('<div class="legend-row">' + "".join(
        f'<span><i style="background:{c};{"transform:rotate(45deg);" if shape == "d" else ""}'
        f'{"border-radius:50%;" if shape == "o" else ""}{"height:2px;width:18px;" if shape == "-" else ""}"></i>{t}</span>'
        for t, c, shape in items) + "</div>")


# ----------------------------------------------------------------------------- city map
def _rc(cell):
    return cell[1], cell[0]


def render_map(inst, routes=(), progress=1.0, risk=None, heat=None, parcels=(), rival=None, show_window=True,
               baseline=None, risk_path=None, pulse=0.0, vehicles=None, figsize=(10, 10), title=None, focus=None):
    """Blueprint-style city map. routes: [{'vehicle','path','parcels'}]; progress 0..1 animates the routes."""
    g, n = inst["grid"], inst["n"]
    fig, ax = plt.subplots(figsize=figsize)
    fig.patch.set_facecolor(T.OBSIDIAN)
    ax.set_facecolor("#0D0E12")
    ax.set_xlim(-0.8, n - 0.2)
    ax.set_ylim(n - 0.2, -0.8)
    ax.set_aspect("equal")
    ax.axis("off")

    # faint survey grid
    for k in range(0, n + 1, 5):
        ax.axhline(k - 0.5, color=T.GOLD_DIM, lw=0.25, alpha=0.35, zorder=0)
        ax.axvline(k - 0.5, color=T.GOLD_DIM, lw=0.25, alpha=0.35, zorder=0)

    # terrain wash (mud, ford) and heat map
    wash = np.zeros((n, n, 4))
    wash[g == 2] = to_rgba(T.AMBER, 0.07)
    wash[g == 3] = to_rgba(T.STEEL, 0.12)
    ax.imshow(wash, extent=(-0.5, n - 0.5, n - 0.5, -0.5), zorder=1, interpolation="nearest")
    if heat is not None:
        from scipy.ndimage import gaussian_filter
        free = (g >= 0).astype(float)
        sm = gaussian_filter(np.where(g >= 0, heat, 0.0), 1.3) / np.maximum(gaussian_filter(free, 1.3), 1e-6)
        h = np.ma.masked_where(g < 0, sm)
        ax.imshow(h, cmap=HEAT, vmin=0, vmax=max(0.8, float(h.max())), alpha=0.75, zorder=1.5,
                  extent=(-0.5, n - 0.5, n - 0.5, -0.5), interpolation="bicubic")

    # blocked cells: dark blocks with hatch
    blocks = [Rectangle((c - 0.5, r - 0.5), 1, 1) for r, c in zip(*np.where(g < 0))]
    ax.add_collection(PatchCollection(blocks, facecolor="#07080A", edgecolor=T.HAIRLINE, lw=0.3, hatch="////", zorder=2))

    # roads: ivory lines between free neighbours; width/glow grow with risk
    segs, raw = [], []
    for r in range(n):
        for c in range(n):
            if g[r, c] < 0:
                continue
            for dr, dc in ((0, 1), (1, 0)):
                rr, cc = r + dr, c + dc
                if rr < n and cc < n and g[rr, cc] >= 0:
                    segs.append([(c, r), (cc, rr)])
                    raw.append(0.0 if risk is None else (risk[r, c] + risk[rr, cc]) / 2)
    raw = np.array(raw)
    ks = (np.argsort(np.argsort(raw)) / max(len(raw) - 1, 1)) if risk is not None else np.zeros(len(raw))  # risk rank
    widths = 0.3 + 1.9 * ks ** 2
    cols = [to_rgba(T.IVORY, 0.16 + 0.22 * k) if k < 0.72 else
            (to_rgba(T.AMBER, 0.42) if k < 0.9 else to_rgba(T.CRIMSON, 0.7)) for k in ks]
    if risk is not None:
        hot = ks >= 0.72
        ax.add_collection(LineCollection([s_ for s_, h in zip(segs, hot) if h], linewidths=widths[hot] * 4.5,
                                         colors=[(*cc[:3], 0.07) for cc, h in zip(cols, hot) if h], zorder=2.5))
    ax.add_collection(LineCollection(segs, linewidths=widths, colors=cols, zorder=3, capstyle="round"))

    # teleport tunnels
    for a, b in inst["tunnels"]:
        (x1, y1), (x2, y2) = _rc(a), _rc(b)
        ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), connectionstyle="arc3,rad=0.25", arrowstyle="-",
                                     linestyle=(0, (2, 3)), color=T.GOLD_SOFT, lw=0.8, zorder=3.5, alpha=0.8))
        for x, y in ((x1, y1), (x2, y2)):
            ax.add_patch(Circle((x, y), 0.45, fill=False, ec=T.GOLD_SOFT, lw=0.9, zorder=4))

    # charging stations
    for s in inst["stations"]:
        x, y = _rc(s)
        ax.scatter([x], [y], marker=BOLT, s=170, c=T.AMBER, zorder=6, linewidths=0)

    # stops
    for i, s in enumerate(inst["stops"], 1):
        x, y = _rc(s)
        ax.add_patch(Rectangle((x - 0.42, y - 0.42), 0.84, 0.84, fill=False, ec=T.IVORY, lw=0.8, zorder=5))
        ax.text(x + 0.7, y - 0.6, f"S{i}", color=T.IVORY, fontsize=7, zorder=7, family="DejaVu Sans")

    # parcels
    for p in parcels:
        x, y = _rc(p["cell"])
        ax.scatter([x], [y], marker="D", s=58, c=T.CLASS_COLOURS.get(p["cls"], T.IVORY), edgecolors=T.OBSIDIAN,
                   linewidths=0.9, zorder=10.5)

    # baseline vs risk-aware comparison
    if baseline is not None:
        xs, ys = zip(*[_rc(c) for c in baseline])
        ax.plot(xs, ys, color=T.IVORY, lw=1.6, ls=(0, (4, 3)), zorder=7, alpha=0.9)
    if risk_path is not None:
        xs, ys = zip(*[_rc(c) for c in risk_path])
        ax.plot(xs, ys, color=T.GOLD, lw=7, alpha=0.12, zorder=7, solid_capstyle="round")
        ax.plot(xs, ys, color=T.GOLD, lw=2.2, zorder=8, solid_capstyle="round")

    # vehicle routes (animated by progress); the rival is drawn once, from the first visible route
    rival_drawn = rival is not None
    for rt in routes:
        v = rt["vehicle"]
        if vehicles is not None and v not in vehicles:
            continue
        path = rt["path"]
        k = max(2, int(round(progress * (len(path) - 1))) + 1)
        seg = path[:k]
        col = T.VEHICLE_TINTS[v % len(T.VEHICLE_TINTS)]
        xs, ys = zip(*[_rc(c) for c in seg])
        jumps = [i for i in range(1, len(seg)) if abs(seg[i][0] - seg[i - 1][0]) + abs(seg[i][1] - seg[i - 1][1]) > 1]
        parts, last = [], 0
        for j in jumps + [len(seg)]:
            parts.append((xs[last:j], ys[last:j]))
            last = j
        for px, py in parts:
            if len(px) > 1:
                ax.plot(px, py, color=col, lw=8, alpha=0.10, zorder=8, solid_capstyle="round")
                ax.plot(px, py, color=col, lw=2.3, zorder=9, solid_capstyle="round")
        if len(seg) >= 2 and seg[-1] != seg[-2]:
            ax.add_patch(FancyArrowPatch(_rc(seg[-2]), _rc(seg[-1]), arrowstyle="-|>", mutation_scale=13, color=col, zorder=10, lw=0))
        x, y = _rc(seg[-1])
        ax.add_patch(Circle((x, y), 0.62, fc=T.OBSIDIAN, ec=col, lw=1.8, zorder=11))
        ax.text(x, y + 0.02, f"{v + 1}", color=col, fontsize=6.5, ha="center", va="center", zorder=12, weight="bold")
        ax.text(x + 0.9, y + 0.9, f"V{v + 1}", color=col, fontsize=7.5, zorder=12, weight="bold",
                bbox=dict(boxstyle="round,pad=0.18", fc=T.OBSIDIAN, ec=col, lw=0.6))
        if rt.get("rival") and not rival_drawn:
            rpos = rt["rival"][min(k - 1, len(rt["rival"]) - 1)]
            _draw_rival(ax, rpos, pulse, show_window, n)
            rival_drawn = True
        for hcell in rt.get("intercepts", []):
            if hcell in seg:
                hx, hy = _rc(hcell)
                ax.scatter([hx], [hy], marker="x", s=60, c=T.CRIMSON, zorder=12, linewidths=1.6)

    if rival is not None:
        _draw_rival(ax, rival, pulse, show_window, n)

    # depot
    dx, dy = _rc(inst["depot"])
    ax.add_patch(Circle((dx, dy), 1.05, fill=False, ec=T.GOLD, lw=1.0, zorder=12, alpha=0.6))
    ax.add_patch(Circle((dx, dy), 0.62, fc=T.OBSIDIAN, ec=T.GOLD, lw=2.0, zorder=13))
    ax.text(dx - 1.6, dy - 1.3, "DEPOT", color=T.GOLD, fontsize=7, zorder=13, weight="bold")

    if focus:
        (r0, c0), (r1, c1) = focus
        ax.set_xlim(c0 - 0.5, c1 + 0.5)
        ax.set_ylim(r1 + 0.5, r0 - 0.5)
        for t_ in ax.texts:
            t_.set_clip_on(True)
    if title:
        ax.set_title(title, color=T.IVORY, fontsize=11, loc="left", family="DejaVu Serif")
    fig.tight_layout(pad=0.4)
    return fig


def _draw_rival(ax, cell, pulse, show_window, n):
    x, y = _rc(cell)
    if show_window:
        ax.add_patch(Rectangle((x - 3.5, y - 3.5), 7, 7, fill=True, fc=to_rgba(T.CRIMSON, 0.05), ec=T.CRIMSON,
                               lw=0.9, ls=(0, (3, 2)), zorder=9))
    rr = 0.8 + 0.9 * pulse
    ax.add_patch(Circle((x, y), rr, fill=False, ec=T.CRIMSON, lw=1.2, alpha=max(0.15, 1 - pulse), zorder=12))
    ax.add_patch(Circle((x, y), 0.5, fc=T.CRIMSON, ec=T.OBSIDIAN, lw=0.8, zorder=13))
    ax.text(x + 0.9, y - 0.9, "RIVAL", color=T.CRIMSON, fontsize=6.5, zorder=13, weight="bold")


# ----------------------------------------------------------------------------- Gantt
def render_gantt(sched, parcels, n_vehicles, horizon, capacity, bays, down=(), figsize=(13, 5.6)):
    """Vehicles x slots. Each (vehicle, slot) has `capacity` lanes; a parcel is a chip in its lane,
    its time window a faint bracket. Under each vehicle: load bar. Bottom strip: depot occupancy."""
    byid = {p["id"]: p for p in parcels}
    cells = {}
    for pid, (v, t) in sched.items():
        cells.setdefault((v, t), []).append(pid)
    row_h = capacity + 1.4
    fig, ax = plt.subplots(figsize=figsize)
    total = n_vehicles * row_h + 2.2
    ax.set_xlim(-0.05, horizon + 0.05)
    ax.set_ylim(total, -0.4)
    ax.set_yticks([])
    ax.set_xticks([t + 0.5 for t in range(horizon)])
    ax.set_xticklabels([f"S{t}" for t in range(horizon)], family="DejaVu Sans Mono", fontsize=8)
    ax.xaxis.tick_top()
    ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(False)
    for t in range(horizon + 1):
        ax.axvline(t, color=T.HAIRLINE, lw=0.6, zorder=0)
    for v in range(n_vehicles):
        y0 = v * row_h
        ax.add_patch(Rectangle((0, y0), horizon, capacity, fc="#101216", ec=T.HAIRLINE, lw=0.6, zorder=0.5))
        ax.text(-0.12, y0 + capacity / 2, f"V{v + 1}", ha="right", va="center", color=T.VEHICLE_TINTS[v % 5],
                fontsize=10, weight="bold")
        for t in range(horizon):
            if (v, t) in down:
                ax.add_patch(Rectangle((t, y0), 1, capacity, fc=to_rgba(T.CRIMSON, 0.10), ec=T.CRIMSON, lw=0.5,
                                       hatch="xx", zorder=1))
            ids = sorted(cells.get((v, t), []))
            for lane, pid in enumerate(ids):
                p = byid.get(pid)
                if p is None:
                    continue
                col = T.CLASS_COLOURS.get(p["cls"], T.IVORY)
                w0, w1 = p["window"]
                ax.add_patch(Rectangle((w0 + 0.04, y0 + lane + 0.14), w1 - w0 + 0.92, 0.72, fill=False,
                                       ec=to_rgba(col, 0.28), lw=0.7, ls=(0, (2, 2)), zorder=1.5))
                ax.add_patch(FancyBboxPatch((t + 0.08, y0 + lane + 0.18), 0.84, 0.64, boxstyle="round,pad=0,rounding_size=0.12",
                                            fc=to_rgba(col, 0.88) if lane < capacity else T.CRIMSON, ec="none", zorder=3))
                ax.text(t + 0.5, y0 + lane + 0.52, f"P{pid}", ha="center", va="center", fontsize=6.2,
                        color=T.OBSIDIAN, family="DejaVu Sans Mono", zorder=4)
            load = len(ids) / capacity
            ax.add_patch(Rectangle((t + 0.08, y0 + capacity + 0.25), 0.84, 0.22, fc=T.HAIRLINE, ec="none"))
            ax.add_patch(Rectangle((t + 0.08, y0 + capacity + 0.25), 0.84 * min(load, 1), 0.22,
                                   fc=T.CRIMSON if load > 1 else T.GOLD, ec="none"))
    yd = n_vehicles * row_h + 0.4
    ax.text(-0.12, yd + 0.6, "DEPOT", ha="right", va="center", color=T.MUTED, fontsize=8)
    for t in range(horizon):
        busy = len({v for (v, tt) in cells if tt == t})
        over = busy > bays
        ax.add_patch(FancyBboxPatch((t + 0.06, yd), 0.88, 1.2, boxstyle="round,pad=0,rounding_size=0.15",
                                    fc=to_rgba(T.CRIMSON if over else T.EMERALD, 0.22 if not over else 0.5),
                                    ec=T.CRIMSON if over else to_rgba(T.EMERALD, 0.6), lw=0.8))
        ax.text(t + 0.5, yd + 0.6, f"{busy}/{bays}", ha="center", va="center", fontsize=8, color=T.IVORY,
                family="DejaVu Sans Mono")
    fig.tight_layout(pad=0.5)
    return fig


# ----------------------------------------------------------------------------- forest plot
def forest(summary, figsize=(13, 3.4)):
    metrics = [("on_time", "On-time rate", 100, "%"), ("cost", "Total route cost", 1, ""), ("intercepts", "Rival interceptions", 1, "")]
    fig, axes = plt.subplots(1, 3, figsize=figsize)
    names = [s["config"] for s in summary]
    for ax, (k, lab, sc, unit) in zip(axes, metrics):
        for i, s in enumerate(summary):
            m, ci = s[f"{k}_mean"] * sc, s[f"{k}_ci"] * sc
            col = T.GOLD if s["config"] == "C2" else (T.IVORY if s["config"] == "C1" else T.MUTED)
            ax.plot([m - ci, m + ci], [i, i], color=col, lw=1.1)
            ax.plot([m - ci, m - ci], [i - 0.12, i + 0.12], color=col, lw=1.1)
            ax.plot([m + ci, m + ci], [i - 0.12, i + 0.12], color=col, lw=1.1)
            ax.scatter([m], [i], s=70, c=col, zorder=3, edgecolors=T.OBSIDIAN, linewidths=1.2)
            ax.text(m, i - 0.3, f"{m:,.1f}{unit} ± {ci:,.1f}", ha="center", fontsize=7.5, color=T.IVORY,
                    family="DejaVu Sans Mono")
        ax.set_yticks(range(len(names)))
        ax.set_yticklabels(names, family="DejaVu Sans Mono")
        ax.set_ylim(len(names) - 0.4, -0.7)
        ax.set_title(lab.upper(), fontsize=8.5, color=T.MUTED, loc="left")
        ax.grid(axis="y", visible=False)
    fig.tight_layout()
    return fig


# ----------------------------------------------------------------------------- Bayesian network
BN_POS = {"Weather": (0.12, 0.82), "RushHour": (0.42, 0.82), "Roadworks": (0.72, 0.82),
          "SensorOutage": (0.9, 0.42), "Congestion": (0.36, 0.45), "Delay": (0.6, 0.1)}
BN_NAME = {"Weather": "Weather", "RushHour": "Rush Hour", "Roadworks": "Roadworks", "SensorOutage": "Sensor Outage",
           "Congestion": "Congestion", "Delay": "Delay"}


def render_bn(parents, marg, evidence, figsize=(9, 6)):
    fig, ax = plt.subplots(figsize=figsize)
    ax.set_xlim(-0.05, 1.05)
    ax.set_ylim(-0.08, 1.0)
    ax.axis("off")
    R = 0.075
    for child, ps in parents.items():
        for p in ps:
            (x1, y1), (x2, y2) = BN_POS[p], BN_POS[child]
            ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=14, color=T.GOLD_SOFT,
                                         lw=1.1, shrinkA=46, shrinkB=48, connectionstyle="arc3,rad=0.04", zorder=1))
    for node, (x, y) in BN_POS.items():
        p = marg.get(node, 0.5)
        ev = node in evidence
        col = T.GOLD if ev else (T.CRIMSON if node == "Delay" and p > 0.6 else T.GOLD)
        ax.add_patch(Circle((x, y), R + 0.012, fc="none", ec=T.HAIRLINE, lw=3, zorder=2))
        th = np.linspace(np.pi / 2, np.pi / 2 - 2 * np.pi * p, 80)
        ax.plot(x + (R + 0.012) * np.cos(th), y + (R + 0.012) * np.sin(th) * 1.0, color=col, lw=3, zorder=3,
                solid_capstyle="round")
        ax.add_patch(Circle((x, y), R, fc=to_rgba(T.GOLD, 0.9) if ev else T.GRAPHITE, ec=T.GOLD if ev else T.HAIRLINE,
                            lw=1, zorder=4))
        ax.text(x, y + 0.012, f"{p * 100:.0f}%", ha="center", va="center", fontsize=13, zorder=5,
                color=T.OBSIDIAN if ev else T.IVORY, family="DejaVu Serif")
        ax.text(x, y - 0.03, "EVIDENCE" if ev else "P(true)", ha="center", va="center", fontsize=5.5, zorder=5,
                color=T.OBSIDIAN if ev else T.MUTED)
        ax.text(x, y - R - 0.045, BN_NAME[node].upper(), ha="center", va="center", fontsize=8, color=T.IVORY,
                weight="bold", zorder=5)
    ax.set_aspect("equal")
    fig.tight_layout(pad=0.3)
    return fig


# ----------------------------------------------------------------------------- rival arena
def render_board(board, state, trail=(), pulse=0.0, figsize=(6.4, 6.4)):
    from task1_rival import W
    r0, c0 = board.origin
    you, rival, goals, fuel, _ = state
    fig, ax = plt.subplots(figsize=figsize)
    ax.set_xlim(-0.6, W - 0.4)
    ax.set_ylim(W - 0.4, -0.6)
    ax.set_aspect("equal")
    ax.axis("off")
    for r in range(W):
        for c in range(W):
            free = (r, c) in board.free
            ax.add_patch(FancyBboxPatch((c - 0.45, r - 0.45), 0.9, 0.9, boxstyle="round,pad=0,rounding_size=0.12",
                                        fc=T.GRAPHITE_2 if free else "#07080A", ec=T.HAIRLINE, lw=0.8,
                                        hatch=None if free else "////"))
    if len(trail) > 1:
        ys, xs = zip(*trail)
        ax.plot(xs, ys, color=T.GOLD, lw=1.2, alpha=0.5, ls=(0, (2, 2)))
    for g in goals:
        ax.scatter([g[1]], [g[0]], marker="D", s=420, c=T.EMERALD, edgecolors=T.OBSIDIAN, linewidths=1.5, zorder=4)
        ax.text(g[1], g[0] + 0.62, "PARCEL", ha="center", fontsize=6.5, color=T.EMERALD, weight="bold")
    rr = 0.42 + 0.3 * pulse
    ax.add_patch(Circle((rival[1], rival[0]), rr, fill=False, ec=T.CRIMSON, lw=1.4, alpha=max(0.15, 1 - pulse), zorder=4))
    ax.add_patch(Circle((rival[1], rival[0]), 0.32, fc=T.CRIMSON, ec=T.OBSIDIAN, zorder=5))
    ax.text(rival[1], rival[0] + 0.02, "R", ha="center", va="center", color=T.IVORY, fontsize=11, weight="bold", zorder=6)
    ax.add_patch(Circle((you[1], you[0]), 0.44, fc="none", ec=T.GOLD, lw=0.8, alpha=0.5, zorder=5))
    ax.add_patch(Circle((you[1], you[0]), 0.32, fc=T.GOLD, ec=T.OBSIDIAN, zorder=6))
    ax.text(you[1], you[0] + 0.02, "V", ha="center", va="center", color=T.OBSIDIAN, fontsize=11, weight="bold", zorder=7)
    ax.set_title(f"7×7 window @ city ({r0},{c0})   ·   fuel {fuel}", color=T.MUTED, fontsize=8.5, loc="left")
    fig.tight_layout(pad=0.3)
    return fig


def render_tree(tree, figsize=(9, 5.4)):
    """Root (MAX) -> our moves (MIN nodes) -> rival replies (leaves). Pruned leaves are grey, dashed and struck."""
    fig, ax = plt.subplots(figsize=figsize)
    ax.axis("off")
    kids = max(sum(len(m["children"]) for m in tree), 1)
    ax.set_xlim(-1.2, kids - 0.3)
    ax.set_ylim(-0.45, 2.4)
    best = max(tree, key=lambda m: m["value"], default=None)
    root = ((kids - 1) / 2, 2.05)
    i = 0
    for m in tree:
        xs = list(range(i, i + len(m["children"])))
        mx = (xs[0] + xs[-1]) / 2 if xs else i
        hot = m is best
        ax.plot([root[0], mx], [root[1], 1.1], color=T.GOLD if hot else T.HAIRLINE, lw=1.8 if hot else 1, zorder=1)
        for x, ch in zip(xs, m["children"]):
            pr = ch["pruned"]
            ax.plot([mx, x], [1.1, 0.15], color=T.HAIRLINE if pr else T.GOLD_SOFT, lw=0.9, ls=(0, (2, 2)) if pr else "-", zorder=1)
            ax.scatter([x], [0.15], s=380, c="#0D0E12" if pr else T.GRAPHITE_2, edgecolors=T.HAIRLINE if pr else T.GOLD_SOFT,
                       linewidths=1, zorder=2)
            ax.text(x, 0.15, "✗" if pr else f"{ch['value']:.0f}", ha="center", va="center", fontsize=8, zorder=3,
                    color=T.MUTED if pr else T.IVORY, family="DejaVu Sans Mono")
            if pr:
                ax.plot([x - 0.3, x + 0.3], [0.15, 0.15], color=T.CRIMSON, lw=1, alpha=0.7, zorder=4)
        ax.scatter([mx], [1.1], s=1500, marker="s", c=T.GOLD if hot else T.GRAPHITE_2, edgecolors=T.GOLD if hot else T.HAIRLINE,
                   linewidths=1, zorder=2)
        ax.text(mx, 1.1, f"{m['value']:.0f}", ha="center", va="center", fontsize=9.5, zorder=3,
                color=T.OBSIDIAN if hot else T.IVORY, family="DejaVu Sans Mono", weight="bold")
        ax.text(mx, 1.38, f"→{m['move'][0]},{m['move'][1]}", ha="center", va="center", fontsize=7, color=T.MUTED, zorder=3)
        i += len(m["children"])
    ax.scatter([root[0]], [root[1]], s=2600, marker="o", c=T.OBSIDIAN, edgecolors=T.GOLD, linewidths=1.4, zorder=2)
    ax.text(root[0], root[1], "MAX", ha="center", va="center", fontsize=9, color=T.GOLD, zorder=3, weight="bold")
    for y, lab in ((2.05, "vehicle\n(MAX)"), (1.1, "rival\n(MIN)"), (0.15, "leaf\nvalues")):
        ax.text(-1.1, y, lab, fontsize=7.5, color=T.MUTED, va="center")
    fig.tight_layout(pad=0.2)
    return fig

"""Report figures (PNG, every one stamped with the names and CMS IDs of the group)."""
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import ListedColormap  # noqa: E402

from core import DEPOT, GRID, RESULTS, STAMP, STATIONS, STOPS, TUNNELS  # noqa: E402

FIG = RESULTS / "figures"
FIG.mkdir(exist_ok=True)
TERR = ListedColormap(["#0b0f1a", "#c9ced8", "#a7d3a1", "#c49a6c", "#8fb3e8"])


def stamp(fig):
    fig.text(0.5, 0.005, STAMP, ha="center", va="bottom", fontsize=6, color="#444")


def load(n):
    return json.loads((RESULTS / f"{n}.json").read_text(encoding="utf-8"))


def city(ax, title):
    ax.imshow(GRID + 1, cmap=TERR, vmin=0, vmax=4)
    for a, b in TUNNELS:
        ax.plot([a[1], b[1]], [a[0], b[0]], ":", color="purple", lw=1)
    for s in STATIONS:
        ax.plot(s[1], s[0], "^", color="orange", ms=7, mec="k")
    for i, s in enumerate(STOPS):
        ax.plot(s[1], s[0], "o", color="crimson", ms=9, mec="k")
        ax.text(s[1], s[0], str(i + 1), color="w", ha="center", va="center", fontsize=6, weight="bold")
    ax.plot(DEPOT[1], DEPOT[0], "s", color="limegreen", ms=10, mec="k")
    ax.set_title(title, fontsize=9)
    ax.set_xticks([])
    ax.set_yticks([])


def fig_risk():
    from task3_risk import pdelay_map
    d = load("task3")
    p = pdelay_map(weather=1, rush=1)
    fig, axs = plt.subplots(1, 2, figsize=(7.2, 3.7))
    m = np.where(GRID >= 0, p, np.nan)
    im = axs[0].imshow(m, cmap="RdYlGn_r", vmin=0, vmax=0.9)
    axs[0].set_title("P(delay) per cell, rain + rush hour", fontsize=9)
    axs[0].set_xticks([])
    axs[0].set_yticks([])
    fig.colorbar(im, ax=axs[0], fraction=0.046)
    city(axs[1], f"Route to stop {STOPS.index(tuple(d['example']['goal'])) + 1}: plain vs risk-aware" if d["example"] else "Routes")
    if d["example"]:
        for key, col, ls in (("plain_path", "k", "--"), ("risk_path", "green", "-")):
            pts = np.array(d["example"][key])
            axs[1].plot(pts[:, 1], pts[:, 0], ls, color=col, lw=2, label=key.split("_")[0])
        axs[1].legend(fontsize=7, loc="lower left")
    stamp(fig)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(FIG / "risk.png", dpi=200)
    plt.close(fig)


def fig_bn():
    from task3_risk import PARENTS
    pos = {"Weather": (0.1, 0.8), "RushHour": (0.37, 0.8), "Roadworks": (0.63, 0.8), "SensorOutage": (0.9, 0.8),
           "Congestion": (0.45, 0.45), "Delay": (0.65, 0.12)}
    fig, ax = plt.subplots(figsize=(3.6, 2.3))
    for n, ps in PARENTS.items():
        for p in ps:
            ax.annotate("", xy=pos[n], xytext=pos[p], arrowprops=dict(arrowstyle="-|>", color="#555", lw=1.2,
                                                                       shrinkA=14, shrinkB=14))
    for n, (x, y) in pos.items():
        ax.text(x, y, n, ha="center", va="center", fontsize=7, bbox=dict(boxstyle="round,pad=0.4",
                fc="#ffe9b0" if n == "Delay" else "#dbeafe", ec="k"))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    stamp(fig)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(FIG / "bn.png", dpi=220)
    plt.close(fig)


def fig_nodes():
    d = load("task1")
    dep = [r["depth"] for r in d["nodes"]]
    fig, ax = plt.subplots(figsize=(3.6, 2.4))
    w = 0.38
    ax.bar(np.array(dep) - w / 2, [r["minimax"] for r in d["nodes"]], w, label="Minimax", color="#7c3aed")
    ax.bar(np.array(dep) + w / 2, [r["alphabeta"] for r in d["nodes"]], w, label="Alpha-Beta", color="#10b981")
    ax.set_yscale("log")
    ax.set_xlabel("search depth", fontsize=8)
    ax.set_ylabel("nodes searched", fontsize=8)
    ax.tick_params(labelsize=7)
    ax.legend(fontsize=7)
    stamp(fig)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(FIG / "nodes.png", dpi=220)
    plt.close(fig)


def fig_configs():
    d = load("task4_configs")
    fig, axs = plt.subplots(1, 3, figsize=(7.2, 2.4))
    cols = ["#94a3b8", "#7c3aed", "#10b981"]
    for ax, (k, t) in zip(axs, (("on_time", "On-time rate"), ("cost", "Route cost / day"), ("intercepts", "Interceptions / day"))):
        names = [s["config"] for s in d["summary"]]
        ax.bar(names, [s[f"{k}_mean"] for s in d["summary"]], yerr=[s[f"{k}_ci"] for s in d["summary"]],
               color=cols, capsize=5)
        ax.set_title(t, fontsize=9)
        ax.tick_params(labelsize=7)
    stamp(fig)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(FIG / "configs.png", dpi=220)
    plt.close(fig)


def fig_day():
    from task4_system import simulate_day
    r = simulate_day(1, "C2", trace=True)
    fig, ax = plt.subplots(figsize=(3.6, 3.6))
    city(ax, f"Day 1 (C2): {r['delivered_on_time']}/{r['parcels']} on time")
    cols = ["#06b6d4", "#ec4899", "#f59e0b", "#22c55e", "#8b5cf6"]
    for rt in r["routes"]:
        pts = np.array(rt["path"])
        ax.plot(pts[:, 1], pts[:, 0], color=cols[rt["vehicle"] % 5], lw=1, alpha=0.7)
    stamp(fig)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(FIG / "day.png", dpi=220)
    plt.close(fig)


def run():
    fig_bn()
    fig_nodes()
    fig_risk()
    fig_configs()
    fig_day()
    print(f"figures written to {FIG}\n{STAMP}")


if __name__ == "__main__":
    run()

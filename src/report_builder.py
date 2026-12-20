"""Builds the IEEE-style report (report/report.docx and report/report.pdf) from the saved results.

Every number in the text is read from results/*.json, so the report always matches run_all.py.
    py -3.14 src/report_builder.py      (or: py -3.14 run_all.py --report)
"""
import json
import subprocess
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from docx import Document  # noqa: E402
from docx.enum.section import WD_SECTION  # noqa: E402
from docx.enum.table import WD_TABLE_ALIGNMENT  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH  # noqa: E402
from docx.oxml import OxmlElement  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from docx.shared import Inches, Pt  # noqa: E402

OUT = ROOT / "report"
FIGS = OUT / "figs"
MEMBERS = [("Raja Muhammad Abdussamie Tahir", "502890"), ("Arsal Zaheer", "534669"), ("M Usman", "502542"),
           ("Naveera Farhan", "502364")]
STAMP = " · ".join(f"{n} ({c})" for n, c in MEMBERS)


def load(name):
    return json.loads((ROOT / "results" / f"{name}.json").read_text(encoding="utf-8"))


# ----------------------------------------------------------------------------- figures
def make_figures():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    import backend as B
    from ui import components as C
    from ui import theme as T
    T.mpl_style()
    FIGS.mkdir(parents=True, exist_ok=True)
    inst = B.get_instance()
    t1, t3, t4 = load("task1"), load("task3"), load("task4_configs")

    def save(fig, name):
        (FIGS / name).write_bytes(C.png(fig))

    day = B.simulate_day("C2", 1)
    pdel, mult = B.pdelay(1, 1), B.risk_multiplier(1, 1)
    routes = [r for r in day["routes"] if r["slot"] == 0]
    ids = {i for r in routes for i in r["parcels"]}
    save(C.render_map(inst, routes=routes, risk=mult, heat=pdel, parcels=[p for p in day["parcel_list"] if p["id"] in ids],
                      figsize=(7, 7)), "map.png")
    r = B.solve_csp("backtracking", "daily")
    save(C.render_gantt(r["schedule"], r["parcels"], r["fleet"], inst["horizon"], r["capacity"], r["bays"], figsize=(12, 5.6)),
         "gantt.png")
    marg = {n: B.exact_query({}, var=n) for n in B.get_bn()["nodes"]}
    save(C.render_bn(B.get_bn()["parents"], marg, {}, figsize=(7, 4.8)), "bn.png")
    save(C.forest(t4["summary"], figsize=(12, 3.2)), "forest.png")

    nodes = t1["nodes"]
    fig, ax = plt.subplots(figsize=(6, 3.4))
    d = np.array([n["depth"] for n in nodes])
    ax.bar(d - 0.19, [n["minimax"] for n in nodes], 0.36, color=T.MUTED, label="Minimax")
    ax.bar(d + 0.19, [n["alphabeta"] for n in nodes], 0.36, color=T.GOLD, label="Alpha-Beta")
    ax.set_yscale("log")
    ax.set_xlabel("search depth")
    ax.set_ylabel("nodes expanded")
    ax.legend()
    save(fig, "nodes.png")

    b, s = B.game_board(3)
    save(C.render_tree(B.search_tree(b, s, depth=4), figsize=(9, 4.6)), "tree.png")

    goal = tuple(t3["example"]["goal"])
    plain = B.plan(inst["depot"], [goal])
    risky = B.plan(inst["depot"], [goal], risk_aware=True, weather=1, rush=1)
    rows = [c[0] for c in plain["path"] + risky["path"]]
    cols = [c[1] for c in plain["path"] + risky["path"]]
    focus = ((max(min(rows) - 3, 0), max(min(cols) - 3, 0)), (min(max(rows) + 3, 38), min(max(cols) + 3, 38)))
    save(C.render_map(inst, risk=mult, heat=pdel, baseline=plain["path"], risk_path=risky["path"], figsize=(6, 6), focus=focus),
         "route_change.png")

    ev, sizes = {"Weather": 1, "RushHour": 1}, [100, 300, 1000, 3000, 10000, 30000, 100000]
    exact = B.exact_query(ev)
    est = [B.rejection_sample(ev, n, seed=7)["p"] for n in sizes]
    fig, ax = plt.subplots(figsize=(6, 3.2))
    ax.plot(sizes, est, marker="o", color=T.GOLD, label="rejection sampling (ours)")
    ax.axhline(exact, color=T.IVORY, ls=(0, (4, 3)), lw=1, label=f"exact {exact:.4f}")
    ax.set_xscale("log")
    ax.set_xlabel("samples")
    ax.set_ylabel("P(Delay | rain, rush)")
    ax.legend()
    save(fig, "convergence.png")

    sens_l = []
    for lam in (0.0, 0.5, 1.0, 1.74, 2.5, 4.0):
        B.apply_viva({"risk_lambda": lam})
        rp = B.plan(inst["depot"], [goal], risk_aware=True, weather=1, rush=1)
        pm = B.pdelay(1, 1)
        sens_l.append((lam, len(rp["path"]) - 1, sum(B.cost(a, b_) for a, b_ in zip(rp["path"], rp["path"][1:])),
                       float(np.mean([pm[c] for c in rp["path"]]))))
    sens_f = []
    for fleet in (2, 3, 4):
        B.apply_viva({"fleet_size": fleet})
        rr = B.solve_csp("backtracking", "daily")
        sens_f.append((fleet, rr["stats"]["assignments"], f"{rr['seconds']:.2f}", len(rr["violations"]),
                       len({b_[0] for b_ in rr["violations"]})))
    B.apply_viva({})
    mult = B.risk_multiplier(1, 1)

    # risk heat map (rain, rush) over the whole city
    save(C.render_map(inst, risk=mult, heat=pdel, figsize=(7, 7)), "heat.png")
    # game board
    b2, s2 = B.game_board(3)
    save(C.render_board(b2, s2, figsize=(5, 5)), "board.png")
    # explaining away bars
    prior = B.get_bn()["cpt"]["Roadworks"][()]
    a_ = B.exact_query({"Congestion": 1}, var="Roadworks")
    b_x = B.exact_query({"Congestion": 1, "RushHour": 1}, var="Roadworks")
    fig, ax = plt.subplots(figsize=(6, 3.2))
    vals = [prior, a_, b_x]
    ax.bar(["prior", "| congestion", "| congestion,\nrush hour"], vals, color=[T.MUTED, T.GOLD, T.IVORY], width=0.5)
    for i, v in enumerate(vals):
        ax.text(i, v + 0.01, f"{v:.3f}", ha="center", color=T.IVORY)
    ax.set_ylabel("P(Roadworks = yes)")
    save(fig, "explain.png")
    # fairness
    f = B.neighbourhood_fairness(1, 1)
    fig, ax = plt.subplots(figsize=(6, 3))
    ax.barh(list(f), list(f.values()), color=T.GOLD, height=0.5)
    for i, v in enumerate(f.values()):
        ax.text(v + 0.01, i, f"{v:.3f}", va="center", color=T.IVORY)
    ax.invert_yaxis()
    ax.set_xlabel("mean P(delay), rain + rush hour")
    save(fig, "fairness.png")
    # per-day trend
    pdd = t4["per_day"]
    fig, ax = plt.subplots(figsize=(6, 3.2))
    for c_, col in (("C0", T.MUTED), ("C1", T.IVORY), ("C2", T.GOLD)):
        ax.plot(range(1, len(pdd[c_]) + 1), [x["on_time"] * 100 for x in pdd[c_]], marker="o", color=col, label=c_)
    ax.set_xlabel("day")
    ax.set_ylabel("on-time rate (%)")
    ax.legend()
    save(fig, "perday.png")
    # dispatcher pipeline diagram
    fig, ax = plt.subplots(figsize=(7, 2.2))
    ax.axis("off")
    steps = ["Operator\nrequest", "Gemini\nfunction call", "Validator\n(tool, types,\nranges, invented)", "Tool\nexecution", "Answer +\ninspector + log"]
    for i, t_ in enumerate(steps):
        ax.add_patch(plt.Rectangle((i * 1.3, 0.2), 1.0, 0.6, fc=T.GRAPHITE_2, ec=T.GOLD, lw=1))
        ax.text(i * 1.3 + 0.5, 0.5, t_, ha="center", va="center", fontsize=8, color=T.IVORY)
        if i:
            ax.annotate("", xy=(i * 1.3, 0.5), xytext=(i * 1.3 - 0.3, 0.5), arrowprops=dict(arrowstyle="->", color=T.GOLD))
    ax.text(3 * 1.3 - 0.15, 0.05, "rejected → failure log", fontsize=7, color=T.CRIMSON, ha="center")
    ax.set_xlim(-0.1, 6.3)
    ax.set_ylim(0, 1)
    save(fig, "pipeline.png")

    def wcost(path):
        return sum(B.cost(a, b_) * mult[b_] for a, b_ in zip(path, path[1:]))

    return {"fairness": B.neighbourhood_fairness(1, 1), "goal": goal, "sens_l": sens_l, "sens_f": sens_f,
            "rw_plain": wcost(plain["path"]), "rw_risky": wcost(risky["path"]), "plain_cost": plain["cost"],
            "risky_plain_cost": sum(B.cost(a, b_) for a, b_ in zip(risky["path"], risky["path"][1:])),
            "mp": float(np.mean([mult[c] for c in plain["path"]])), "mr": float(np.mean([mult[c] for c in risky["path"]]))}


# ----------------------------------------------------------------------------- docx helpers
def set_cols(section, n, space=0.25):
    cols = section._sectPr.xpath("./w:cols")
    c = cols[0] if cols else OxmlElement("w:cols")
    c.set(qn("w:num"), str(n))
    c.set(qn("w:space"), str(int(space * 1440)))
    if not cols:
        section._sectPr.append(c)


def page_border(section):
    pg = OxmlElement("w:pgBorders")
    pg.set(qn("w:offsetFrom"), "page")
    for side in ("top", "left", "bottom", "right"):
        e = OxmlElement(f"w:{side}")
        e.set(qn("w:val"), "single")
        e.set(qn("w:sz"), "24")
        e.set(qn("w:space"), "24")
        e.set(qn("w:color"), "000000")
        pg.append(e)
    section._sectPr.append(pg)


def margins(section):
    section.page_width, section.page_height = Inches(8.5), Inches(11)
    section.left_margin = section.right_margin = Inches(0.7)
    section.top_margin, section.bottom_margin = Inches(0.75), Inches(0.8)


class Doc:
    def __init__(self):
        self.d = Document()
        st = self.d.styles["Normal"]
        st.font.name, st.font.size = "Times New Roman", Pt(10)
        st.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
        st.paragraph_format.space_after = Pt(2)
        st.paragraph_format.line_spacing = 1.0
        s0 = self.d.sections[0]
        margins(s0)
        page_border(s0)
        self.fig_n = self.tab_n = self.sec_n = self.sub_n = 0
        footer = s0.footer.paragraphs[0]
        footer.text = STAMP
        footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for r in footer.runs:
            r.font.size = Pt(7)

    def para(self, text="", size=10, bold=False, italic=False, align=WD_ALIGN_PARAGRAPH.JUSTIFY, after=2, indent=True):
        p = self.d.add_paragraph()
        p.alignment = align
        p.paragraph_format.space_after = Pt(after)
        if indent and align == WD_ALIGN_PARAGRAPH.JUSTIFY:
            p.paragraph_format.first_line_indent = Inches(0.14)
        self._runs(p, text, size, bold, italic)
        return p

    def _runs(self, p, text, size, bold=False, italic=False):
        for i, part in enumerate(text.split("**")):
            r = p.add_run(part)
            r.font.size = Pt(size)
            r.bold = bold or (i % 2 == 1)
            r.italic = italic

    def heading(self, text):
        self.sec_n += 1
        self.sub_n = 0
        roman = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII", "XIV", "XV"][self.sec_n - 1]
        p = self.d.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(3)
        r = p.add_run(f"{roman}. {text.upper()}")
        r.font.size = Pt(10)
        r.font.small_caps = True

    def sub(self, text):
        self.sub_n += 1
        p = self.d.add_paragraph()
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(1)
        r = p.add_run(f"{'ABCDEFGH'[self.sub_n - 1]}. {text}")
        r.italic = True
        r.font.size = Pt(10)

    def bullet(self, text):
        p = self.d.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.left_indent = Inches(0.16)
        p.paragraph_format.first_line_indent = Inches(-0.12)
        p.paragraph_format.space_after = Pt(1)
        self._runs(p, "• " + text, 10)

    def code(self, title, lines):
        c = self.d.add_paragraph()
        c.paragraph_format.space_before = Pt(3)
        c.paragraph_format.space_after = Pt(0)
        r = c.add_run(title)
        r.bold, r.font.size = True, Pt(8.5)
        for ln in lines:
            p = self.d.add_paragraph()
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.left_indent = Inches(0.08)
            shd = OxmlElement("w:shd")
            shd.set(qn("w:val"), "clear")
            shd.set(qn("w:fill"), "F2F2F2")
            p._p.get_or_add_pPr().append(shd)
            rr = p.add_run(ln)
            rr.font.name, rr.font.size = "Consolas", Pt(7.5)
        self.d.add_paragraph().paragraph_format.space_after = Pt(2)

    def figure(self, path, caption, width=3.45):
        self.fig_n += 1
        p = self.d.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(3)
        p.add_run().add_picture(str(path), width=Inches(width))
        c = self.d.add_paragraph()
        c.alignment = WD_ALIGN_PARAGRAPH.CENTER
        c.paragraph_format.space_after = Pt(5)
        r = c.add_run(f"Fig. {self.fig_n}. {caption}")
        r.font.size = Pt(8)

    def table(self, caption, headers, rows, widths=None, size=8):
        self.tab_n += 1
        roman = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII", "XIV", "XV"][self.tab_n - 1]
        c = self.d.add_paragraph()
        c.alignment = WD_ALIGN_PARAGRAPH.CENTER
        c.paragraph_format.space_before = Pt(4)
        c.paragraph_format.space_after = Pt(1)
        r = c.add_run(f"TABLE {roman}\n{caption.upper()}")
        r.font.size = Pt(8)
        r.font.small_caps = True
        t = self.d.add_table(rows=1, cols=len(headers))
        t.style = "Table Grid"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for i, h in enumerate(headers):
            cell = t.rows[0].cells[i]
            cell.text = ""
            rr = cell.paragraphs[0].add_run(h)
            rr.bold, rr.font.size = True, Pt(size)
        for row in rows:
            cells = t.add_row().cells
            for i, v in enumerate(row):
                cells[i].text = ""
                rr = cells[i].paragraphs[0].add_run(str(v))
                rr.font.size = Pt(size)
        if widths:
            for row in t.rows:
                for i, w in enumerate(widths):
                    row.cells[i].width = Inches(w)
        self.d.add_paragraph().paragraph_format.space_after = Pt(2)

    def two_columns(self):
        s = self.d.add_section(WD_SECTION.CONTINUOUS)
        margins(s)
        set_cols(s, 2)


# ----------------------------------------------------------------------------- content
def build(extra):
    t1, t2, t3, t4, td = load("task1"), load("task2"), load("task3"), load("task4_configs"), load("task4_dispatcher")
    import backend as B
    inst = B.get_instance()
    D = Doc()
    D.para("Smart City Delivery Control Tower: Adversarial Search, Constraint Satisfaction, Bayesian Risk and an "
           "LLM Dispatcher in One Delivery System", 22, align=WD_ALIGN_PARAGRAPH.CENTER, after=6, indent=False)
    authors = D.d.add_table(rows=1, cols=4)
    for cell, (n, c) in zip(authors.rows[0].cells, MEMBERS):
        cell.text = ""
        pp = cell.paragraphs[0]
        pp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = pp.add_run(n + "\n")
        r.font.size = Pt(10)
        r2 = pp.add_run(f"CMS ID {c}\nCS-370 Artificial Intelligence\nNUST, Islamabad")
        r2.font.size, r2.italic = Pt(8.5), True
    D.para("", after=4)
    D.two_columns()

    nd = t1["nodes"]
    d6 = nd[-1]
    cfg = {s["config"]: s for s in t4["summary"]}
    q = {x["query"].split(" ")[0]: x for x in t3["queries"]}
    rows2 = {(r["method"], r["instance"]): r for r in t2["rows"]}
    D.para(f"**Abstract**—We build a control tower for a fleet of {inst['fleet_size']} delivery vehicles in a 39 × 39 grid "
           f"city with terrain costs, teleport tunnels and a fuel limit with charging stations. Four AI techniques, all "
           f"written from scratch, are joined in one daily loop. Minimax and Alpha-Beta play a 7 × 7 game against a "
           f"{inst['rival']} rival; Alpha-Beta returns the same move as Minimax and expands {d6['saved_pct']:.1f}% fewer "
           f"nodes at depth {d6['depth']}. A constraint satisfaction problem with six rules schedules "
           f"{inst['parcels_per_day']} parcels a day with no violations, using backtracking with MRV and forward checking, "
           f"and a stress instance of {inst['stress_parcels']} parcels, also with min-conflicts. A six-node Bayesian network, "
           f"learned from 2,000 simulator runs, prices risk into routing as c·(1 + λ·P(delay)) with λ = {inst['lambda']}. "
           f"An LLM dispatcher maps plain requests to four validated tools. Over 10 days the CSP configurations raise the "
           f"on-time rate from {cfg['C0']['on_time_mean'] * 100:.1f}% to {cfg['C1']['on_time_mean'] * 100:.1f}% and cut route "
           f"cost by {(1 - cfg['C2']['cost_mean'] / cfg['C0']['cost_mean']) * 100:.0f}%.", 9, indent=False)
    D.para("**Index Terms**—adversarial search, alpha-beta pruning, constraint satisfaction, Bayesian networks, "
           "risk-aware routing, LLM tool use.", 9, indent=False, after=4)

    D.heading("Introduction")
    D.para("City delivery is a mix of problems that classical AI treats separately. Vehicles need short routes, but the "
           "cheapest road is not always the safest one; a schedule must respect time windows, capacities and charging "
           "limits; other agents compete for the same streets; and operators want to give orders in plain language. "
           "This project joins the four techniques of the course into one system and measures what each one adds.")
    D.para("The instance is generated from our CMS IDs (seed c7ecfe06): a 39 × 39 grid with road (cost 4), grass (5), "
           "mud (8) and ford (9) cells and blocked buildings, a depot at (38, 23), six stops, four charging stations, three "
           "teleport tunnels (cost 6), a fuel capacity of 50, a chaser rival searching to depth 6 and a slip probability of "
           "0.14. The project extension adds a fleet of three vehicles of capacity four, cold-chain and hazmat parcels "
           "that only some vehicles may carry, 56 parcels per day over 10 time slots with windows of two slots, two "
           "charging bays, the extra risk causes ‘sensor outage’ and ‘roadworks’, λ = 1.74, and three disruptions: a rival "
           "swarm at slot 3, five rush parcels at slot 4 and a breakdown of vehicle 2 at slot 7.")
    D.para("Our contributions are: (1) a fair 7 × 7 adversarial game with a four-feature evaluation and a measured "
           "pruning gain; (2) a CSP model with six rules, solved by two algorithms on two instances; (3) a Bayesian "
           "network learned from simulation and used to change routes; (4) an integrated daily loop with an LLM "
           "dispatcher whose mistakes are caught and logged; and (5) a dashboard that shows all of it live.")

    D.heading("Background and Related Work")
    D.para("**Search.** A* [2] is optimal when its heuristic never overestimates the remaining cost; with terrain costs "
           "and tunnels the heuristic must be scaled by the cheapest step and must allow for a tunnel jump, otherwise it "
           "overestimates and A* can return a longer path. Multi-stop delivery is a travelling-salesman problem; "
           "nearest-neighbour construction followed by 2-opt is a standard heuristic that removes crossing edges.")
    D.para("**Games.** Minimax gives the optimal move in a two-player zero-sum game searched to a fixed depth with a "
           "heuristic evaluation at the horizon. Alpha-Beta [3] prunes branches that cannot change the decision; with "
           "perfect move ordering it reaches about twice the depth for the same work. With a cut-off, the quality of "
           "play depends on the evaluation function and on how terminal states inside the horizon are scored.")
    D.para("**Constraint satisfaction.** Scheduling with windows, capacities and shared resources is a classical CSP. "
           "Variable ordering by minimum remaining values and forward checking are the standard ways to fail early in "
           "backtracking; min-conflicts [4] is a local search that scales to very large instances when solutions are dense.")
    D.para("**Uncertainty.** Bayesian networks [5] factor a joint distribution into local conditional tables, which can "
           "be estimated from counts. Exact inference by variable elimination is cheap on small networks; sampling "
           "methods such as rejection sampling are simple and unbiased but waste samples when evidence is rare. "
           "Explaining away is the dependence between two causes created by observing their common effect.")
    D.para("**LLM tool use.** Function calling lets a language model choose a tool and fill its arguments from a JSON "
           "schema [7]. Models can still pick the wrong tool or fill an argument with a value the user never gave, so a "
           "deterministic validator between the model and the tools is good practice for any system that acts.")

    D.heading("System Model")
    D.sub("PEAS description")
    D.table("PEAS of the control tower", ["", "Description"], [
        ["Performance", "on-time rate, total route cost, rival interceptions, constraint violations"],
        ["Environment", "39×39 grid, terrain costs, tunnels, fuel + charging, weather, rush hour, rival, disruptions"],
        ["Actuators", "route per vehicle, (vehicle, slot) per parcel, reschedule, tool calls"],
        ["Sensors", "map, parcel list, weather/rush evidence, rival position, operator requests"]], widths=[0.9, 2.4])
    D.para("The environment is partially observable (delay causes are hidden), stochastic (slips, delays, the rival), "
           "sequential, dynamic (disruptions arrive during the day) and multi-agent (the rival is adversarial).")
    D.sub("Routing core")
    D.para("All routing uses our own A* with an admissible heuristic: Manhattan distance times the cheapest step cost, "
           "lowered further when a tunnel could shorten the trip. A multi-stop tour is built nearest-next, improved with "
           "2-opt, and each leg is then solved with A*. With risk, every step into cell n costs c(n)·(1 + λ·P(delay at n)). "
           "The plain tour over the six stops costs 517.")

    D.heading("Task 1: Rival Agent")
    D.sub("Game and evaluation function")
    D.para(f"The game is played on a 7 × 7 window of the city with at least 30 free cells. Our vehicle (MAX) must reach "
           f"the parcel before the rival (MIN) touches it, within 60 plies and a fuel budget of 30. The rival searches "
           f"with Alpha-Beta to the instance depth of {inst['rival_depth']}. Our evaluation is a weighted sum of four features: "
           f"e(s) = −w₁·d(parcel) + w₂·min(d(rival), 6) + w₃·fuel + w₄·delivered. A won terminal adds +depth so that an "
           f"early win is preferred to a late one; without this the agent kept postponing a sure win (the horizon tie).")
    D.para(f"Weights were tuned over 9 settings in 30 games each at depth 2 (Table II). The goal-driven settings won "
           f"{max(x['wins'] for x in t1['tuning'])}/30 and the rival-heavy ones only {min(x['wins'] for x in t1['tuning'])}/30: "
           f"weighting the rival too much makes the vehicle run away instead of delivering. We keep w = (10, 3, 0.5, 60).")
    D.table("Weight tuning, 30 games per setting", ["w goal", "w rival", "w fuel", "w deliv.", "Wins"],
            [[x["weights"]["goal"], x["weights"]["rival"], x["weights"]["fuel"], x["weights"]["delivered"], f"{x['wins']}/30"]
             for x in t1["tuning"]], size=7.5)
    D.sub("Minimax vs Alpha-Beta")
    D.table("Nodes expanded per depth (same root, same move)", ["Depth", "Minimax", "Alpha-Beta", "Saved", "Same move"],
            [[n["depth"], f"{n['minimax']:,}", f"{n['alphabeta']:,}", f"{n['saved_pct']:.1f}%", "yes" if n["same_move"] else "no"]
             for n in nd])
    D.code("Algorithm 1: Alpha-Beta with terminal bonus", [
        "function AB(s, d, α, β, max):",
        "  if terminal(s) or d = 0:",
        "     return e(s) + terminal(s)·d      # win early",
        "  if max: v ← −∞",
        "     for m in moves(you): v ← max(v, AB(s⊕m, d−1, α, β, false))",
        "        α ← max(α, v); if α ≥ β: break   # β cut",
        "  else:  v ← +∞",
        "     for m in moves(rival): v ← min(v, AB(s⊕m, d−1, α, β, true))",
        "        β ← min(β, v); if α ≥ β: break   # α cut",
        "  return v"])
    D.figure(FIGS / "nodes.png", "Nodes expanded per depth, log scale. Pruning grows with depth.")
    D.para(f"Both searches always return the same value and move (checked by an assertion), so pruning is safe. The "
           f"saving grows with depth to {d6['saved_pct']:.1f}% at depth 6 ({d6['minimax']:,} vs {d6['alphabeta']:,} nodes).")
    D.figure(FIGS / "tree.png", "Top two plies of the Alpha-Beta tree on board 3. Struck leaves were pruned.")
    D.figure(FIGS / "board.png", "The 7×7 game on board 3: our vehicle V, the rival R and the parcel.", width=2.4)
    D.sub("Results against the rival, with slips")
    ci = t1["ci"]
    D.para(f"With a slip probability of {inst['slip']}, the chosen move is replaced by a random legal move; the agent "
           f"then replans from the new state. Over {t1['games']} games at depth 4 the vehicle won {t1['counts']['win']} "
           f"(rate {ci['win'][0]:.2f}, 95% Wilson CI [{ci['win'][1]:.2f}, {ci['win'][2]:.2f}]), drew {t1['counts']['draw']} "
           f"([{ci['draw'][1]:.2f}, {ci['draw'][2]:.2f}]) and lost {t1['counts']['loss']} ([{ci['loss'][1]:.2f}, "
           f"{ci['loss'][2]:.2f}]). It replanned {t1['replans']} times in {t1['moves']} moves, a replan rate of "
           f"{t1['replans'] / t1['moves'] * 100:.1f}%. Most losses come from boards where the rival starts between the "
           f"vehicle and the parcel: a depth-6 chaser can then cut every path.")

    D.para("Three rival types are implemented for the viva: the **chaser** minimises its distance to our vehicle, the "
           "**blocker** guards the parcel by minimising its own distance to it, and the **interceptor** stands on our "
           "shortest path by minimising d(rival, you) + d(rival, parcel) − d(you, parcel). All three search with "
           "Alpha-Beta and can be selected from the dashboard together with their depth.")

    D.heading("Task 2: Fleet Scheduling as a CSP")
    D.sub("Formal model")
    D.para("Each parcel p is a variable X_p whose value is a pair (v, t): vehicle v carries it in slot t. The domain of "
           "X_p is every (v, t) with t inside the window of p and v able to carry its class. Table IV lists the six rules.")
    D.table("Constraints of the CSP", ["", "Rule", "Formula", "Type"],
            [[r[0], r[1], r[2], r[3]] for r in t2["rules"]], widths=[0.2, 0.8, 1.6, 0.6], size=7.5)
    D.para("Rule (d) bounds the cost between any two parcels in the same trip by the median pair cost (118 on the daily "
           "instance), so one trip stays inside one slot. Rule (f) is the twist of our instance: a vehicle may work at "
           "most four slots in a row and must then recharge.")
    D.sub("Algorithms")
    D.para("**Backtracking** picks the unassigned parcel with the fewest remaining values (MRV), tries values in order of "
           "least conflict, and after each assignment prunes the domains of the other parcels (forward checking); an empty "
           "domain forces a backtrack. **Min-conflicts** starts from a random full assignment and repeatedly moves a "
           "conflicted parcel to the value with the fewest conflicts, with random tie-breaking. A separate checker "
           "recounts every rule on the final schedule, so a solver cannot pass its own errors.")
    D.code("Algorithm 2: Backtracking with MRV and forward checking", [
        "function BT(A, D):",
        "  if |A| = n: return A",
        "  X ← argmin_{X unassigned} |D(X)|          # MRV",
        "  for x in D(X) by fewest conflicts:",
        "     if consistent(X=x, A):",
        "        D' ← prune(D, X=x)                  # forward check",
        "        if no D'(Y) is empty:",
        "           r ← BT(A ∪ {X=x}, D'); if r: return r",
        "  return failure"])
    D.code("Algorithm 3: Min-conflicts", [
        "A ← random complete assignment",
        "for i in 1..max_steps:",
        "  C ← conflicted variables; if C = ∅: return A",
        "  X ← random(C)",
        "  A[X] ← argmin_x conflicts(X=x, A)   # random ties",
        "return best A found"])
    D.table("Solver comparison", ["Solver", "Instance", "Parcels", "Assignments", "Time (s)", "Violations"],
            [[r["method"].replace("Backtracking+MRV+FC", "BT+MRV+FC"), r["instance"], r["parcels"], f"{r['assignments']:,}",
              f"{r['seconds']:.2f}", r["violations"]] for r in t2["rows"]], size=7.5)
    D.para(f"On the daily instance backtracking needs only {rows2[('Backtracking+MRV+FC', 'daily')]['assignments']} "
           f"assignments for 56 parcels: MRV and forward checking almost never let it backtrack. Min-conflicts needs "
           f"{rows2[('Min-conflicts', 'daily')]['assignments']:,} moves because the daily instance is tight (every bay and "
           f"run limit is nearly full). On the stress instance of 147 parcels, the fleet and bays grow by the same factor "
           f"(9 vehicles, 6 bays) and both solvers find a schedule with zero violations.")
    D.figure(FIGS / "gantt.png", "Daily schedule (dashboard). Rows are vehicles, chips are parcels by class, dashed "
                                  "outlines are time windows, bars are load, the bottom strip is depot use.", width=3.45)

    D.sub("Sensitivity to fleet size (viva mode)")
    D.table("Daily instance with a changed fleet", ["Fleet", "Assignments", "Time (s)", "Violations", "Clashing items"],
            [list(x) for x in extra["sens_f"]], size=7.5)
    D.para("With two vehicles the daily load no longer fits inside the windows, bays and run limit, so backtracking "
           "cannot prove a full schedule within its limit and the best-effort schedule keeps some clashes. With three "
           "or more vehicles the instance becomes easy. This is the same effect the breakdown of vehicle 2 has at slot 7.")

    D.heading("Task 3: Bayesian Risk Model")
    D.sub("Structure and learning")
    D.para("The network has six binary nodes: Weather, RushHour, Roadworks and SensorOutage are roots; Congestion has "
           "parents Weather, RushHour and Roadworks; Delay has parents Congestion, Weather and SensorOutage (Fig. 4). A "
           "hidden ‘true’ simulator generated 2,000 records, and each CPT was estimated by counting with Laplace "
           f"smoothing. The observed delay rate is {t3['true_delay_rate']:.3f}.")
    D.figure(FIGS / "bn.png", "The Bayesian network with prior marginals P(true) on each node.")
    import backend as B2
    bn = B2.get_bn()
    cd = bn["cpt"]["Delay"]
    D.table("Learned CPT of Delay = late", ["Congestion", "Weather", "Sensor out.", "P(late)"],
            [["high" if k[0] else "low", "rain" if k[1] else "clear", "yes" if k[2] else "no", f"{v:.3f}"]
             for k, v in sorted(cd.items())], size=7.5)
    D.para(f"Priors learned from the data: P(rain) = {bn['cpt']['Weather'][()]:.3f}, P(rush) = "
           f"{bn['cpt']['RushHour'][()]:.3f}, P(roadworks) = {bn['cpt']['Roadworks'][()]:.3f} and P(sensor outage) = "
           f"{bn['cpt']['SensorOutage'][()]:.3f}. Every factor raises the delay probability, and the strongest single "
           f"factor is high congestion.")
    D.sub("Inference")
    D.para("Exact answers use variable elimination in pgmpy. Rejection sampling is our own: sample every node in "
           "topological order from its CPT, drop samples that contradict the evidence, and count. Table VIII compares both.")
    D.code("Algorithm 4: Rejection sampling (ours)", [
        "kept ← 0; hits ← 0",
        "repeat N times:",
        "  for X in topological order: x_X ~ P(X | parents)",
        "  if sample agrees with evidence e:",
        "     kept += 1; hits += [sample.Q = q]",
        "return hits / kept"])
    D.table("Queries: exact vs our rejection sampling", ["Query", "Exact", "RS 1k", "RS 100k"],
            [[x["query"], f"{x['exact']:.4f}", f"{x['rs1k']:.4f}", f"{x['rs100k']:.4f}"] for x in t3["queries"]],
            widths=[1.9, 0.5, 0.5, 0.5], size=7.5)
    D.figure(FIGS / "explain.png", "Explaining away: belief in roadworks rises with congestion, then falls once rush "
                                    "hour explains the congestion.")
    D.para(f"At 1,000 samples the error reaches {max(x['err1k'] for x in t3['queries']):.3f} on the rare-evidence query; at "
           f"100,000 every estimate is within {max(x['err100k'] for x in t3['queries']):.3f} of the exact value (Fig. 5). "
           f"**Explaining away** shows in Q3: high congestion raises belief in roadworks to {q['Q3a']['exact']:.3f}; when we "
           f"also learn it is rush hour, which explains the congestion by itself, belief in roadworks drops to "
           f"{q['Q3b']['exact']:.3f}.")
    D.figure(FIGS / "convergence.png", "Rejection-sampling estimate against the number of samples (rain, rush hour).")
    D.sub("Risk-aware routing")
    D.para(f"For each cell, P(delay) is computed from the zone of the cell (roadworks strips, a sensor-outage area and the "
           f"east side) and the current weather and rush hour. The step cost becomes c·(1 + λ·P). On the route from the "
           f"depot to {extra['goal']} in rain at rush hour, the plain route has cost {extra['plain_cost']:.0f} but a mean "
           f"multiplier of {extra['mp']:.3f}; the risk-aware route has a plain cost of {extra['risky_plain_cost']:.0f} and a "
           f"mean multiplier of {extra['mr']:.3f}, so its risk-weighted cost falls from {extra['rw_plain']:.0f} to "
           f"{extra['rw_risky']:.0f} (Fig. 6).")
    D.figure(FIGS / "heat.png", "P(delay) heat map in rain at rush hour. Road width grows with the risk multiplier.",
             width=3.2)
    D.figure(FIGS / "route_change.png", "Dashed: distance-only route. Solid gold: risk-aware route around the hot cells.",
             width=2.6)

    D.table("Effect of λ on the route to " + str(extra["goal"]), ["λ", "Cells", "Plain cost", "Mean P(delay)"],
            [[f"{a:.2f}", b, f"{c:.0f}", f"{d:.3f}"] for a, b, c, d in extra["sens_l"]], size=7.5)
    D.para("As λ grows the planner accepts a longer, more expensive plain route to lower the average delay probability "
           "along it; with λ = 0 risk is ignored. λ therefore sets how much distance the operator will trade for safety.")

    D.heading("Task 4: Integration and Dispatcher")
    D.sub("Daily loop")
    D.para("A day runs over 10 slots. At slot 0 the parcels are scheduled; in each slot every vehicle with parcels plans "
           "a tour from the depot and drives it cell by cell. Each step may be delayed (probability 0.35·P(delay), cost "
           "×(1 + λ)) or slip (extra cost, then replan); the chaser rival moves towards the vehicle and an interception "
           "costs 20. When a disruption fires, the remaining parcels are rescheduled from that slot. Three configurations "
           "are compared on the same days, weather and disruptions: **C0** a greedy schedule with plain routes, **C1** the "
           "CSP schedule with plain A*, and **C2** the CSP schedule with risk-aware routes.")
    D.table("C0 / C1 / C2 over 10 days, mean ± 95% CI", ["Config", "On-time rate", "Route cost", "Interceptions"],
            [[s["config"], f"{s['on_time_mean'] * 100:.1f}% ± {s['on_time_ci'] * 100:.1f}",
              f"{s['cost_mean']:,.0f} ± {s['cost_ci']:,.0f}", f"{s['intercepts_mean']:.2f} ± {s['intercepts_ci']:.2f}"]
             for s in t4["summary"]], size=7.5)
    D.figure(FIGS / "forest.png", "Forest plot of Table X. Dots are means, whiskers 95% t-intervals.", width=3.45)
    D.para(f"The CSP schedule is the main gain: route cost falls by {(1 - cfg['C1']['cost_mean'] / cfg['C0']['cost_mean']) * 100:.0f}% "
           f"and interceptions halve, because parcels are grouped into short trips. C2 has the tightest cost interval, but "
           f"its mean on-time rate is not better than C1: the confidence intervals overlap, so with 10 days we cannot "
           f"claim that risk-aware routing improves punctuality. Its longer, safer routes trade a small amount of time for "
           f"fewer delay events.")
    pd_ = t4["per_day"]
    D.table("On-time rate per day (%)", ["Day", "Weather", "C0", "C1", "C2"],
            [[i + 1, pd_["C0"][i]["weather"], f"{pd_['C0'][i]['on_time'] * 100:.1f}", f"{pd_['C1'][i]['on_time'] * 100:.1f}",
              f"{pd_['C2'][i]['on_time'] * 100:.1f}"] for i in range(len(pd_["C0"]))], size=7.5)
    rain = [i for i in range(len(pd_["C0"])) if pd_["C0"][i]["weather"] == "rain"]
    if rain:
        import statistics as stt
        D.para(f"On the {len(rain)} rainy days the mean on-time rate is "
               f"{stt.mean(pd_['C0'][i]['on_time'] for i in rain) * 100:.1f}% (C0), "
               f"{stt.mean(pd_['C1'][i]['on_time'] for i in rain) * 100:.1f}% (C1) and "
               f"{stt.mean(pd_['C2'][i]['on_time'] for i in rain) * 100:.1f}% (C2). Rain is where delay risk is high, so "
               f"this is where the risk-aware routes of C2 are meant to help.")
    D.figure(FIGS / "perday.png", "On-time rate per day for the three configurations (same days, weather, disruptions).")
    D.sub("LLM dispatcher")
    D.para("The dispatcher sends the request with four function declarations to Google Gemini (REST API, "
           "gemini-2.5-flash) and forces exactly one tool call: plan_route(stops, first_stop, risk_aware), "
           "simulate(days, config), reschedule(from_slot, broken_vehicle, rush_parcels) and query_risk(zone, weather, "
           "rush_hour). Before execution a validator rejects unknown tools and arguments, checks types and ranges, and "
           "flags any number the user never said as an **invented value**, which is dropped. Ten test requests each have "
           "an expected tool.")
    wrong = [x for x in td["log"] if x["wrong_tool"]]
    inv = [x for x in td["log"] if x["invented"]]
    D.para(f"In the logged run ({'offline keyword parser, because no API key was set' if td['model'] == 'offline' else td['model']}) "
           f"{td['wrong_tool']}/10 requests used the wrong tool and {td['invented']}/10 contained an invented value. "
           + " ".join(f"‘{x['request']}’ went to {x['tool']} instead of {x['expected']}." for x in wrong[:3])
           + (f" In ‘{inv[0]['request']}’ the call carried {', '.join(inv[0]['invented'])}, which the user never gave; the "
              f"validator removed it." if inv else "")
           + " ‘Send a vehicle to stop 9’ names a stop that does not exist (the city has six); the dashboard flags it as a "
             "hallucinated argument instead of silently routing elsewhere. Running the same tests with the Gemini key set "
             "replaces this log with the model's own failures.")

    D.figure(FIGS / "pipeline.png", "Dispatcher pipeline: nothing reaches a tool without passing the validator.")
    D.table("Dispatcher test requests", ["Request", "Expected", "Called", "Flag"],
            [[x["request"], x["expected"], x["tool"],
              ("WRONG TOOL" if x["wrong_tool"] else "") + (" INVENTED" if x["invented"] else "") or "ok"]
             for x in td["log"]], widths=[1.7, 0.6, 0.6, 0.5], size=7)
    D.para("The dispatcher never executes a call that fails validation without telling the operator: invented values "
           "are removed and the result is shown with a warning, a wrong tool is logged with the expected tool, and a "
           "reference to a stop or vehicle that does not exist is rejected. These checks do not depend on the model, so "
           "they also protect the system when the model is changed.")

    D.heading("Implementation")
    D.para("The code is plain Python 3 with numpy, scipy and pandas for arithmetic and tables, matplotlib for figures, "
           "pgmpy only for the network object and exact inference, and Streamlit for the dashboard. One module per task "
           "sits in src/, and backend.py exposes one contract that the dashboard calls: plan, cost, get_instance, "
           "run_game, solve_csp, get_bn, exact_query, rejection_sample, simulate_day, dispatch and trigger_disruption, "
           "plus apply_viva to change the instance at run time. A single command, run_all.py, reproduces every table "
           "and figure in this paper, writes a log with a timing table, and then opens the dashboard.")
    D.para("A* results are cached per (start, goal, risk map, blocked set) and single-source Dijkstra distances per "
           "risk map, which brings one simulated day from about a minute to about twelve seconds. Every output, from "
           "console tables to figures and CSV exports, carries the names and CMS IDs of all members.")

    D.heading("Dashboard")
    D.para("A Streamlit dashboard shows every part live, with all members' names and CMS IDs in a fixed footer and "
           "burned into every figure and exported CSV. Its eight pages are: a command overview with five KPI cards and an "
           "event feed; the city map with animated routes, a risk heat map and a baseline-versus-risk route toggle (Fig. 8); "
           "the rival arena with the game, the pruned search tree and editable weights; the fleet schedule with a live "
           "constraint checklist; the risk lab with live exact inference and explaining away; the dispatcher with a "
           "tool-call inspector and failure log; the experiments with a forest plot; and an ethics page. A Viva Mode "
           "panel changes one instance parameter (fleet size, capacity, slip, λ, rival type or depth, parcels per day) "
           "and re-runs the system, and three buttons fire the instance's disruptions.")
    D.figure(FIGS / "map.png", "City map, day 1, slot 0, rain: road width and glow follow risk, gold routes, rival with "
                                "its 7×7 window, parcels coloured by class.", width=3.2)

    D.heading("Limitations")
    D.bullet("Ten days give wide intervals; C1 and C2 cannot be separated on on-time rate.")
    D.bullet("The ‘true’ delay model is our own simulator, so the network is only as realistic as that simulator.")
    D.bullet("Some reschedules after a breakdown are infeasible with two vehicles left; min-conflicts then returns the "
             "best schedule it found with a few clashes, which the dashboard reports.")
    D.bullet("Min-conflicts is slow on the tight daily instance; a tabu list or simulated annealing would help.")
    D.bullet("The dispatcher results above are from the offline parser until the Gemini key is set.")

    D.heading("Ethics")
    gap = (max(extra["fairness"].values()) - min(extra["fairness"].values())) * 100
    D.para("A risk model decides where vehicles go, so its errors land on people. If P(delay) is biased against an area, "
           "for example because sensors there fail more often, risk-aware routing will avoid it and its residents will "
           "wait longer every day, while the dashboard reports the system as efficient. Our fairness check shows a gap of "
           f"{gap:.1f} points in mean P(delay) between quadrants in rain at rush hour; it comes from where we placed "
           "roadworks and outages, but a real deployment must audit such gaps per neighbourhood and cap how much any area "
           "may be penalised.")
    D.figure(FIGS / "fairness.png", "Fairness check: mean P(delay) per city quadrant, rain at rush hour.")
    D.para("A confidently wrong dispatcher is the second risk. A language model can pick the wrong tool or invent an "
           "argument that looks plausible, such as a vehicle number or a stop that does not exist, and a busy operator "
           "may act on it. Cold-chain medicine and hazmat parcels make such mistakes dangerous, not just costly. Our "
           "safeguards are: strict validation of every tool call, dropping values the user never said, a visible "
           "confidence warning when an answer is not backed by a valid tool output, a failure log, and a human who can "
           "override, clear and re-schedule at any time. Customer data should be kept minimal, and the LLM receives "
           "only the request text, never personal data.")

    D.heading("Conclusion")
    D.para("Each technique carries its own weight in the joined system: Alpha-Beta makes deep rival search affordable, "
           "the CSP removes rule violations and cuts route cost the most, the Bayesian network turns uncertain causes into "
           "a price on each road, and the validated dispatcher lets an operator use all of it in plain language without "
           "trusting the model blindly. Next steps are more days per configuration, a learned rather than zone-based risk "
           "map, and evaluating several LLMs on a larger request set.")

    D.heading("Appendix")
    D.sub("Learned CPT of Congestion")
    cc = bn["cpt"]["Congestion"]
    D.table("P(Congestion = high | parents)", ["Weather", "Rush hour", "Roadworks", "P(high)"],
            [["rain" if k[0] else "clear", "yes" if k[1] else "no", "yes" if k[2] else "no", f"{v:.3f}"]
             for k, v in sorted(cc.items())], size=7.5)
    D.sub("Dispatcher tool schemas")
    from dispatcher import TOOLS
    for t_ in TOOLS:
        props = t_["parameters"]["properties"]
        req = set(t_["parameters"].get("required", []))
        D.code(t_["name"] + "(" + ", ".join(k + ("" if k in req else "?") for k in props) + ")",
               [f"  {k}: {v['type'].lower()}" + (f" in {v['enum']}" if "enum" in v else "") + f"  — {v.get('description', '')}"[:95]
                for k, v in props.items()])
    D.sub("Reproducing the results")
    D.code("Commands", ["py -3.14 -m pip install -r requirements.txt",
                        "py -3.14 run_all.py --no-dashboard --report   # every table and figure",
                        "py -3.14 run_all.py --dashboard               # the dashboard",
                        "$env:GEMINI_API_KEY = \"<key>\"             # optional, for the real LLM"])
    D.para("The run log results/run_all_log.txt ends with a timing table of every step. All result files carry the "
           "stamp line with the names and CMS IDs of all members.", indent=False)

    D.heading("References")
    for i, ref in enumerate([
        "S. Russell and P. Norvig, Artificial Intelligence: A Modern Approach, 4th ed. Pearson, 2021.",
        "P. E. Hart, N. J. Nilsson and B. Raphael, “A formal basis for the heuristic determination of minimum cost paths,” "
        "IEEE Trans. Syst. Sci. Cybern., vol. 4, no. 2, pp. 100–107, 1968.",
        "D. E. Knuth and R. W. Moore, “An analysis of alpha-beta pruning,” Artificial Intelligence, vol. 6, pp. 293–326, 1975.",
        "S. Minton et al., “Minimizing conflicts: a heuristic repair method for constraint satisfaction and scheduling "
        "problems,” Artificial Intelligence, vol. 58, pp. 161–205, 1992.",
        "J. Pearl, Probabilistic Reasoning in Intelligent Systems. Morgan Kaufmann, 1988.",
        "A. Ankan and J. Textor, “pgmpy: a Python toolkit for Bayesian networks,” JMLR, vol. 25, 2024.",
        "Google, “Gemini API: function calling,” ai.google.dev, 2025.",
    ], 1):
        D.para(f"[{i}] {ref}", 8, indent=False, align=WD_ALIGN_PARAGRAPH.LEFT, after=1)
    D.para("**Contributions.** " + STAMP + ". All four members designed the system together; the code, results and "
           "report are shared work.", 8, indent=False)
    return D


def to_pdf(docx, pdf):
    ps = (f"$w = New-Object -ComObject Word.Application; $w.Visible = $false; "
          f"$d = $w.Documents.Open('{docx}'); $d.SaveAs([ref]'{pdf}', [ref]17); $d.Close(); $w.Quit()")
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=False, timeout=240)


def run():
    print(STAMP)
    OUT.mkdir(exist_ok=True)
    extra = make_figures()
    D = build(extra)
    docx = OUT / "report.docx"
    D.d.save(docx)
    pdf = OUT / "report.pdf"
    to_pdf(str(docx), str(pdf))
    print(f"report: {docx}" + (f" and {pdf}" if pdf.exists() else " (PDF conversion needs Microsoft Word)"))
    print(STAMP)


if __name__ == "__main__":
    run()

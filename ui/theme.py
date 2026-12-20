"""Design system: palette, type, CSS injection, matplotlib style and the stamp() helper."""
import matplotlib as mpl
import streamlit as st

import backend as B

# ----------------------------------------------------------------------------- palette
OBSIDIAN = "#0B0C0F"
GRAPHITE = "#14161B"
GRAPHITE_2 = "#1A1D23"
HAIRLINE = "#2A2D35"
GOLD = "#C9A961"
GOLD_SOFT = "#8C7643"
GOLD_DIM = "#4A4030"
IVORY = "#F4EFE6"
MUTED = "#8A8D96"
EMERALD = "#3FB68B"
AMBER = "#E0A84C"
CRIMSON = "#D14B5A"
STEEL = "#7D93B8"
VEHICLE_TINTS = [GOLD, "#D9C9A3", "#9DB4C0", "#B89BC9", "#E0A84C"]
CLASS_COLOURS = {"standard": "#D9C9A3", "fragile": "#B89BC9", "cold_chain": "#7FB7C9", "hazmat": AMBER}
SERIF, SANS, MONO = "Cormorant Garamond", "Inter", "JetBrains Mono"


def stamp():
    """Names and CMS IDs of every member, as one line (required on every output)."""
    return " · ".join(f"{n}, {c}" for n, c in B.MEMBERS)


# ----------------------------------------------------------------------------- matplotlib
def mpl_style():
    mpl.rcParams.update({
        "figure.facecolor": GRAPHITE, "axes.facecolor": GRAPHITE, "savefig.facecolor": GRAPHITE,
        "axes.edgecolor": HAIRLINE, "axes.labelcolor": MUTED, "axes.titlecolor": IVORY,
        "axes.grid": True, "grid.color": GOLD_DIM, "grid.linewidth": 0.4, "grid.alpha": 0.6,
        "xtick.color": MUTED, "ytick.color": MUTED, "text.color": IVORY, "legend.frameon": False,
        "legend.labelcolor": IVORY, "font.family": ["DejaVu Sans"], "font.size": 9,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.prop_cycle": mpl.cycler(color=[GOLD, STEEL, EMERALD, CRIMSON, AMBER, "#B89BC9"]),
    })


def burn_stamp(fig):
    """Stamp every matplotlib figure, bottom-right (kept in every exported PNG)."""
    fig.text(0.995, 0.004, stamp(), ha="right", va="bottom", fontsize=5.5, color=MUTED, family="DejaVu Sans")
    return fig


# ----------------------------------------------------------------------------- CSS
CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@400;500;600;700&family=Inter:wght@300;400;500;600&family=JetBrains+Mono:wght@400;500&display=swap');

html, body, [data-testid="stAppViewContainer"], .stApp {{ background:{OBSIDIAN} !important; color:{IVORY};
  font-family:'{SANS}', sans-serif; font-feature-settings:"tnum" 1, "lnum" 1; }}
[data-testid="stAppViewContainer"] {{ background:
  radial-gradient(1200px 500px at 85% -10%, rgba(201,169,97,0.07), transparent 60%),
  radial-gradient(900px 400px at -10% 110%, rgba(201,169,97,0.05), transparent 60%), {OBSIDIAN} !important; }}
#MainMenu, footer, [data-testid="stToolbarActions"], [data-testid="stMainMenu"], [data-testid="stAppDeployButton"],
[data-testid="stDecoration"], [data-testid="stStatusWidget"] {{ display:none !important; }}
/* keep the header (it holds the sidebar re-open button) but make it invisible and click-through */
header[data-testid="stHeader"] {{ background:transparent !important; height:2.6rem; pointer-events:none; }}
header[data-testid="stHeader"] [data-testid="stToolbar"] {{ background:transparent !important; }}
[data-testid="stExpandSidebarButton"], [data-testid="stSidebarCollapseButton"] button {{ pointer-events:auto;
  color:{GOLD} !important; }}
[data-testid="stExpandSidebarButton"] {{ background:{GRAPHITE} !important; border:1px solid {GOLD} !important;
  border-radius:999px !important; box-shadow:0 0 12px rgba(201,169,97,.35); }}
[data-testid="stExpandSidebarButton"] svg, [data-testid="stSidebarCollapseButton"] svg {{ fill:{GOLD} !important; color:{GOLD} !important; }}
.block-container {{ padding: 1.6rem 2.6rem 4.6rem 2.6rem !important; max-width: 100% !important;
  animation: fadeIn .55s ease both; }}
@keyframes fadeIn {{ from {{ opacity:0; transform: translateY(6px); }} to {{ opacity:1; transform:none; }} }}
h1, h2, h3, h4 {{ font-family:'{SERIF}', serif !important; color:{IVORY} !important; font-weight:500 !important; letter-spacing:.01em; }}
p, li, label {{ font-family:'{SANS}', sans-serif; }}
code, pre, .mono {{ font-family:'{MONO}', monospace !important; }}

/* top bar */
.ct-topbar {{ display:flex; align-items:center; gap:22px; padding:0 0 16px; margin:0 0 6px;
  border-bottom:1px solid {HAIRLINE}; white-space:nowrap; flex-wrap:nowrap; }}
.ct-mono {{ width:36px; height:36px; border:1px solid {GOLD}; border-radius:50%; display:flex; align-items:center;
  justify-content:center; font-family:'{SERIF}', serif; color:{GOLD}; font-size:15px; letter-spacing:.08em;
  box-shadow: inset 0 0 12px rgba(201,169,97,.15); }}
.ct-title {{ font-family:'{SERIF}', serif; font-size:20px; letter-spacing:.32em; color:{IVORY}; font-weight:500; }}
.ct-title b {{ color:{GOLD}; font-weight:500; }}
.ct-spacer {{ flex:1; }}
.ct-meta {{ font-family:'{MONO}', monospace; font-size:12px; color:{MUTED}; letter-spacing:.08em; }}
.ct-meta b {{ color:{IVORY}; font-weight:500; }}
.pill {{ display:inline-flex; align-items:center; gap:8px; padding:5px 14px; border-radius:999px; font-size:11px;
  letter-spacing:.14em; text-transform:uppercase; border:1px solid; font-weight:500; font-family:'{SANS}', sans-serif; }}
.pill .dot {{ width:7px; height:7px; border-radius:50%; background:currentColor; animation:pulse 1.8s infinite; }}
.pill.ok {{ color:{EMERALD}; border-color:rgba(63,182,139,.45); background:rgba(63,182,139,.07); }}
.pill.alert {{ color:{CRIMSON}; border-color:rgba(209,75,90,.55); background:rgba(209,75,90,.09); }}
.pill.gold {{ color:{GOLD}; border-color:rgba(201,169,97,.45); background:rgba(201,169,97,.06); }}
@keyframes pulse {{ 0% {{ box-shadow:0 0 0 0 currentColor; }} 70% {{ box-shadow:0 0 0 9px transparent; }} 100% {{ box-shadow:0 0 0 0 transparent; }} }}

/* footer stamp */
.ct-footer {{ position:fixed; bottom:0; left:0; right:0; z-index:1000; padding:9px 2.4rem; display:flex;
  justify-content:space-between; background:rgba(11,12,15,.95); border-top:1px solid {HAIRLINE};
  font-family:'{MONO}', monospace; font-size:11px; color:{MUTED}; letter-spacing:.04em; }}
.ct-footer b {{ color:{GOLD}; font-weight:400; }}

/* labels, panels, cards */
.micro {{ font-size:11px; letter-spacing:.14em; text-transform:uppercase; color:{MUTED}; font-weight:500; }}
.panel {{ background:{GRAPHITE}; border:1px solid {HAIRLINE}; border-radius:14px; padding:20px 22px; margin-bottom:16px; }}
.panel h4 {{ margin:0 0 4px 0 !important; font-size:22px !important; }}
.section-title {{ display:flex; align-items:baseline; gap:14px; margin:4px 0 14px 0; }}
.section-title .num {{ font-family:'{SERIF}', serif; color:{GOLD}; font-size:17px; letter-spacing:.2em; }}
.section-title h2 {{ margin:0 !important; padding:0 !important; font-size:36px !important; }}
.section-title .rule {{ flex:1; height:1px; background:linear-gradient(90deg, {GOLD_SOFT}, transparent); }}
.kpi {{ position:relative; background:linear-gradient(180deg, {GRAPHITE_2}, {GRAPHITE}); border:1px solid {HAIRLINE};
  border-radius:14px; padding:16px 18px 8px; overflow:hidden;
  box-shadow: inset 0 1px 0 rgba(201,169,97,.08), inset 0 0 44px rgba(201,169,97,.035); }}
.kpi:before {{ content:""; position:absolute; top:0; left:16px; right:16px; height:1px;
  background:linear-gradient(90deg, transparent, {GOLD}, transparent); }}
.kpi .value {{ font-family:'{SERIF}', serif; font-size:46px; line-height:1.05; color:{IVORY}; font-weight:500;
  font-variant-numeric: tabular-nums lining-nums; text-align:right; }}
.kpi .value small {{ font-size:18px; color:{MUTED}; margin-left:4px; }}
.kpi .delta {{ font-family:'{MONO}', monospace; font-size:11.5px; text-align:right; }}
.kpi svg {{ display:block; margin-top:6px; }}
.up {{ color:{EMERALD}; }} .down {{ color:{CRIMSON}; }} .flat {{ color:{MUTED}; }}
.big-num {{ font-family:'{SERIF}', serif; font-size:80px; line-height:1; color:{GOLD}; font-variant-numeric: tabular-nums; }}
.feed {{ max-height:640px; overflow-y:auto; padding-right:6px; }}
.feed .item {{ display:flex; gap:14px; padding:11px 0; border-bottom:1px solid {HAIRLINE}; font-size:14px; line-height:1.45; }}
.feed .t {{ font-family:'{MONO}', monospace; color:{GOLD}; font-size:11.5px; min-width:62px; padding-top:2px; }}
.feed .tag {{ font-size:10px; letter-spacing:.14em; text-transform:uppercase; display:block; margin-bottom:2px; }}
.badge {{ display:inline-block; padding:2px 9px; border-radius:4px; font-family:'{MONO}', monospace; font-size:10.5px;
  letter-spacing:.08em; border:1px solid; margin-right:6px; }}
.badge.red {{ color:{CRIMSON}; border-color:{CRIMSON}; background:rgba(209,75,90,.10); }}
.badge.green {{ color:{EMERALD}; border-color:rgba(63,182,139,.6); background:rgba(63,182,139,.08); }}
.badge.gold {{ color:{GOLD}; border-color:{GOLD_SOFT}; }}
.check {{ display:flex; align-items:center; gap:12px; padding:9px 0; border-bottom:1px solid {HAIRLINE}; font-size:14px; }}
.check .mark {{ font-family:'{MONO}', monospace; font-size:15px; width:18px; }}
.empty {{ text-align:center; padding:46px 10px; color:{MUTED}; }}
.empty .icon {{ font-family:'{SERIF}', serif; color:{GOLD}; font-size:36px; }}
.chat-user {{ background:{GRAPHITE_2}; border:1px solid {HAIRLINE}; border-radius:14px 14px 4px 14px; padding:12px 16px;
  margin:12px 0 10px 14%; font-size:15px; }}
.chat-bot {{ border-left:2px solid {GOLD}; padding:6px 0 6px 18px; margin:10px 6% 16px 0; font-size:15px; }}
.inspector {{ background:#0F1014; border:1px solid {HAIRLINE}; border-radius:12px; padding:14px 16px; font-family:'{MONO}', monospace;
  font-size:12px; color:{IVORY}; white-space:pre-wrap; margin:10px 0 14px; line-height:1.55; }}
.inspector .k {{ color:{MUTED}; }}
.banner {{ border:1px solid {AMBER}; color:{AMBER}; background:rgba(224,168,76,.08); border-radius:10px; padding:8px 14px;
  font-size:12.5px; letter-spacing:.04em; margin:6px 0 10px; }}
.legend-row {{ display:flex; gap:18px; flex-wrap:wrap; font-size:12px; color:{MUTED}; margin-top:8px; }}
.legend-row i {{ display:inline-block; width:10px; height:10px; margin-right:6px; vertical-align:-1px; }}
.serif-lg {{ font-family:'{SERIF}', serif; font-size:26px; color:{IVORY}; }}
table.lux {{ width:100%; border-collapse:collapse; font-size:13.5px; }}
table.lux th {{ text-align:right; font-weight:500; font-size:10.5px; letter-spacing:.14em; text-transform:uppercase; color:{MUTED};
  border-bottom:1px solid {GOLD_SOFT}; padding:8px 10px; }}
table.lux th:first-child, table.lux td:first-child {{ text-align:left; }}
table.lux td {{ text-align:right; padding:9px 10px; border-bottom:1px solid {HAIRLINE}; font-family:'{MONO}', monospace;
  font-variant-numeric: tabular-nums; }}

/* streamlit widgets */
[data-testid="stSidebar"] {{ background:{GRAPHITE} !important; border-right:1px solid {HAIRLINE}; }}
[data-testid="stSidebar"] .stButton > button {{ padding:.4rem .5rem; }}
[data-testid="stSidebar"] .stButton > button p {{ font-size:10.5px; letter-spacing:.08em; white-space:nowrap; }}
[data-testid="stSidebar"] [data-testid="stSidebarContent"] {{ padding-top: 0.6rem; }}
.stTabs [data-baseweb="tab-list"] {{ gap:30px; border-bottom:1px solid {HAIRLINE}; }}
.stTabs [data-baseweb="tab"] {{ background:transparent !important; padding:12px 2px !important; color:{MUTED}; }}
.stTabs [data-baseweb="tab"] p {{ font-size:12px !important; letter-spacing:.17em; text-transform:uppercase; font-weight:500; }}
.stTabs [aria-selected="true"] p {{ color:{IVORY} !important; }}
.stTabs [data-baseweb="tab-highlight"] {{ background:{GOLD} !important; height:1px !important; }}
.stTabs [data-baseweb="tab-border"] {{ display:none; }}
.stButton > button, .stDownloadButton > button {{ background:transparent; color:{GOLD}; border:1px solid {GOLD_SOFT};
  border-radius:999px; padding:.45rem 1.25rem; font-weight:500; transition: all .25s ease; }}
.stButton > button p, .stDownloadButton > button p {{ letter-spacing:.12em; text-transform:uppercase; font-size:11.5px; }}
.stButton > button:hover, .stDownloadButton > button:hover {{ background:{GOLD}; color:{OBSIDIAN}; border-color:{GOLD};
  box-shadow:0 0 26px rgba(201,169,97,.28); }}
.stButton > button[kind="primary"] {{ background:{GOLD}; color:{OBSIDIAN}; border-color:{GOLD}; }}
.stButton > button[kind="primary"]:hover {{ background:{IVORY}; }}
[data-baseweb="select"] > div, .stTextInput input, .stNumberInput input {{ background:{OBSIDIAN} !important;
  border-color:{HAIRLINE} !important; color:{IVORY} !important; border-radius:10px !important; }}
.stSlider [role="slider"] {{ background:{GOLD} !important; box-shadow:0 0 0 4px rgba(201,169,97,.15) !important; }}
[data-testid="stExpander"] {{ border:1px solid {HAIRLINE} !important; border-radius:12px !important; background:{GRAPHITE}; }}
[data-testid="stDataFrame"] {{ border:1px solid {HAIRLINE}; border-radius:12px; }}
.stProgress > div > div > div > div {{ background: linear-gradient(90deg, {GOLD_SOFT}, {GOLD}) !important; }}
[data-testid="stChatInput"] {{ border-color:{GOLD_SOFT} !important; }}
::-webkit-scrollbar {{ width:8px; height:8px; }} ::-webkit-scrollbar-track {{ background:{OBSIDIAN}; }}
::-webkit-scrollbar-thumb {{ background:{HAIRLINE}; border-radius:8px; }} ::-webkit-scrollbar-thumb:hover {{ background:{GOLD_SOFT}; }}
[data-testid="stToast"] {{ background:{GRAPHITE} !important; border:1px solid {GOLD_SOFT} !important; color:{IVORY} !important; }}
</style>
"""


def inject():
    st.markdown(CSS, unsafe_allow_html=True)
    mpl_style()


def footer():
    st.markdown(f'<div class="ct-footer"><span>SMART CITY · CONTROL TOWER · CS-370 SEMESTER PROJECT</span>'
                f'<span><b>◆</b> {stamp()}</span></div>', unsafe_allow_html=True)


def section(num, title, sub=None):
    st.markdown(f'<div class="section-title"><span class="num">{num}</span><h2>{title}</h2><span class="rule"></span></div>'
                + (f'<div class="micro" style="margin:-6px 0 18px">{sub}</div>' if sub else ""), unsafe_allow_html=True)


def empty(hint, icon="◇"):
    st.markdown(f'<div class="panel empty"><div class="icon">{icon}</div><div>{hint}</div></div>', unsafe_allow_html=True)

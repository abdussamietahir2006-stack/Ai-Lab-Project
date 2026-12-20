"""Smart City · Control Tower — CS-370 semester project dashboard.

Run:  streamlit run app.py      (or: python run_all.py --dashboard)
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

import streamlit as st  # noqa: E402

st.set_page_config(page_title="Smart City · Control Tower", page_icon="◆", layout="wide",
                   initial_sidebar_state="expanded")

from ui import sidebar, state as S, theme as T  # noqa: E402
from ui.components import status_pill  # noqa: E402
from ui.pages import (citymap, dispatcher, ethics, experiments, overview, rival, risk,  # noqa: E402
                      schedule)

T.inject()
S.init()
S.ensure_viva()
sidebar.render()

ss = st.session_state
inst = __import__("backend").get_instance()
st.markdown(
    f'<div class="ct-topbar"><div class="ct-mono">CT</div>'
    f'<div class="ct-title">SMART CITY <b>·</b> CONTROL TOWER</div>'
    f'{status_pill(ss.alert, ss.disruption)}<div class="ct-spacer"></div>'
    f'<div class="ct-meta">INSTANCE <b>{inst["id"]}</b> &nbsp;·&nbsp; DAY <b>{ss.day:02d}</b> &nbsp;·&nbsp; '
    f'SLOT <b>{ss.slot}</b> / {inst["horizon"] - 1} &nbsp;·&nbsp; <b>{S.clock(ss.slot)}</b></div></div>',
    unsafe_allow_html=True)

PAGES = [("Command Overview", overview), ("City Map", citymap), ("Rival Arena", rival), ("Fleet Schedule", schedule),
         ("Risk Lab", risk), ("Dispatcher", dispatcher), ("Experiments", experiments), ("Ethics & Safeguards", ethics)]
tabs = st.tabs([p[0] for p in PAGES], key="page", on_change="rerun")
for tab, (_, page) in zip(tabs, PAGES):
    if tab.open:
        with tab:
            page.render()

T.footer()

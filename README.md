# Smart City Delivery Control Tower — CS-370 Semester Project

**Raja Muhammad Abdussamie Tahir (502890) · Arsal Zaheer (534669) · M Usman (502542) · Naveera Farhan (502364)**

A delivery control tower for a 39 × 39 city (instance `c7ecfe06`) that combines four AI techniques,
all written from scratch: adversarial search against a rival agent, constraint satisfaction for the
fleet schedule, a Bayesian network for delay risk, and an LLM dispatcher that turns plain-English
requests into validated tool calls. Everything is shown live in a Streamlit dashboard.

## Run it

```powershell
py -3.14 -m pip install -r requirements.txt
py -3.14 run_all.py                 # reproduce every result, then open the dashboard
py -3.14 run_all.py --dashboard     # open the dashboard only (uses saved results)
py -3.14 run_all.py --no-dashboard  # results only;  add --report to rebuild the report
```

Or start the dashboard directly: `streamlit run app.py`.

**Gemini (optional).** The dispatcher calls Google Gemini through its REST API. Set the key in the
shell before starting; without it, the dispatcher uses an offline keyword parser and says so.

```powershell
$env:GEMINI_API_KEY = "your-key"      # optional: $env:GEMINI_MODEL = "gemini-2.5-flash"
```

## What is where

| Path | Contents |
|---|---|
| `src/core.py` | instance loading, A* with teleport tunnels, Dijkstra, tour planner (nearest-next + 2-opt), CIs |
| `src/task1_rival.py` | 7×7 game, Minimax and Alpha-Beta, 4-feature evaluation, weight tuning, slips + replanning, 30 games |
| `src/task2_csp.py` | rules (a)–(f), Backtracking + MRV + forward checking, Min-Conflicts, daily and stress instances |
| `src/task3_risk.py` | 6-node Bayesian network, CPTs from 2,000 simulator runs, pgmpy exact inference, our rejection sampling, risk map |
| `src/task4_system.py` | day simulation with disruptions, configurations C0 / C1 / C2 over 10 days |
| `src/dispatcher.py` | Gemini dispatcher, 4 tools, argument validation (wrong tool, invented values), 10 test requests |
| `backend.py` | the contract the dashboard calls: `plan, cost, get_instance, run_game, solve_csp, get_bn, exact_query, rejection_sample, simulate_day, dispatch, trigger_disruption` (+ `apply_viva`, `compare`) |
| `app.py`, `ui/` | the dashboard: theme, components, one module per page |
| `results/` | JSON results, run log and figures, all stamped with the members' names and CMS IDs |

## Dashboard pages

1. **Command Overview** — five KPI cards with sparklines and deltas against the C0 baseline, the city map, a live event feed.
2. **City Map** — blueprint map, road weight and glow by risk, animated routes, risk heat map, baseline vs risk-aware route, vehicle filter.
3. **Rival Arena** — the 7×7 game, Alpha-Beta tree preview with pruned branches, nodes per depth, editable weights, 30+ games with 95% CIs, replans after slips.
4. **Fleet Schedule** — Gantt chart with time windows, load bars and depot strip, live constraint checklist (a)–(f), solver comparison.
5. **Risk Lab** — the network with live exact inference, CPTs, explaining away, rejection-sampling convergence, the route that changes under risk.
6. **Dispatcher** — chat, tool-call inspector, WRONG TOOL / HALLUCINATED ARG badges, failure log with CSV export.
7. **Experiments** — C0 / C1 / C2, mean ± 95% CI, forest plot, CSV export, re-run button.
8. **Ethics & Safeguards** — who is affected, safeguards, a fairness check of delay risk per neighbourhood.

The sidebar holds the instance dossier, **Viva Mode** (change fleet size, capacity, slip probability,
λ, rival type, rival depth or parcels per day and re-run the system), the three disruption triggers
of the instance, and a re-schedule button.

## Rules followed

No library implementation of a core algorithm is used: A*, Dijkstra, 2-opt, Minimax, Alpha-Beta,
backtracking, MRV, forward checking, min-conflicts and rejection sampling are our own code. pgmpy
is used only to hold the network and run exact inference, as the brief allows.

"""One command for the whole semester project.

    py -3.14 run_all.py                 reproduce every result, then open the dashboard
    py -3.14 run_all.py --dashboard     open the dashboard only (uses the saved results)
    py -3.14 run_all.py --no-dashboard  reproduce every result only
    add --report to rebuild the IEEE report after the results

Writes results/*.json, results/run_all_log.txt and results/figures/*.png, each stamped with the
names and CMS IDs of all members. The dashboard is a Streamlit app (app.py).
"""

import io
import subprocess
import sys
import time
import warnings
from contextlib import redirect_stdout
from pathlib import Path

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from core import RESULTS, STAMP  # noqa: E402


class Tee(io.TextIOBase):
    def __init__(self, *s):
        self.s = s

    def write(self, x):
        for s in self.s:
            s.write(x)
        return len(x)

    def flush(self):
        for s in self.s:
            s.flush()


def main():
    log = open(RESULTS / "run_all_log.txt", "w", encoding="utf-8")
    out = Tee(sys.stdout, log)
    times = []
    import dispatcher
    import figures
    import task1_rival
    import task2_csp
    import task3_risk
    import task4_system
    steps = [("Task 1 rival (Minimax / Alpha-Beta)", task1_rival.run),
             ("Task 2 fleet CSP", task2_csp.run),
             ("Task 3 Bayesian risk", task3_risk.run),
             ("Task 4 C0/C1/C2 over 10 days", task4_system.compare),
             ("Task 4 dispatcher (10 requests)", dispatcher.run_tests),
             ("Figures", figures.run)]
    if "--report" in sys.argv:
        import report_builder
        steps.append(("Report", report_builder.run))
    with redirect_stdout(out):
        print(STAMP)
        for name, fn in steps:
            print(f"\n==== {name} ====")
            t0 = time.perf_counter()
            fn()
            times.append((name, time.perf_counter() - t0))
        print("\n" + STAMP)
        print(f"{'Step':<40}{'Time (s)':>10}")
        for n, t in times:
            print(f"{n:<40}{t:>10.1f}")
        print(f"{'TOTAL':<40}{sum(t for _, t in times):>10.1f}")
        print(STAMP)
    log.close()


def dashboard():
    print(f"\n{STAMP}\nOpening the Control Tower dashboard at http://localhost:8501  (Ctrl+C to stop)")
    subprocess.call([sys.executable, "-m", "streamlit", "run", str(ROOT / "app.py"), "--browser.gatherUsageStats", "false",
                     "--theme.base", "dark", "--theme.primaryColor", "#C9A961", "--theme.backgroundColor", "#0B0C0F",
                     "--theme.secondaryBackgroundColor", "#14161B", "--theme.textColor", "#F4EFE6"])


if __name__ == "__main__":
    if "--dashboard" not in sys.argv:
        main()
    if "--no-dashboard" not in sys.argv:
        dashboard()

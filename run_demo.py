"""Command-line demo: runs all strategies, prints a comparison table and saves demo.png.

    python run_demo.py                       # apartment complex
    python run_demo.py --preset "IT park campus" --solver waterfill
    python run_demo.py --failsafe 19 20.5    # simulate a controller/internet outage
"""
import argparse

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from ev_coord import PRESETS, STRATEGIES, run_all

COLORS = {"uncontrolled": "#c0392b", "load_balancing": "#e67e22", "phase1": "#2980b9",
          "phase2": "#16a085", "phase3": "#27ae60"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preset", default="Apartment complex", choices=list(PRESETS))
    ap.add_argument("--solver", default="lp", choices=["lp", "waterfill"])
    ap.add_argument("--failsafe", nargs=2, type=float, metavar=("START_H", "END_H"))
    ap.add_argument("--out", default="demo.png")
    a = ap.parse_args()

    cfg = PRESETS[a.preset].with_(solver=a.solver, failsafe_window=tuple(a.failsafe) if a.failsafe else None)
    res = run_all(cfg)

    print(f"\n{cfg.name}: transformer {cfg.transformer_kva:.0f} kVA -> rated {cfg.rated_kw:.0f} kW, "
          f"safe limit {cfg.safe_kw:.0f} kW, {cfg.n_evs} EVs, solver={cfg.solver}\n")
    cols = [("Peak kW", "peak_kw", "{:.0f}"), ("% rated", "peak_pct_of_rating", "{:.0f}"),
            ("h>safe", "hours_over_safe", "{:.2f}"), ("Trips", "relay_trip_events", "{:d}"),
            ("Unmet kWh", "unmet_kwh", "{:.1f}"), ("Fast h-to-full", "hours_to_full_fast", "{:.2f}"),
            ("V2B kWh", "v2b_kwh", "{:.0f}")]
    print(f"{'Strategy':34s}" + "".join(f"{c[0]:>15s}" for c in cols))
    for k, r in res.items():
        print(f"{STRATEGIES[k].label:34s}" + "".join(f"{c[2].format(r.metrics[c[1]]):>15s}" for c in cols))

    hours = cfg.hours
    fig, ax = plt.subplots(2, 2, figsize=(14, 8.5))
    a0 = ax[0, 0]
    for k, r in res.items():
        a0.plot(hours, r.grid, label=STRATEGIES[k].label, color=COLORS[k], lw=1.8 if k != "uncontrolled" else 1.4)
    a0.axhline(cfg.rated_kw, color="k", ls="--", lw=1); a0.text(hours[0], cfg.rated_kw + 6, "transformer rating", fontsize=8)
    a0.axhline(cfg.safe_kw, color="gray", ls=":", lw=1.2); a0.text(hours[0], cfg.safe_kw + 6, "safe limit", fontsize=8)
    a0.axvspan(cfg.peak_start, cfg.peak_end, color="gold", alpha=0.15)
    a0.set_title("Transformer load (shaded: 6-10 PM)"); a0.set_ylabel("kW"); a0.legend(fontsize=7, loc="upper right")
    a0.set_xlabel("hour since midnight (24 = midnight)")

    r3 = res["phase3"]
    a1 = ax[0, 1]
    a1.stackplot(hours, r3.base - r3.solar, r3.ev_p.sum(1), labels=["Building load - solar", "EV charging"],
                 colors=["#bdc3c7", "#2980b9"])
    a1.plot(hours, r3.batt_dis + r3.v2b_p.sum(1), color="#27ae60", lw=1.8, label="Battery + V2B supply")
    a1.axhline(cfg.safe_kw, color="gray", ls=":")
    a1.set_title("Phase 3 composition"); a1.legend(fontsize=8, loc="upper right"); a1.set_xlabel("hour since midnight")

    a2 = ax[1, 0]
    x = np.arange(len(res)); w = 0.38
    a2.bar(x - w / 2, [r.metrics["hours_to_full_fast"] for r in res.values()], w, label="Fast (priority) drivers", color="#2c3e50")
    a2.bar(x + w / 2, [r.metrics["hours_to_full_flex"] for r in res.values()], w, label="Flexible drivers", color="#95a5a6")
    a2.set_xticks(x); a2.set_xticklabels(["Uncontr.", "Equal\nsplit", "Phase 1", "Phase 2", "Phase 3"])
    a2.set_title("Average hours from plug-in to full target"); a2.legend(fontsize=8)

    a3 = ax[1, 1]
    f = res["phase1"].fleet
    for j, (k, r) in enumerate([("uncontrolled", res["uncontrolled"]), ("phase1", res["phase1"]), ("phase3", res["phase3"])]):
        kwh = r.ev_p.sum(0) * cfg.dt_h
        vals = [r.bill_net[f.fast].sum() / kwh[f.fast].sum(), r.bill_net[~f.fast].sum() / kwh[~f.fast].sum()]
        a3.bar(np.arange(2) + (j - 1) * 0.26, vals, 0.26, label=STRATEGIES[k].label, color=COLORS[k])
    a3.set_xticks([0, 1]); a3.set_xticklabels(["Fast drivers", "Flexible drivers"])
    a3.set_title("Net price paid, INR/kWh (after premium, credits, V2B pay)"); a3.legend(fontsize=7)

    fig.suptitle(f"EV charging load coordination - {cfg.name}", fontsize=13)
    fig.tight_layout()
    fig.savefig(a.out, dpi=130)
    print(f"\nsaved {a.out}")


if __name__ == "__main__":
    main()

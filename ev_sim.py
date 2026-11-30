"""Illustrative simulation: EV charging with and without load coordination.
All numbers below are ASSUMPTIONS, not measured data. Label results 'illustrative'."""
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

rng = np.random.default_rng(42)

# ---- Assumptions (change these) ----
N_EV = 40                 # EVs in the building
CHARGER_KW = 7.4          # max power per charger
FEEDER_LIMIT_KW = 200     # safe limit (e.g. ~80-85% of transformer rating)
STEP_H = 5 / 60           # 5-minute time step
T0, T1 = 18.0, 30.0       # 6 PM to 6 AM next day (hours)
times = np.arange(T0, T1, STEP_H)

def base_load(t):         # building's own load (kW): higher in the evening
    return 120 if t < 22 else 80

# ---- Generate EVs ----
arrive = rng.uniform(18, 21, N_EV)                    # arrival time
need = rng.uniform(8, 25, N_EV)                       # kWh needed
depart = arrive + rng.uniform(3, 11, N_EV)            # departure time
depart = np.minimum(depart, T1)

def simulate(coordinated):
    remaining = need.copy()
    total, ev_load = [], []
    for t in times:
        active = (arrive <= t) & (remaining > 1e-6) & (depart > t)
        p = np.zeros(N_EV)
        if active.any():
            if not coordinated:
                p[active] = CHARGER_KW                # everyone draws full power
            else:
                avail = max(FEEDER_LIMIT_KW - base_load(t), 0)
                # urgency score = energy still needed / time left
                score = np.zeros(N_EV)
                score[active] = remaining[active] / np.maximum(depart[active] - t, STEP_H)
                cap = np.where(active, np.minimum(CHARGER_KW, remaining / STEP_H), 0)
                # share power in proportion to score, capped; redistribute leftover
                todo = active.copy()
                while avail > 1e-6 and todo.any():
                    share = avail * score[todo] / score[todo].sum()
                    give = np.minimum(share, cap[todo] - p[todo])
                    p[todo] += give
                    avail -= give.sum()
                    todo = todo & (cap - p > 1e-6)
                    if give.sum() < 1e-9:
                        break
        remaining = np.maximum(remaining - p * STEP_H, 0)
        total.append(base_load(t) + p.sum())
        ev_load.append(p.sum())
    met = (remaining < 0.01 * need).sum()
    return np.array(total), met

without, met0 = simulate(False)
with_, met1 = simulate(True)

print(f"Feeder limit: {FEEDER_LIMIT_KW} kW")
print(f"WITHOUT coordination: peak {without.max():.0f} kW, "
      f"{(without > FEEDER_LIMIT_KW).sum()*5} min over limit, {met0}/{N_EV} EVs fully charged")
print(f"WITH coordination:    peak {with_.max():.0f} kW, "
      f"{(with_ > FEEDER_LIMIT_KW + 1e-6).sum()*5} min over limit, {met1}/{N_EV} EVs fully charged")

plt.figure(figsize=(9, 4.5))
plt.plot(times, without, label="Without coordination", color="tab:red")
plt.plot(times, with_, label="With coordination", color="tab:green")
plt.axhline(FEEDER_LIMIT_KW, ls="--", color="k", label="Feeder safe limit")
plt.xlabel("Hour (18 = 6 PM, 24 = midnight)")
plt.ylabel("Feeder load (kW)")
plt.title("Feeder load: illustrative simulation (assumed inputs)")
plt.legend(); plt.tight_layout()
plt.savefig("/mnt/user-data/outputs/load_comparison.png", dpi=150)

"""Streamlit dashboard for the EV charging load coordination prototype.

    pip install -r requirements.txt
    streamlit run app.py
"""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from ev_coord import PRESETS, STRATEGIES, run_all

st.set_page_config(page_title="EV Charging Load Coordination", layout="wide")

COLORS = {"uncontrolled": "#c0392b", "load_balancing": "#e67e22", "phase1": "#2980b9",
          "phase2": "#16a085", "phase3": "#27ae60"}


# --------------------------------------------------------------------------- sidebar
st.sidebar.title("Scenario")
preset = st.sidebar.selectbox("Site preset", list(PRESETS))
base_cfg = PRESETS[preset]

with st.sidebar.expander("Transformer & building", expanded=True):
    kva = st.slider("Transformer rating (kVA)", 200, 2000, int(base_cfg.transformer_kva), 50)
    safe_pct = st.slider("Safe limit (% of rating)", 70, 100, int(base_cfg.safe_frac * 100), 1)
    base_peak = st.slider("Building peak load, non-EV (kW)", 100, 1500, int(base_cfg.base_peak_kw), 10)
with st.sidebar.expander("EV fleet", expanded=True):
    n_evs = st.slider("Number of EVs", 10, 200, base_cfg.n_evs, 5)
    fast_share = st.slider("Share choosing fast / priority", 0, 100, int(base_cfg.fast_share * 100), 5) / 100
    v2b_share = st.slider("Share of car owners opting into V2B", 0, 100, int(base_cfg.v2b_share * 100), 5) / 100
with st.sidebar.expander("Solar, battery, V2B"):
    pv = st.slider("Solar PV (kWp)", 0, 400, int(base_cfg.pv_kwp), 10)
    batt_kwh = st.slider("Battery capacity (kWh)", 0, 800, int(base_cfg.battery_kwh), 10)
    batt_kw = st.slider("Battery power (kW)", 0, 400, int(base_cfg.battery_kw), 10)
with st.sidebar.expander("Pricing (INR/kWh, illustrative)"):
    tariff = st.slider("Base tariff", 3.0, 12.0, base_cfg.tariff_base, 0.5)
    premium = st.slider("Fast-tier premium (%)", 0, 60, int(base_cfg.fast_premium * 100), 5) / 100
    cap_mult = st.slider("Price cap (x base tariff)", 1.0, 3.0, base_cfg.price_cap_mult, 0.1)
with st.sidebar.expander("Solver & resilience"):
    solver = st.radio("Valley-fill solver", ["lp", "waterfill"],
                      format_func=lambda s: "Linear program (exact)" if s == "lp" else "Water-filling (fast)")
    outage = st.checkbox("Simulate controller / internet outage")
    out_win = st.slider("Outage window (hour of day)", 12.0, 36.0, (19.0, 20.5), 0.25) if outage else None
    seed = st.number_input("Random seed", 0, 9999, base_cfg.seed)

cfg = base_cfg.with_(transformer_kva=float(kva), safe_frac=safe_pct / 100, base_peak_kw=float(base_peak),
                     n_evs=int(n_evs), fast_share=fast_share, v2b_share=v2b_share, pv_kwp=float(pv),
                     battery_kwh=float(batt_kwh), battery_kw=float(batt_kw), tariff_base=float(tariff),
                     fast_premium=premium, price_cap_mult=cap_mult, solver=solver,
                     failsafe_window=tuple(out_win) if out_win else None, seed=int(seed))


@st.cache_data(show_spinner="Simulating all five strategies...")
def simulate_all(c):
    return run_all(c)


res = simulate_all(cfg)

# --------------------------------------------------------------------------- header
st.title("EV Charging Load Coordination System")
st.caption(f"{cfg.name} | {cfg.transformer_kva:.0f} kVA transformer -> rated {cfg.rated_kw:.0f} kW, "
           f"safe limit {cfg.safe_kw:.0f} kW | {cfg.n_evs} EVs | team OOPFS prototype")

chosen = st.selectbox("Strategy to inspect", list(STRATEGIES), index=4, format_func=lambda k: STRATEGIES[k].label)
m, m0 = res[chosen].metrics, res["uncontrolled"].metrics
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Peak transformer load", f"{m['peak_kw']:.0f} kW", f"{m['peak_kw'] - m0['peak_kw']:+.0f} kW vs uncontrolled",
          delta_color="inverse")
c2.metric("Hours above safe limit", f"{m['hours_over_safe']:.2f} h", f"{m['hours_over_safe'] - m0['hours_over_safe']:+.2f} h",
          delta_color="inverse")
c3.metric("Relay trip events", f"{m['relay_trip_events']}", f"{m['relay_trip_events'] - m0['relay_trip_events']:+d}",
          delta_color="inverse")
c4.metric("EVs reaching target", f"{m['evs_satisfied_pct']:.0f} %", f"{m['unmet_kwh']:.1f} kWh unmet", delta_color="off")
c5.metric("Priority drivers: hours to full", f"{m['hours_to_full_fast']:.2f}" if not np.isnan(m['hours_to_full_fast']) else "-")

tab_load, tab_inspect, tab_compare, tab_drivers, tab_about = st.tabs(
    ["Transformer load", "Inside a strategy", "Comparison", "Drivers & billing", "Assumptions"])

hours = cfg.hours


def add_limits(fig):
    fig.add_hline(y=cfg.rated_kw, line_dash="dash", line_color="black", annotation_text="transformer rating")
    fig.add_hline(y=cfg.safe_kw, line_dash="dot", line_color="gray", annotation_text="safe limit")
    fig.add_vrect(x0=cfg.peak_start, x1=cfg.peak_end, fillcolor="gold", opacity=0.15, line_width=0)
    for k, r in res.items():
        if r.offline.any():
            h = hours[r.offline]
            fig.add_vrect(x0=h.min(), x1=h.max() + cfg.dt_h, fillcolor="red", opacity=0.08, line_width=0)
            break
    return fig


with tab_load:
    fig = go.Figure()
    for k, r in res.items():
        fig.add_trace(go.Scatter(x=hours, y=r.grid, name=STRATEGIES[k].label, line=dict(color=COLORS[k], width=2)))
    add_limits(fig)
    fig.update_layout(height=480, xaxis_title="hour since midnight (24 = midnight)", yaxis_title="kW",
                      legend=dict(orientation="h", y=-0.2))
    st.plotly_chart(fig, use_container_width=True)
    st.caption("Yellow band: 6-10 PM rush. Red band (if shown): controller offline, chargers on the pre-set fail-safe limit.")

with tab_inspect:
    r = res[chosen]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=hours, y=r.base - r.solar, name="Building load - solar", stackgroup="d",
                             line=dict(width=0), fillcolor="rgba(150,160,170,0.6)"))
    fig.add_trace(go.Scatter(x=hours, y=r.ev_p.sum(1), name="EV charging", stackgroup="d",
                             line=dict(width=0), fillcolor="rgba(41,128,185,0.7)"))
    fig.add_trace(go.Scatter(x=hours, y=r.batt_dis + r.v2b_p.sum(1), name="Battery + V2B supply",
                             line=dict(color="#27ae60", width=2)))
    fig.add_trace(go.Scatter(x=hours, y=r.grid, name="Net transformer load", line=dict(color="black", width=2, dash="dot")))
    add_limits(fig)
    fig.update_layout(height=450, xaxis_title="hour since midnight", yaxis_title="kW", legend=dict(orientation="h", y=-0.2))
    st.plotly_chart(fig, use_container_width=True)

    left, right = st.columns(2)
    with left:
        if STRATEGIES[chosen].storage:
            fb = go.Figure(go.Scatter(x=hours, y=100 * r.batt_soc, fill="tozeroy", line=dict(color="#16a085")))
            fb.update_layout(title="Battery state of charge (%)", height=300, yaxis_range=[0, 100])
            st.plotly_chart(fb, use_container_width=True)
        else:
            st.info("This strategy has no battery. Pick Phase 2 or 3 to see solar storage.")
    with right:
        if STRATEGIES[chosen].controller == "dynamic":
            kwh = r.route_kwh.sum(0)
            fp = go.Figure(go.Pie(labels=["Priority", "Solar-Eco", "Valley-Fill"], values=kwh, hole=0.5))
            fp.update_layout(title="Energy delivered by triage route (kWh)", height=300)
            st.plotly_chart(fp, use_container_width=True)
        else:
            st.info("Triage routes (Priority / Solar-Eco / Valley-Fill) exist only in the dynamic phases.")

with tab_compare:
    rows = []
    for k, r in res.items():
        x = r.metrics
        rows.append({"Strategy": STRATEGIES[k].label, "Peak kW": round(x["peak_kw"]), "% of rating": round(x["peak_pct_of_rating"]),
                     "Hours > safe": round(x["hours_over_safe"], 2), "Overload kWh": round(x["overload_kwh"], 1),
                     "Relay trips": x["relay_trip_events"], "EV kWh in 6-10 PM": round(x["peak_window_ev_kwh"]),
                     "Unmet kWh": round(x["unmet_kwh"], 1), "Fast: h to full": round(x["hours_to_full_fast"], 2),
                     "Flexible: h to full": round(x["hours_to_full_flex"], 2), "V2B kWh": round(x["v2b_kwh"])})
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    st.caption("Fast drivers pay for speed and are served first; flexible drivers wait for valleys but always finish "
               "before departure (user guarantee). Equal-split is what a plain load balancer does.")

with tab_drivers:
    r = res[chosen]
    f = r.fleet
    ref = res["uncontrolled"]
    df = pd.DataFrame({
        "EV": np.arange(f.n), "Type": np.where(f.scooter, "e-2W", "car"), "Tier": np.where(f.fast, "fast", "flexible"),
        "V2B opt-in": f.v2b, "Plug-in": [f"{int(cfg.start_hour + a * cfg.dt_h) % 24:02d}:{int(((cfg.start_hour + a * cfg.dt_h) % 1) * 60):02d}" for a in f.arr],
        "Charger kW": f.pmax, "Start SoC %": (100 * f.soc0).round(0), "Final SoC %": (100 * r.e_final / f.cap).round(0),
        "Hours to full": r.hours_to_full.round(2), "kWh charged": (r.ev_p.sum(0) * cfg.dt_h).round(1),
        "Bill, flat tariff": r.bill_flat.round(0), "Net bill": r.bill_net.round(0),
        "Credits": r.credits.round(0), "V2B pay": r.v2b_pay.round(0),
        "vs uncontrolled": (r.bill_net - ref.bill_net).round(0)})
    st.dataframe(df, use_container_width=True, hide_index=True)
    st.caption("'Net bill' = energy x time-of-day price x tier premium (capped), minus shift/solar credits and V2B payments. "
               "'vs uncontrolled' is the change relative to the same driver's bill with no coordination.")

with tab_about:
    st.markdown(f"""
**What is modelled.** One transformer feeding a building load plus EV chargers, in 15-minute slots over 24 h.
The controller computes available EV power as *safe limit - building load + solar/battery + V2B*, triages EVs into
**Priority / Solar-Eco / Valley-Fill**, schedules flexible cars into off-peak valleys with a min-peak optimisation
(re-solved as cars arrive), and shares power in real time by an urgency score. If the controller goes offline, every
charger drops to a pre-set fail-safe rate of **{max(0.0, (cfg.safe_kw - res['phase1'].base.max()) / cfg.n_evs):.2f} kW**,
chosen so that all chargers together still fit under the headroom at the building's worst moment.

**Hard constraints checked by the test-suite:** grid load <= safe limit at every slot; every EV reaches its target SoC
before departure; V2B never discharges a car that could then miss its target.

**Everything numeric is an illustrative assumption**: tariffs, credits, fleet mix, load shapes and transformer sizes are
placeholders, not OERC / TPCODL values or measured data. Replace them with smart-meter and session data in the pilot.
The solver is a linear program on SciPy/HiGHS; the same model can be written in CVXPY unchanged.
""")

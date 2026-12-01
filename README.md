# EV Charging Load Coordination: prototype (team OOPFS)

Simulates one transformer feeding a building plus EV chargers over 24 h (15-minute slots) and compares five ways of charging:

| Strategy | What it is |
|---|---|
| Uncontrolled | every EV charges at full rate on plug-in (today) |
| Equal-split load balancing | headroom under the safe limit split equally (what existing products do) |
| Phase 1 | urgency-aware sharing + valley-filling + urgency pricing |
| Phase 2 | Phase 1 + solar PV and battery storage |
| Phase 3 | Phase 2 + V2B discharging |

## Run it
```
pip install -r requirements.txt
python run_demo.py                  # prints a comparison table, writes demo.png
python run_demo.py --preset "IT park campus" --failsafe 19 20.5
streamlit run app.py                # interactive dashboard
pytest -q tests                     # 43 tests: safe-limit, user-guarantee, energy balance, fail-safe, pricing
open web/ev_demo.html               # standalone browser demo (JavaScript port of the same engine)
python web/verify_port.py           # proves the JS port matches the Python engine (needs node)
```

## Layout
- `ev_coord/model.py` scenario: config, building/solar profiles, fleet generator, tariff
- `ev_coord/controller.py` urgency scores, proportional sharing, valley-fill (LP via SciPy/HiGHS, or water-filling)
- `ev_coord/simulate.py` slot loop: triage (Priority / Solar-Eco / Valley-Fill), battery, V2B, fail-safe, billing, metrics
- `app.py` Streamlit dashboard; `run_demo.py` CLI; `web/` browser demo

## Mapping to the deck
- Available EV power = safe limit - building load + solar/battery + V2B: `simulate.py` (`H0`, `bd`, `v2b_kw`)
- Hard constraints: grid load <= safe limit, target SoC before departure: asserted in `tests/test_engine.py`
- Fail-safe: chargers drop to a pre-set rate sized to the headroom at the building's worst moment
- Credits applied against the capped urgency price: `price_matrix` + billing block in `simulate.py`

## Limits (be upfront in the pitch)
- All tariffs, credits, fleet mix, load shapes and transformer sizes are illustrative, not OERC/TPCODL values or measured data.
- Building load is assumed known in advance (forecast = actual). Future EV arrivals are not forecast.
- Optimiser is a SciPy LP, not CVXPY; the model is the same. `app.py` was run here only against stub UI modules, not a real Streamlit server.

# OmniTwin.ai

**Predictive & Prescriptive Digital Twin for Automotive Assembly Lines**
*(CPU-only hackathon prototype — no GPU, no cloud, no real factory data required)*

> A tiny anomaly happens at Station 9. The physical factory doesn't notice it.
> OmniTwin does. It predicts where the anomaly will propagate, predicts the
> resulting defect before it happens, explains why, recommends a fix, and
> shows the line recover after you apply it.

---

## Problem

On a vehicle assembly line, a bottleneck at one station ripples downstream,
and an early defect may go uncaught for dozens of vehicles. Plant teams find
out after the fact — a shift report, a quality escape, a line that's already
slow.

## Solution

OmniTwin.ai is a live, data-driven digital twin of a 30-station assembly line.
It:

1. **Simulates** a realistic line locally — 30 stations, moving vehicles,
   correlated sensor telemetry, AGVs, and injectable anomalies. No real
   hardware, PLCs, or industrial data needed.
2. **Perceives** every station as a live state (idle/running/blocked/
   maintenance) plus buffer, cycle time, and a health trend — and
   reconstructs missing sensors with a physics-informed **virtual sensor**
   for stations that don't have one.
3. **Predicts** bottlenecks and defects *before* they physically manifest,
   using a graph-based risk-propagation engine feeding two trained
   classifiers (RandomForest, scikit-learn).
4. **Explains** every high-risk prediction with real SHAP feature
   attributions, not a canned sentence.
5. **Prescribes** a ranked list of concrete interventions (reroute AGV,
   inspect/replace tooling, adjust buffers, slow/pause a station), each
   evaluated by running short counterfactual simulations against the twin's
   own physics.
6. **Recovers** — applying an intervention actually mutates the live
   simulation state, and you watch predicted risk decline over the next few
   ticks in real time.

DETECT → PREDICT → EXPLAIN → PRESCRIBE → INTERVENE → RECOVER, all backed by
code that actually runs, not a mock.

---

## Quick start
<!-- ### — Local development -->
### — Local development

**Backend**

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload
```

**Frontend** (separate terminal)

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Vite's dev server proxies `/api` and `/ws` to
`localhost:8000` (see `frontend/vite.config.ts`).

### Try the signature demo

Click **"Run Signature Demo"** in the header. In about 60-90 seconds it will,
against the *live* simulation (not a canned animation):

1. Run the line normally.
2. Inject a torque drift at Station 9.
3. Show the anomaly propagating downstream.
4. Predict a defect at a downstream station *before* it physically fails.
5. Compute a real SHAP explanation for that prediction.
6. Rank interventions via counterfactual simulation and recommend one.
7. Apply it for real.
8. Show predicted risk recovering over subsequent ticks.

You can also drive every one of those steps manually from the dashboard:
click any station, then the **Fix it** tab, then **Apply Intervention** — or
use the **Simulation Scenarios** panel to inject any of 8 anomaly types at
any station.

---

## Architecture

# OmniTwin.ai — Architecture

## ISO 23247-inspired layering

```
┌───────────────────────────────────────────────────────────────────────┐
│ PHYSICAL / OBSERVABLE DOMAIN                                          │
│   30 virtual assembly stations, AGVs, vehicles                        │
│   -> app/simulation/{stations,vehicles,graph}.py                      │
└───────────────────────────────────────────────────────────────────────┘
                                  │ physics + noise
                                  ▼
┌───────────────────────────────────────────────────────────────────────┐
│ SIMULATED DATA COLLECTION                                             │
│   Correlated telemetry generator + physics-informed virtual sensors   │
│   -> app/simulation/telemetry.py, app/virtual_sensors/                │
└───────────────────────────────────────────────────────────────────────┘
                                  │ features
                                  ▼
┌───────────────────────────────────────────────────────────────────────┐
│ DIGITAL TWIN CORE                                                     │
│   TwinState (single source of truth) + SimulationEngine (tick loop)   │
│   + PropagationEngine (spatio-temporal graph risk propagation)        │
│   -> app/twin_state.py, app/simulation/engine.py, propagation.py      │
└───────────────────────────────────────────────────────────────────────┘
                                  │ feature vectors
                                  ▼
┌───────────────────────────────────────────────────────────────────────┐
│ PREDICTIVE INTELLIGENCE                                               │
│   RandomForest bottleneck + defect classifiers, trained on a          │
│   domain-randomized synthetic dataset. SHAP explainability.           │
│   -> app/ml/, app/explainability/                                     │
└───────────────────────────────────────────────────────────────────────┘
                                  │ risk + explanation
                                  ▼
┌───────────────────────────────────────────────────────────────────────┐
│ PRESCRIPTIVE ENGINE                                                   │
│   Causal DAG + counterfactual rollouts rank 7 candidate               │
│   interventions; applying one mutates the live twin state.            │
│   -> app/causal/, app/interventions/                                  │
└───────────────────────────────────────────────────────────────────────┘
                                  │ REST + WebSocket
                                  ▼
┌───────────────────────────────────────────────────────────────────────┐
│ USER ENTITY / COMMAND CENTER                                          │
│   React dashboard: line view, predictions, alerts, root-cause,        │
│   intervention panel, scenario simulator, signature demo mode.        │
│   -> frontend/src/                                                    │
└───────────────────────────────────────────────────────────────────────┘
```

## Request/data flow for one "signature demo" cycle

```
 [Scenario button / demo task]
        │  POST /api/simulation/scenario
        ▼
 SimulationEngine.start_scenario()
        │  every tick, ramped AnomalyConfig applied at target station
        ▼
 step_station_physics()  ──────────────►  correlated torque/temp/vibration/health drift
        │
        ▼
 PropagationEngine.emit()/.step()  ────►  decayed, delayed "risk packets" flow downstream
        │
        ▼
 build_features() (per station, batched)
        │
        ▼
 predict_batch() ─── RandomForest x2 ──► bottleneck_probability, defect_probability
        │
        ▼
 TwinState updated, alerts raised, WebSocket broadcast to all clients
        │
        ▼
 [User opens a station] → GET /api/explanations/{id} → SHAP → root-cause panel
        │
        ▼
 [User opens "Fix it"] → GET /api/interventions/recommend/{id}
        │      rank_interventions() runs several short counterfactual
        │      rollouts per candidate action via the SAME physics/propagation code
        ▼
 [User clicks Apply] → POST /api/interventions/apply
        │      apply_intervention() mutates the LIVE Station object
        ▼
 Subsequent ticks show risk actually declining -> RECOVER
```

## Why a graph-and-rules engine instead of a trained GNN

The pitch document's research framing (Spatio-Temporal Graph, GLTC, PINN,
Cosmos/Omniverse synthetic worlds) describes techniques that assume GPU
infrastructure, large real or photoreal datasets, and weeks of tuning. None
of that is available for a laptop-CPU hackathon prototype. Instead:

* the **graph** is real (NetworkX `DiGraph`) and every prediction/propagation
  computation walks it generically, so a more advanced model could be
  substituted later without changing the surrounding architecture;
* **propagation** is an explicit, inspectable simulation (decayed, delayed
  "risk packets"), not a black box — you can point at exactly why a
  downstream station's risk moved;
* **prediction** is genuine supervised ML (RandomForestClassifier) trained on
  a domain-randomized synthetic dataset with forward-looking labels, not a
  hardcoded number;
* **explainability** is real SHAP output computed against the trained model.
---

## Key features and where they live

| Feature | Module |
|---|---|
| 30-station spatio-temporal graph | `backend/app/simulation/graph.py` |
| Correlated telemetry / physics | `backend/app/simulation/telemetry.py` |
| Vehicle movement, queues, throughput | `backend/app/simulation/engine.py` |
| Graph risk propagation ("the ripple") | `backend/app/simulation/propagation.py` |
| 8 injectable anomaly scenarios | `backend/app/simulation/scenarios.py` |
| Physics-informed virtual sensor | `backend/app/virtual_sensors/virtual_sensor.py` |
| Synthetic dataset generator (domain randomization) | `backend/app/ml/synthetic_world.py` |
| Bottleneck / defect model training | `backend/app/ml/train.py` |
| Live batched prediction | `backend/app/ml/predict.py` |
| SHAP explainability (+ fallback) | `backend/app/explainability/shap_explain.py` |
| Causal DAG + counterfactual rollouts | `backend/app/causal/causal_engine.py` |
| Intervention ranking + real state mutation | `backend/app/interventions/intervention_engine.py` |
| Maintenance-window gating | `backend/app/config.py` (`MAINTENANCE_WINDOW_REQUIRED_ACTIONS`), `intervention_engine.py` |
| Manual checklist workflow | `backend/app/simulation/manual_checklist.py` |
| Alert-outcome evaluation / trust metric | `backend/app/twin_state.py` (`evaluate_pending_alerts`) |
| Signature demo orchestration | `backend/app/demo.py` |
| REST API | `backend/app/api/routes.py` |
| WebSocket live feed | `backend/app/api/ws.py` |
| SQLite persistence (alerts/interventions/scenarios/snapshots) | `backend/app/db.py`, `app/persistence.py` |
| Floor dashboard | `frontend/src/App.tsx` + `frontend/src/components/*` |
| Plant Manager / Leadership views | `frontend/src/components/PlantManagerView.tsx`, `LeadershipView.tsx` |

---

## The 30-station line

Stations follow a real automotive flow instead of a repeating pattern —
`app/config.py: STATION_DEFINITIONS`:

| Phase | Stations | 
|---|---|
| **Press Shop** | S01 Material Intake · S02 Blanking · S03 Stamping · S04 Forming · S05 Panel Inspection |
| **Body Shop** | S06 Underbody Assembly · S07 Side Frame Assembly · S08 Body Framing · S09 Robotic Welding · S10 Structural Inspection · S11 Body-in-White QC |
| **Paint Shop** | S12 Surface Preparation · S13 Primer Application · S14 Base Coat Painting · S15 Clear Coat & Curing · S16 Paint Quality Inspection |
| **Final Assembly** | S17 Wiring Harness · S18 Interior Assembly · S19 Instrument Panel · S20 Powertrain Installation · S21 Battery Integration · S22 Chassis Assembly · S23 Wheel Assembly · S24 Door & Exterior Fitment · S25 Final Assembly Check |
| **Testing & Quality** | S26 Electrical System Test · S27 Functional Testing · S28 Safety & Quality Inspection · S29 End-of-Line Testing · S30 Final Approval / Dispatch |

Each station's `type` field is its phase (used for grouping/coloring and for
the phase-appropriate ambient temperature model — Body Shop runs hot from
welding, Paint Shop runs warm from booths/curing ovens); its `name` field is
the specific operation (used everywhere in the UI that used to show a
repeated generic label).



- **Dataset**: `SyntheticWorldGenerator` (`app/ml/synthetic_world.py`) runs
  ~40 independent, domain-randomized trajectories (130 ticks x 30 stations
  each, about 156,000 labeled rows) through the same physics + propagation
  code the live twin uses, with every anomaly parameter jittered per
  trajectory. Deterministic (`RANDOM_SEED = 42`), so
  `python scripts/generate_dataset.py` always reproduces the same dataset.
- **Labels are forward-looking**: `bottleneck_label` = will this station's
  queue exceed the bottleneck threshold within the next 10 ticks;
  `defect_label` = will this station's defect-risk score exceed a threshold
  within the next 10 ticks. Both are genuine prediction targets, not the
  current tick's own value.
- **Models**: `RandomForestClassifier` (scikit-learn, `n_estimators=90`,
  `class_weight="balanced_subsample"`) — one for bottleneck, one for defect.
  Typical held-out metrics from this repo's shipped dataset: bottleneck ROC
  AUC around 0.88, defect ROC AUC around 0.99 (defects are a rare,
  deterministically scored event by design; see Limitations).
- **Serving**: `app/ml/predict.ensure_models()` trains automatically on first
  backend startup if no model file is found, then every subsequent tick uses
  `predict_batch()` — all 30 stations scored in a single batched call
  (dropping this from about 700ms/tick to about 15ms/tick was the single
  biggest performance fix made while building this).
- **Retraining explicitly**:
  ```bash
  python scripts/generate_dataset.py
  python scripts/train_models.py
  ```

## Real-world complexities addressed in this pass

A hardcoded-values/design audit found several places where the prototype
was either duplicating "magic number" thresholds across files or glossing
over a real operational constraint. This section documents what changed
and why — see the git history / diffs for the actual code.

**Fixed: scattered magic numbers.** Risk-level and alert thresholds
(0.70, 0.45, 0.22, 0.65, 10.0, 78.0, 25 ticks, ...) used to be inline
literals duplicated across `app/simulation/engine.py`. They're now named
constants in `app/config.py` (`RISK_RED_THRESHOLD`,
`ALERT_DEFECT_THRESHOLD`, `ALERT_COOLDOWN_TICKS`, etc.) so they can be
reviewed and tuned in one place instead of drifting silently.

**Fixed: every station "the same".** `STATION_TYPE_CYCLE` cycled through
10 generic names every 10 stations, so S11-S20 and S21-S30 were visually
and functionally identical to S01-S10. Replaced with an explicit
30-station realistic flow (Press Shop -> Body Shop -> Paint Shop -> Final
Assembly -> Testing) in `STATION_DEFINITIONS`. See "The 30-station line"
above.

**Fixed: uniform sensor coverage.** Every station used to be either fully
instrumented or have a virtual-sensor temperature estimate — nothing
modeled a station with *no* automated sensing at all, which the brief
explicitly calls out ("some stations rely entirely on manual checklists").
Added a third **manual** sensor tier — see "Instrumentation tiers" below.

**Fixed: interventions with no operational-risk model.** Every
intervention used to be applied instantly, with no distinction between
"reroute an AGV" (safe anytime) and "physically replace tooling" (a real
plant only does this during a scheduled maintenance window). Added
maintenance-window gating — see "Maintenance windows" below.

**Fixed: no way to know if the system is trustworthy.** Alerts fired and
were never revisited — there was no way to tell a real catch from a false
alarm, which the brief specifically warns erodes operator trust. Added
alert-outcome evaluation and a precision metric — see "Validation and
trust" below.

**Fixed: single-audience UI.** One dashboard tried to serve floor,
planning, and leadership needs at once. Split into three role-based views
— see "Stakeholder views" below.

**Added: an intermittent, hard-to-isolate scenario.** All 7 original
scenarios ramped smoothly to full severity. Added `intermittent_fault`,
which flickers on and off in bursts — closer to the brief's "intermittent
and difficult to isolate using data alone" real-world complexity, and a
genuinely harder case for the model to catch than a monotonic ramp.

## Instrumentation tiers

Every station is one of three tiers (`app/config.py`:
`VIRTUAL_SENSOR_STATION_IDS`, `MANUAL_CHECKLIST_STATION_IDS`, everything
else is `full`) — matching the brief's "majority instrumented, meaningful
minority manual" assumption instead of uniform coverage:

| Tier | Count | Stations | What's observable |
|---|---|---|---|
| **Full** | 24/30 (80%) | everything not listed below | live temperature, torque, vibration |
| **Virtual** | S09, S14, S20 | 3/30 (10%) | temperature *estimated* (see Virtual sensors); torque/vibration still live |
| **Manual** | S05, S16, S28 | 3/30 (10%) | nothing live — only a periodic operator checklist result |

Manual-tier stations (`app/simulation/manual_checklist.py`) are a genuine
data-gap simulation, not just a hidden virtual-sensor variant:

* No temperature/torque/vibration is exposed to the API, the ML features,
  or the UI at all (`Station.to_public_dict()` returns `null`).
* An automatic checklist "check" happens every
  `MANUAL_CHECK_INTERVAL_TICKS` (25 ticks), using the trained defect
  model's own prediction (from the station's hidden physics) as the
  ground truth a human inspector is implicitly sampling.
* Between checks, the last result is held frozen and its confidence
  decays toward a floor — surfaced in the UI so a stale "pass" is never
  mistaken for a live all-clear.
* `POST /api/manual-check/{station_id}` lets an operator log a real
  checklist result at any time — the literal "operator input" data-gap
  workaround from the brief.
* Bottleneck prediction still uses the station's full feature set
  (queue length and cycle time are physically visible to a supervisor
  regardless of instrumentation) — but defect prediction for manual-tier
  stations uses *only* the checklist result, never the hidden sensor
  features, since defect attribution genuinely depends on a signal these
  stations don't have live. This split is intentional and documented in
  `engine.py` rather than being an accidental inconsistency.

## Maintenance windows

Real plants only permit changes to PLCs, line-control logic, or physical
tooling during scheduled, infrequent maintenance windows — not casually
mid-shift. `TwinState.maintenance_window_open` models this as a togglable
flag (`POST /api/maintenance/open` / `/close`), and
`app.config.MAINTENANCE_WINDOW_REQUIRED_ACTIONS` (`REPLACE_TOOL`,
`INCREASE_BUFFER`, `REDUCE_BUFFER`) gates exactly the interventions that
represent a physical/control-logic change behind it:

* Attempting a gated action while the window is closed raises
  `MaintenanceWindowRequired` (surfaced as `409` from
  `POST /api/interventions/apply`) and mutates nothing.
* Purely operational actions (`REROUTE_AGV`, `REDUCE_STATION_SPEED`,
  `INSPECT_STATION`, `PAUSE_STATION`) remain available anytime, matching
  how plants actually run day to day.
* `GET /api/interventions/recommend/{id}` marks each candidate with
  `requires_maintenance_window` so the UI can show the constraint before
  the user even tries to click Apply.

## Validation and trust

Every `defect`/`bottleneck` alert is re-evaluated
`ALERT_EVAL_HORIZON_TICKS` (20 ticks) after it fires
(`TwinState.evaluate_pending_alerts`):

* **Confirmed** — the risk that triggered it is still elevated, or an
  operator applied an intervention in response.
* **False alarm** — the risk subsided on its own with no corrective
  action, i.e. the alert didn't reflect a problem worth acting on.

The aggregate is `confirmed / (confirmed + false_alarm)`, exposed via
`GET /api/alerts/trust` and surfaced on the Plant Manager view. This is
exactly the mechanism the brief asks for: "predictive claims must be
validated against real outcomes over time... too many false alarms erode
trust." **Known limitation:** this is currently in-memory only and resets
on restart — persisting outcomes durably just needs the DB-assigned alert
ID stored back on the in-memory `Alert` object at insert time (not yet
wired up).

## Stakeholder views

Three role-based views share the same underlying twin (switch with the
control in the header), addressing the brief's "different users need
different views of the same digital twin":

* **Floor Supervisor** (default) — the live, tick-by-tick dashboard:
  station grid, predictions, alerts, vehicle risk, intervention log.
* **Plant Manager** (`GET /api/analytics/trends`) — aggregated history
  read from the persisted SQLite tables (not the live feed): average
  risk levels, alerts by severity, top recurring problem stations,
  interventions by type, and the alert-trust/precision metric.
* **Leadership** (`GET /api/analytics/roi`) — a transparent, auditable
  ROI estimate. Every number is either read straight off the live twin
  (confirmed defect alerts, interventions applied) or a clearly labeled
  assumption in `app/config.py` (`ASSUMED_COST_PER_ESCAPED_DEFECT_USD`,
  `ASSUMED_COST_PER_DOWNTIME_HOUR_USD`) — never a fabricated total. Swap
  the assumptions for a real plant's actuals before using this for
  anything but a demo.

## Scaling across plants

The brief asks for a design that generalizes beyond one line. What's
already generic:

* `NUM_STATIONS` / `STATION_DEFINITIONS` can grow to 45-50 stations (the
  brief's upper range) by extending the list — nothing in the graph,
  simulation, or ML feature code assumes exactly 30.
* Sensor-tier assignment (`VIRTUAL_SENSOR_STATION_IDS`,
  `MANUAL_CHECKLIST_STATION_IDS`) is a plain list of station indices — a
  legacy plant with lower sensor maturity is just a different (longer)
  list, not a code change.
* The ROI calculation takes its cost assumptions from config, not
  hardcoded numbers, so a second plant's economics don't require touching
  the formula.

What a genuine multi-plant deployment would still need (not implemented
here, scope was one line): a `plant_profile` concept selecting which
`STATION_DEFINITIONS` + sensor-tier lists to load at startup, one twin
instance per line/plant, and an aggregation layer above the per-plant
analytics endpoints for a cross-site leadership view.



Stations **S09 (Robotic Welding)** and **S14 (Base Coat Painting)** are
configured with `has_physical_sensor = False`
(`app/config.py`). Their true simulated temperature is never exposed to the
API, the ML features, or the UI — instead `app/virtual_sensors/virtual_sensor.py`
reconstructs an estimate from a simplified thermal-balance recurrence driven
only by information the twin is allowed to see (this station's own load,
neighbouring stations' observable temperatures), with a confidence score
derived from the estimate's own rolling self-consistency. The dashboard
labels this clearly as **ESTIMATED**, never as a measurement.

## Causal engine and counterfactuals

`app/causal/causal_engine.py` exposes a small human-authored causal DAG
(Torque Variance -> Tool Condition -> Cycle Time -> Queue Growth -> Downstream
Delay -> Defect Risk, plus Temperature/Vibration/AGV/Material/Operator
inputs) for the "why" panel, and a `rollout()`/`counterfactual()` function
that clones the *live* station state and physically re-simulates it forward
under a hypothetical change — real re-simulation, not a lookup table.

## Prescriptive engine

`app/interventions/intervention_engine.py` defines 7 candidate actions
(`REROUTE_AGV`, `REDUCE_STATION_SPEED`, `INCREASE_BUFFER`, `REDUCE_BUFFER`,
`INSPECT_STATION`, `REPLACE_TOOL`, `PAUSE_STATION`). Each is scored by
running several short counterfactual rollouts and ranked by predicted
combined risk reduction. Clicking **Apply Intervention** calls
`apply_intervention()`, which mutates the *live* `Station` object (e.g.
`REPLACE_TOOL` really does reset `health`, `torque`, and `vibration`) — this
is the only place in the codebase allowed to change simulation state outside
the tick loop.

## Explainability

`app/explainability/shap_explain.py` runs `shap.TreeExplainer` against the
actual trained model for the station's current feature vector and returns
ranked, percentage-normalized contributions. If SHAP raises for any reason,
a clearly-labeled `feature_importance_fallback` (using the model's own
`feature_importances_`) is returned instead — the method used is always
reported in the API response (`"method": "shap"` or
`"feature_importance_fallback"`).

---

## API reference

Interactive docs at `/docs` (Swagger) once the backend is running. Summary:

```
GET  /api/health
GET  /api/stations
GET  /api/stations/{id}                e.g. S09
GET  /api/vehicles
GET  /api/vehicles/{vehicle_id}
GET  /api/alerts
GET  /api/predictions                  top-12 highest-risk stations
GET  /api/interventions                recent applied interventions (with before/after)
GET  /api/interventions/recommend/{id} ranked candidate actions for a station
POST /api/interventions/apply          {action, target_station}
GET  /api/explanations/{id}?kind=defect|bottleneck
GET  /api/causal/graph
POST /api/causal/whatif                {question, target_station, horizon_ticks}
POST /api/simulation/start
POST /api/simulation/pause
POST /api/simulation/reset
POST /api/simulation/speed             {speed}
GET  /api/simulation/scenarios
POST /api/simulation/scenario          {scenario, target_station}
POST /api/demo/run
GET  /api/demo/status
GET  /api/virtual-sensors
GET  /api/manual-checks
POST /api/manual-check/{station_id}    {result: "pass"|"flag"}
GET  /api/maintenance/status
POST /api/maintenance/open
POST /api/maintenance/close
GET  /api/analytics/trends              plant-manager view: aggregated history
GET  /api/analytics/roi                 leadership view: transparent ROI estimate
GET  /api/twin/snapshot                REST fallback for the WebSocket feed
WS   /ws/twin                          live TwinState snapshot, about 1.25 Hz
```

---

## Project structure

```
omnitwin/
├── backend/
│   ├── app/
│   │   ├── api/            # REST routes + WebSocket endpoint
│   │   ├── adapters/       # documented placeholders: OPC-UA, UWB, Cosmos (not required)
│   │   ├── causal/         # causal DAG + counterfactual rollouts
│   │   ├── explainability/ # SHAP
│   │   ├── interventions/  # prescriptive engine
│   │   ├── ml/             # features, synthetic dataset, training, live prediction
│   │   ├── models/         # Pydantic request/response schemas
│   │   ├── simulation/     # graph, stations, vehicles, telemetry, engine, scenarios
│   │   ├── virtual_sensors/
│   │   ├── config.py, db.py, demo.py, main.py, persistence.py, runtime.py, twin_state.py
│   ├── tests/               # pytest suite (26 tests)
│   ├── models_store/        # trained model artifacts (shipped pre-trained)
│   ├── requirements.txt, Dockerfile, pytest.ini
├── frontend/
│   ├── src/
│   │   ├── components/      # dashboard panels
│   │   ├── charts/          # recharts wrappers (telemetry history, SHAP bars)
│   │   ├── hooks/           # useTwinSocket (WebSocket + auto-reconnect)
│   │   ├── services/        # REST client
│   │   ├── types/           # TS types mirroring backend schemas
│   │   ├── App.tsx, main.tsx
│   ├── package.json, vite.config.ts, tailwind.config.js, Dockerfile, nginx.conf
├── data/generated/           # synthetic training dataset (CSV)
├── scripts/
│   ├── generate_dataset.py
│   └── train_models.py
├── docs/architecture.md
├── docker-compose.yml
├── .env.example
├── LICENSE
└── README.md (this file)
```

---

## Running the test suite

```bash
cd backend
pip install -r requirements.txt
pytest -v
```

26 tests across `test_simulation.py`, `test_predictions.py`,
`test_bottleneck_model.py`, `test_defect_model.py`, `test_virtual_sensor.py`,
`test_causal_engine.py`, `test_interventions.py`, `test_sensor_tiers.py`,
and `test_alert_trust.py` — including an end-to-end test that injects an
anomaly, applies the top-ranked intervention, and asserts predicted risk
actually declines afterward, plus coverage for the manual-checklist
workflow, maintenance-window gating (both the block and the allow case),
and alert-outcome evaluation. All 43 currently pass (around 10-25s
depending on caching).

---

## Demo instructions (for judges / presenters)

1. Open the frontend. The line is running normally; you'll see vehicles
   moving and 30 stations color-coded by risk.
2. Click **Run Signature Demo** and narrate along with the on-screen step
   tracker and log, or drive it manually:
   - **Simulation Scenarios** panel -> *Torque Drift* (defaults to Station 9).
   - Watch stations downstream shift from green to yellow to orange as the
     `incoming_risk` signal (visible per-station in the detail drawer)
     arrives ahead of any local anomaly.
   - Click the highest-risk station, then the **Why?** tab for the SHAP
     breakdown.
   - **Fix it** tab, review the ranked interventions, **Apply Intervention**.
   - Watch the **Intervention Log** and the station's risk bars recover over
     the next several ticks.
3. **Reset Simulation** returns to a clean, deterministic starting state.

---

## Limitations

This is a CPU-based hackathon prototype using locally generated synthetic
manufacturing telemetry. Specific, honest caveats:

- **Not real data.** Every signal (torque, temperature, vibration, queueing,
  defects) is a simulation designed to be *physically plausible and
  internally correlated*, not measured from an actual plant.
- **Graph propagation, not a trained GNN.** The "Spatio-Temporal Graph
  Prediction Engine" is an explicit, inspectable NetworkX graph plus a
  decayed/delayed risk-propagation simulation, not a trained graph neural
  network (STGNN/GLTC). This was a deliberate choice for transparency and
  CPU speed; see `docs/architecture.md` for the reasoning.
- **Virtual sensor is a simplified thermal-balance heuristic**, not a
  trained physics-informed neural network (PINN).
- **Domain shift between offline training and the live engine.** The
  synthetic dataset generator approximates queue growth with a stochastic
  rule (for speed), while the live engine models actual discrete vehicles
  and queues. Both represent the same underlying quantity, but this is a
  known simplification rather than a perfectly matched train/serve
  distribution.
- **Counterfactual rollouts approximate intervention effects.** Ranking
  uses short re-simulations with hypothesized parameter changes; it does
  not model every real-world side effect of, say, physically replacing a
  tool (only `apply_intervention`'s real, immediate state mutation does
  that faithfully).
- **Defect labels are constructed, not observed.** They're generated from a
  documented, deterministic scoring function over the same physical signals
  used as model features -- a legitimate supervised-learning setup for a
  prototype, but not equivalent to labels from real inspected vehicles.
- **OPC-UA / UWB / NVIDIA Cosmos integrations are placeholders only**
  (`app/adapters/`) -- interfaces are documented for future work but nothing
  in the running prototype depends on them.

Industrial deployment would require integration with real sensors,
PLC/OPC-UA systems, validated physics models, real plant data, and
appropriate safety controls -- none of which this prototype claims to
provide.

## Future extensions

- Swap `SyntheticWorldGenerator` for a Cosmos/Omniverse-backed generator
  (interface already isolated in `app/adapters/cosmos_adapter.py`).
- Replace the graph-propagation heuristic with a trained STGNN once
  real/high-fidelity data is available.
- Real OPC-UA / UWB adapters implementing the `SensorAdapter` protocol in
  `app/adapters/simulated_sensor.py`.
- Multi-line / parallel-branch graph topology (today's graph is a single
  serpentine line; `LINE_GRAPH` is a general `networkx.DiGraph`, so branching
  is a topology change, not an architecture change).

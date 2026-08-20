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

### Option A — Docker (recommended for judges)

```bash
docker compose up --build
```

- Frontend: http://localhost:5173
- Backend docs (Swagger UI): http://localhost:8000/docs

First boot trains the ML models automatically (~30-60s the very first time;
the repo ships with pre-trained models under `backend/models_store/` so this
is normally instant). Everything else starts immediately.

### Option B — Local development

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

See [`docs/architecture.md`](docs/architecture.md) for the full ISO
23247-inspired layering diagram and a step-by-step trace of one demo cycle.
Short version:

```
Physical/Observable domain (simulated)
   -> Simulated data collection (correlated telemetry + virtual sensors)
   -> Digital Twin core (TwinState + SimulationEngine + PropagationEngine)
   -> Predictive intelligence (RandomForest bottleneck/defect models + SHAP)
   -> Prescriptive engine (causal counterfactual rollouts + intervention ranking)
   -> Command center (React dashboard, REST + WebSocket)
```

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
| Signature demo orchestration | `backend/app/demo.py` |
| REST API | `backend/app/api/routes.py` |
| WebSocket live feed | `backend/app/api/ws.py` |
| SQLite persistence (alerts/interventions/scenarios/snapshots) | `backend/app/db.py`, `app/persistence.py` |
| Dashboard | `frontend/src/App.tsx` + `frontend/src/components/*` |

---

## ML pipeline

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

## Virtual sensors

Stations **S11** and **S23** are configured with `has_physical_sensor = False`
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
`test_causal_engine.py`, and `test_interventions.py` — including an
end-to-end test that injects an anomaly, applies the top-ranked
intervention, and asserts predicted risk actually declines afterward. All
26 currently pass (around 9s once models are cached).

---

## Demo instructions (for judges / presenters)

1. `docker compose up --build` (or the two-terminal local dev setup above).
2. Open the frontend. The line is running normally; you'll see vehicles
   moving and 30 stations color-coded by risk.
3. Click **Run Signature Demo** and narrate along with the on-screen step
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
4. **Reset Simulation** returns to a clean, deterministic starting state.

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

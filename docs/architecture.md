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

This is called out explicitly in the UI and in the main README so the
distinction between "hackathon prototype" and "production/research
extension" is never blurred.

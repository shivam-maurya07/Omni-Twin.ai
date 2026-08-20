import { useState } from "react";
import Header from "./components/Header";
import StationGrid from "./components/StationGrid";
import AlertCenter from "./components/AlertCenter";
import PredictionPanel from "./components/PredictionPanel";
import ScenarioSimulator from "./components/ScenarioSimulator";
import DemoModeBar from "./components/DemoModeBar";
import VehiclePanel from "./components/VehiclePanel";
import InterventionLog from "./components/InterventionLog";
import StationDetailDrawer from "./components/StationDetailDrawer";
import { useTwinSocket } from "./hooks/useTwinSocket";
import { api } from "./services/api";

export default function App() {
  const { snapshot, status, demoLog } = useTwinSocket();
  const [selected, setSelected] = useState<string | null>(null);

  return (
    <div className="min-h-screen bg-[#0b0e14]">
      <Header snapshot={snapshot} connStatus={status} onRunDemo={() => api.runDemo().catch(() => {})} />

      <main className="mx-auto grid max-w-[1600px] grid-cols-12 gap-4 p-4">
        <section className="col-span-8 space-y-4">
          {snapshot && (
            <DemoModeBar active={snapshot.demo_mode_active} step={snapshot.demo_step_index} log={demoLog.length ? demoLog : snapshot.demo_log} />
          )}
          <StationGrid
            stations={snapshot?.stations ?? []}
            selected={selected}
            onSelect={setSelected}
            scenarioTarget={snapshot?.scenario_target ?? null}
          />
          <div className="grid grid-cols-2 gap-4">
            <VehiclePanel vehicles={snapshot?.vehicles ?? []} />
            <InterventionLog interventions={snapshot?.interventions ?? []} />
          </div>
        </section>

        <section className="col-span-4 space-y-4">
          <ScenarioSimulator activeScenario={snapshot?.active_scenario ?? "normal"} />
          <PredictionPanel stations={snapshot?.stations ?? []} onSelectStation={setSelected} />
          <div style={{ height: 320 }}>
            <AlertCenter alerts={snapshot?.alerts ?? []} onSelectStation={setSelected} />
          </div>
        </section>
      </main>

      {selected && <StationDetailDrawer stationId={selected} onClose={() => setSelected(null)} />}
    </div>
  );
}

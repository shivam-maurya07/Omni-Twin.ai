import { useState } from "react";
import Header, { type Role } from "./components/Header";
import StationGrid from "./components/StationGrid";
import DigitalTwin3D from "./three/DigitalTwin3D";
import { Boxes, LayoutGrid } from "lucide-react";
import AlertCenter from "./components/AlertCenter";
import PredictionPanel from "./components/PredictionPanel";
import ScenarioSimulator from "./components/ScenarioSimulator";
import DemoModeBar from "./components/DemoModeBar";
import VehiclePanel from "./components/VehiclePanel";
import InterventionLog from "./components/InterventionLog";
import StationDetailDrawer from "./components/StationDetailDrawer";
import PlantManagerView from "./components/PlantManagerView";
import LeadershipView from "./components/LeadershipView";
import { useTwinSocket } from "./hooks/useTwinSocket";
import { api } from "./services/api";

export default function App() {
  const { snapshot, status, demoLog } = useTwinSocket();
  const [selected, setSelected] = useState<string | null>(null);
  const [role, setRole] = useState<Role>("floor");
  const [view, setView] = useState<"2d" | "3d">("3d");

  return (
    <div className="min-h-screen bg-void">
      <Header
        snapshot={snapshot}
        connStatus={status}
        onRunDemo={() => api.runDemo().catch(() => {})}
        role={role}
        onRoleChange={setRole}
      />

      {role === "floor" && (
        <main className="mx-auto max-w-[1600px] space-y-4 p-5">
          {snapshot && (
            <DemoModeBar active={snapshot.demo_mode_active} step={snapshot.demo_step_index} log={demoLog.length ? demoLog : snapshot.demo_log} />
          )}

          <div className="grid grid-cols-12 gap-4">
            <section className="col-span-8 space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="font-display text-[13px] font-semibold tracking-tight text-ink">Digital Twin View</h2>
                <div className="flex items-center gap-0.5 rounded border border-hairline bg-raised p-0.5">
                  <button
                    onClick={() => setView("3d")}
                    className={`flex items-center gap-1.5 rounded-sm px-2.5 py-1 text-[11px] font-medium transition ${
                      view === "3d" ? "bg-signal text-[#0a0d12]" : "text-dim hover:text-ink"
                    }`}
                  >
                    <Boxes size={12} /> 3D
                  </button>
                  <button
                    onClick={() => setView("2d")}
                    className={`flex items-center gap-1.5 rounded-sm px-2.5 py-1 text-[11px] font-medium transition ${
                      view === "2d" ? "bg-signal text-[#0a0d12]" : "text-dim hover:text-ink"
                    }`}
                  >
                    <LayoutGrid size={12} /> 2D
                  </button>
                </div>
              </div>

              {view === "3d" ? (
                <DigitalTwin3D
                  stations={snapshot?.stations ?? []}
                  vehicles={snapshot?.vehicles ?? []}
                  selected={selected}
                  onSelect={setSelected}
                  scenarioTarget={snapshot?.scenario_target ?? null}
                />
              ) : (
                <StationGrid
                  stations={snapshot?.stations ?? []}
                  selected={selected}
                  onSelect={setSelected}
                  scenarioTarget={snapshot?.scenario_target ?? null}
                />
              )}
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
          </div>
        </main>
      )}

      {role === "plant_manager" && <PlantManagerView />}
      {role === "leadership" && <LeadershipView />}

      {selected && role === "floor" && (
        <StationDetailDrawer
          stationId={selected}
          onClose={() => setSelected(null)}
          maintenanceWindowOpen={snapshot?.maintenance_window_open ?? false}
        />
      )}
    </div>
  );
}

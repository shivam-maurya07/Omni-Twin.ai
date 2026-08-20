import { FlaskConical } from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "../services/api";
import type { ScenarioOption } from "../types/twin";

export default function ScenarioSimulator({ activeScenario }: { activeScenario: string }) {
  const [scenarios, setScenarios] = useState<ScenarioOption[]>([]);

  useEffect(() => {
    api.scenarios().then(setScenarios).catch(() => {});
  }, []);

  return (
    <div className="rounded-lg border border-edge bg-panel p-4">
      <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold text-white">
        <FlaskConical size={15} className="text-violet-400" /> Simulation Scenarios
      </h2>
      <div className="grid grid-cols-2 gap-2">
        {scenarios.map((s) => (
          <button
            key={s.key}
            onClick={() => api.setScenario(s.key, s.default_target ?? undefined)}
            className={`rounded-md border px-2.5 py-2 text-left text-[11px] font-medium transition ${
              activeScenario === s.key
                ? "border-sky-400 bg-sky-500/10 text-sky-300"
                : "border-edge bg-panel2 text-slate-300 hover:border-slate-600"
            }`}
          >
            {s.label}
            {s.default_target && <span className="ml-1 text-slate-500">S{String(s.default_target).padStart(2, "0")}</span>}
          </button>
        ))}
      </div>
      <button
        onClick={() => api.reset()}
        className="mt-3 w-full rounded-md border border-edge bg-panel2 px-2.5 py-2 text-[11px] font-medium text-slate-400 hover:bg-slate-800"
      >
        Reset Simulation
      </button>
    </div>
  );
}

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
    <div className="rounded border border-hairline bg-panel p-4">
      <h2 className="mb-3 flex items-center gap-2 font-display text-[13px] font-semibold tracking-tight text-ink">
        <FlaskConical size={14} className="text-signal" /> Simulation Scenarios
      </h2>
      <div className="grid grid-cols-2 gap-2">
        {scenarios.map((s) => (
          <button
            key={s.key}
            onClick={() => api.setScenario(s.key, s.default_target ?? undefined)}
            className={`rounded-sm border px-2.5 py-2 text-left text-[11px] font-medium transition-colors ${
              activeScenario === s.key
                ? "border-signal/50 bg-signal/10 text-signal"
                : "border-hairline bg-raised text-ink/80 hover:border-dim/60"
            }`}
          >
            {s.label}
            {s.default_target && <span className="ml-1 font-mono text-dim">S{String(s.default_target).padStart(2, "0")}</span>}
          </button>
        ))}
      </div>
      <button
        onClick={() => api.reset()}
        className="mt-3 w-full rounded-sm border border-hairline bg-raised px-2.5 py-2 text-[11px] font-medium text-dim transition hover:border-dim/60 hover:text-ink"
      >
        Reset Simulation
      </button>
    </div>
  );
}

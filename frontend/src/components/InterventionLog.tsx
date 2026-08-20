import { History } from "lucide-react";
import type { InterventionRecord } from "../types/twin";

export default function InterventionLog({ interventions }: { interventions: InterventionRecord[] }) {
  return (
    <div className="rounded-lg border border-edge bg-panel p-4">
      <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold text-white">
        <History size={15} className="text-slate-300" /> Intervention Log
      </h2>
      {interventions.length === 0 && <p className="text-xs text-slate-500">No interventions applied yet.</p>}
      <div className="space-y-2">
        {[...interventions].reverse().map((r) => (
          <div key={r.id} className="rounded-md border border-edge bg-panel2 px-3 py-2 text-[11px]">
            <div className="flex items-center justify-between">
              <span className="font-semibold text-white">{r.action.replaceAll("_", " ")} · {r.target}</span>
              <span className="text-slate-500">tick {r.tick}</span>
            </div>
            <div className="mt-0.5 text-slate-400">{r.description}</div>
            {r.after && r.before && (
              <div className="mt-1 flex gap-3 text-slate-500">
                <span>
                  bottleneck {pct(r.before.bottleneck_probability)} → {pct(r.after.bottleneck_probability)}
                </span>
                <span>
                  defect {pct(r.before.defect_probability)} → {pct(r.after.defect_probability)}
                </span>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}

function pct(v?: number) {
  return v === undefined || v === null ? "—" : `${Math.round(v * 100)}%`;
}

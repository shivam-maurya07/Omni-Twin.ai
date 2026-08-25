import { History } from "lucide-react";
import type { InterventionRecord } from "../types/twin";

export default function InterventionLog({ interventions }: { interventions: InterventionRecord[] }) {
  return (
    <div className="rounded border border-hairline bg-panel p-4">
      <h2 className="mb-3 flex items-center gap-2 font-display text-[13px] font-semibold tracking-tight text-ink">
        <History size={14} className="text-dim" /> Intervention Log
      </h2>
      {interventions.length === 0 && <p className="text-[12px] text-dim">No interventions applied yet.</p>}
      <div className="space-y-2">
        {[...interventions].reverse().map((r) => (
          <div key={r.id} className="rounded-sm border border-hairline bg-raised px-3 py-2 text-[11px]">
            <div className="flex items-center justify-between">
              <span className="font-medium text-ink">{r.action.replaceAll("_", " ")} · <span className="font-mono">{r.target}</span></span>
              <span className="font-mono text-dim">tick {r.tick}</span>
            </div>
            <div className="mt-0.5 text-dim">{r.description}</div>
            {r.after && r.before && (
              <div className="mt-1.5 flex gap-3 font-mono text-[10px] text-dim">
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

import { Brain } from "lucide-react";
import type { Station } from "../types/twin";

export default function PredictionPanel({ stations, onSelectStation }: { stations: Station[]; onSelectStation: (id: string) => void }) {
  const ranked = [...stations]
    .sort((a, b) => Math.max(b.bottleneck_probability, b.defect_probability) - Math.max(a.bottleneck_probability, a.defect_probability))
    .slice(0, 6);

  return (
    <div className="rounded border border-hairline bg-panel p-4">
      <h2 className="mb-3 flex items-center gap-2 font-display text-[13px] font-semibold tracking-tight text-ink">
        <Brain size={14} className="text-signal" /> Predictive Intelligence
      </h2>
      <div className="space-y-2">
        {ranked.map((s) => (
          <button
            key={s.id}
            onClick={() => onSelectStation(s.id)}
            className="w-full rounded-sm border border-hairline bg-raised px-3 py-2.5 text-left transition-colors hover:border-dim/60"
          >
            <div className="mb-1.5 flex items-center justify-between gap-2 text-[11.5px]">
              <span className="shrink-0 font-mono font-semibold text-ink">{s.id}</span>
              <span className="min-w-0 truncate text-dim" title={s.type}>{s.name}</span>
            </div>
            <Bar label="Bottleneck risk" value={s.bottleneck_probability} color="bg-orange-500" />
            <Bar label="Defect risk" value={s.defect_probability} color="bg-crimson" />
            {s.dominant_defect_class && s.defect_probability > 0.3 && (
              <div className="mt-1 text-[10px] text-crimson">Predicted: {s.dominant_defect_class}</div>
            )}
          </button>
        ))}
      </div>
    </div>
  );
}

function Bar({ label, value, color }: { label: string; value: number; color: string }) {
  return (
    <div className="mb-1.5 last:mb-0">
      <div className="mb-1 flex items-center justify-between font-mono text-[9.5px] text-dim">
        <span className="font-body">{label}</span>
        <span>{Math.round(value * 100)}%</span>
      </div>
      <div className="h-1 w-full overflow-hidden rounded-full bg-panel">
        <div className={`h-full rounded-full ${color}`} style={{ width: `${Math.min(100, value * 100)}%` }} />
      </div>
    </div>
  );
}

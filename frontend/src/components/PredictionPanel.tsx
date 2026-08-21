import { Brain } from "lucide-react";
import type { Station } from "../types/twin";

export default function PredictionPanel({ stations, onSelectStation }: { stations: Station[]; onSelectStation: (id: string) => void }) {
  const ranked = [...stations]
    .sort((a, b) => Math.max(b.bottleneck_probability, b.defect_probability) - Math.max(a.bottleneck_probability, a.defect_probability))
    .slice(0, 6);

  return (
    <div className="rounded-lg border border-edge bg-panel p-4">
      <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold text-white">
        <Brain size={15} className="text-teal-400" /> Predictive Intelligence
      </h2>
      <div className="space-y-2">
        {ranked.map((s) => (
          <button
            key={s.id}
            onClick={() => onSelectStation(s.id)}
            className="w-full rounded-md border border-edge bg-panel2 px-3 py-2 text-left hover:border-slate-600"
          >
            <div className="mb-1 flex items-center justify-between gap-2 text-xs">
              <span className="shrink-0 font-semibold text-white">{s.id}</span>
              <span className="min-w-0 truncate text-slate-500" title={s.type}>{s.name}</span>
            </div>
            <Bar label="Bottleneck risk" value={s.bottleneck_probability} color="bg-orange-500" />
            <Bar label="Defect risk" value={s.defect_probability} color="bg-rose-500" />
            {s.dominant_defect_class && s.defect_probability > 0.3 && (
              <div className="mt-1 text-[10px] text-rose-300">Predicted: {s.dominant_defect_class}</div>
            )}
          </button>
        ))}
      </div>
    </div>
  );
}

function Bar({ label, value, color }: { label: string; value: number; color: string }) {
  return (
    <div className="mb-1 last:mb-0">
      <div className="flex items-center justify-between text-[10px] text-slate-400">
        <span>{label}</span>
        <span className="tabular-nums">{Math.round(value * 100)}%</span>
      </div>
      <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
        <div className={`h-full ${color}`} style={{ width: `${Math.min(100, value * 100)}%` }} />
      </div>
    </div>
  );
}

import { Brain, TrendingUp } from "lucide-react";
import type { Station } from "../types/twin";

const RISK_DOT: Record<string, string> = {
  green: "bg-go", yellow: "bg-amber", orange: "bg-orange-500", red: "bg-crimson", blue: "bg-signal",
};

export default function PredictionPanel({ stations, onSelectStation }: { stations: Station[]; onSelectStation: (id: string) => void }) {
  const ranked = [...stations]
    .sort((a, b) => Math.max(b.bottleneck_probability, b.defect_probability) - Math.max(a.bottleneck_probability, a.defect_probability))
    .slice(0, 5);

  const top = ranked[0];

  return (
    <div className="rounded border border-hairline bg-panel p-4">
      <div className="mb-3 flex items-center justify-between">
        <h2 className="flex items-center gap-2 font-display text-[13px] font-semibold tracking-tight text-ink">
          <Brain size={14} className="text-signal" /> Predictive Intelligence
        </h2>
        <span className="rounded-sm border border-signal/25 bg-signal/10 px-1.5 py-0.5 font-mono text-[9px] font-medium text-signal">
          MODEL LIVE
        </span>
      </div>

      {top && (Math.max(top.bottleneck_probability, top.defect_probability) > 0.45) && (
        <button
          onClick={() => onSelectStation(top.id)}
          className="mb-3 flex w-full items-center gap-2.5 rounded-sm border border-crimson/30 bg-crimson/[0.07] px-3 py-2 text-left transition hover:bg-crimson/[0.1]"
        >
          <TrendingUp size={13} className="shrink-0 text-crimson" />
          <span className="text-[11px] text-ink/90">
            <span className="font-mono font-semibold text-crimson">{top.id}</span> is the highest-priority watch right now
          </span>
        </button>
      )}

      <div className="space-y-2">
        {ranked.map((s, i) => (
          <button
            key={s.id}
            onClick={() => onSelectStation(s.id)}
            className="w-full rounded-sm border border-hairline bg-raised px-3 py-2.5 text-left transition-colors hover:border-signal/40"
          >
            <div className="mb-1.5 flex items-center justify-between gap-2">
              <div className="flex min-w-0 items-center gap-2">
                <span className="font-mono text-[9.5px] text-dim">#{i + 1}</span>
                <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${RISK_DOT[s.risk_level]}`} />
                <span className="shrink-0 font-mono text-[11.5px] font-semibold text-ink">{s.id}</span>
                <span className="min-w-0 truncate text-[11px] text-dim" title={s.type}>{s.name}</span>
              </div>
            </div>
            <Bar label="Bottleneck risk" value={s.bottleneck_probability} color="bg-orange-500" />
            <Bar label="Defect risk" value={s.defect_probability} color="bg-crimson" />
            {s.dominant_defect_class && s.defect_probability > 0.3 && (
              <div className="mt-1.5 flex items-center gap-1 font-mono text-[10px] text-crimson">
                <span className="opacity-70">predicted:</span> {s.dominant_defect_class}
              </div>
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
        <span className="text-ink/80">{Math.round(value * 100)}%</span>
      </div>
      <div className="h-1 w-full overflow-hidden rounded-full bg-panel">
        <div className={`h-full rounded-full transition-all ${color}`} style={{ width: `${Math.min(100, value * 100)}%` }} />
      </div>
    </div>
  );
}

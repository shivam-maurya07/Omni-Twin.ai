import { AlertTriangle, ShieldCheck } from "lucide-react";
import type { Alert } from "../types/twin";

const SEV_STYLE: Record<string, string> = {
  HIGH: "border-crimson/35 bg-crimson/[0.08] text-crimson",
  MEDIUM: "border-amber/35 bg-amber/[0.08] text-amber",
  LOW: "border-hairline bg-raised text-dim",
};

const SEV_DOT: Record<string, string> = {
  HIGH: "bg-crimson",
  MEDIUM: "bg-amber",
  LOW: "bg-dim",
};

export default function AlertCenter({ alerts, onSelectStation }: { alerts: Alert[]; onSelectStation: (id: string) => void }) {
  const active = [...alerts].reverse();
  const counts = {
    HIGH: alerts.filter((a) => a.severity === "HIGH").length,
    MEDIUM: alerts.filter((a) => a.severity === "MEDIUM").length,
    LOW: alerts.filter((a) => a.severity === "LOW").length,
  };

  return (
    <div className="flex h-full flex-col rounded border border-hairline bg-panel p-4">
      <div className="mb-3 flex items-center justify-between">
        <h2 className="flex items-center gap-2 font-display text-[13px] font-semibold tracking-tight text-ink">
          <AlertTriangle size={14} className="text-amber" /> Active Alerts
        </h2>
        {alerts.length > 0 && (
          <div className="flex items-center gap-2 font-mono text-[10px]">
            {counts.HIGH > 0 && <span className="text-crimson">{counts.HIGH} high</span>}
            {counts.MEDIUM > 0 && <span className="text-amber">{counts.MEDIUM} med</span>}
          </div>
        )}
      </div>

      <div className="flex-1 space-y-2 overflow-y-auto pr-1">
        {alerts.length === 0 && (
          <div className="flex flex-col items-center justify-center gap-2 py-8 text-center">
            <ShieldCheck size={22} className="text-go/70" />
            <p className="text-[11.5px] text-dim">No active alerts. Line nominal.</p>
          </div>
        )}
        {active.map((a) => (
          <button
            key={a.id}
            onClick={() => a.station && onSelectStation(a.station)}
            className={`block w-full rounded-sm border px-3 py-2.5 text-left text-[11.5px] transition-colors hover:border-dim/60 ${SEV_STYLE[a.severity]}`}
          >
            <div className="flex items-center justify-between">
              <span className="flex items-center gap-1.5 font-mono text-[9.5px] font-semibold tracking-wide">
                <span className={`h-1.5 w-1.5 rounded-full ${SEV_DOT[a.severity]}`} />
                {a.severity}
                {a.station && <span className="text-dim">· {a.station}</span>}
              </span>
              <span className="font-mono text-[9.5px] opacity-60">tick {a.tick}</span>
            </div>
            <div className="mt-1.5 font-medium text-ink/90">{a.title}</div>
            <div className="mt-0.5 leading-snug opacity-80">{a.message}</div>
          </button>
        ))}
      </div>
    </div>
  );
}

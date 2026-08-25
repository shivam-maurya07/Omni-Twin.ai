import { AlertTriangle } from "lucide-react";
import type { Alert } from "../types/twin";

const SEV_STYLE: Record<string, string> = {
  HIGH: "border-crimson/35 bg-crimson/10 text-crimson",
  MEDIUM: "border-amber/35 bg-amber/10 text-amber",
  LOW: "border-hairline bg-raised text-dim",
};

export default function AlertCenter({ alerts, onSelectStation }: { alerts: Alert[]; onSelectStation: (id: string) => void }) {
  return (
    <div className="flex h-full flex-col rounded border border-hairline bg-panel p-4">
      <h2 className="mb-3 flex items-center gap-2 font-display text-[13px] font-semibold tracking-tight text-ink">
        <AlertTriangle size={14} className="text-amber" /> Active Alerts
      </h2>
      <div className="flex-1 space-y-2 overflow-y-auto pr-1">
        {alerts.length === 0 && <p className="text-[12px] text-dim">No active alerts. Line nominal.</p>}
        {[...alerts].reverse().map((a) => (
          <button
            key={a.id}
            onClick={() => a.station && onSelectStation(a.station)}
            className={`block w-full rounded-sm border px-3 py-2 text-left text-[11.5px] transition-colors hover:border-dim/60 ${SEV_STYLE[a.severity]}`}
          >
            <div className="flex items-center justify-between">
              <span className="font-mono text-[10px] font-semibold tracking-wide">{a.severity}</span>
              <span className="font-mono text-[10px] opacity-70">tick {a.tick}</span>
            </div>
            <div className="mt-1 font-medium text-ink/90">{a.title}</div>
            <div className="mt-0.5 opacity-80">{a.message}</div>
          </button>
        ))}
      </div>
    </div>
  );
}

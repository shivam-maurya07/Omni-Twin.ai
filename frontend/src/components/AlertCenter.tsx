import { AlertTriangle } from "lucide-react";
import type { Alert } from "../types/twin";

const SEV_STYLE: Record<string, string> = {
  HIGH: "border-rose-500/40 bg-rose-500/10 text-rose-300",
  MEDIUM: "border-amber-500/40 bg-amber-500/10 text-amber-300",
  LOW: "border-slate-600/40 bg-slate-700/20 text-slate-300",
};

export default function AlertCenter({ alerts, onSelectStation }: { alerts: Alert[]; onSelectStation: (id: string) => void }) {
  return (
    <div className="flex h-full flex-col rounded-lg border border-edge bg-panel p-4">
      <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold text-white">
        <AlertTriangle size={15} className="text-amber-400" /> Active Alerts
      </h2>
      <div className="flex-1 space-y-2 overflow-y-auto pr-1">
        {alerts.length === 0 && <p className="text-xs text-slate-500">No active alerts. Line nominal.</p>}
        {[...alerts].reverse().map((a) => (
          <button
            key={a.id}
            onClick={() => a.station && onSelectStation(a.station)}
            className={`block w-full rounded-md border px-3 py-2 text-left text-xs ${SEV_STYLE[a.severity]}`}
          >
            <div className="flex items-center justify-between">
              <span className="font-semibold">{a.severity}</span>
              <span className="text-[10px] opacity-70">tick {a.tick}</span>
            </div>
            <div className="mt-0.5 font-medium">{a.title}</div>
            <div className="mt-0.5 text-[11px] opacity-80">{a.message}</div>
          </button>
        ))}
      </div>
    </div>
  );
}

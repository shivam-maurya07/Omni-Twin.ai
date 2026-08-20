import { Activity, Gauge, Pause, Play, RotateCcw, Zap } from "lucide-react";
import type { TwinSnapshot } from "../types/twin";
import { api } from "../services/api";

interface Props {
  snapshot: TwinSnapshot | null;
  connStatus: string;
  onRunDemo: () => void;
}

export default function Header({ snapshot, connStatus, onRunDemo }: Props) {
  const running = snapshot?.running ?? false;

  return (
    <header className="flex items-center justify-between border-b border-edge bg-panel px-6 py-3">
      <div className="flex items-center gap-3">
        <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-sky-500/15 text-sky-400">
          <Activity size={20} />
        </div>
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-lg font-semibold tracking-tight text-white">OMNITWIN.AI</h1>
            <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] font-medium text-slate-400">
              Predictive Digital Twin
            </span>
          </div>
          <div className="flex items-center gap-1.5 text-xs text-slate-400">
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                connStatus === "open" ? "bg-emerald-400" : "bg-amber-400"
              }`}
            />
            {connStatus === "open" ? "LIVE" : connStatus.toUpperCase()}
            {snapshot && <span className="text-slate-600">· tick {snapshot.tick}</span>}
          </div>
        </div>
      </div>

      <div className="flex items-center gap-6">
        <Stat label="Vehicles in production" value={snapshot?.vehicle_count ?? 0} />
        <Stat label="Throughput / 100 ticks" value={snapshot?.throughput_rate ?? 0} />
        <Stat
          label="Active alerts"
          value={snapshot?.alerts.filter((a) => !a.resolved).length ?? 0}
          accent={snapshot && snapshot.alerts.length > 0 ? "text-amber-400" : undefined}
        />
        <Stat
          label="High risk stations"
          value={snapshot?.stations.filter((s) => s.risk_level === "red").length ?? 0}
          accent="text-rose-400"
        />

        <div className="mx-2 h-8 w-px bg-edge" />

        <button
          onClick={() => (running ? api.pause() : api.start())}
          className="flex items-center gap-1.5 rounded-md border border-edge bg-panel2 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-800"
        >
          {running ? <Pause size={14} /> : <Play size={14} />}
          {running ? "Pause" : "Resume"}
        </button>
        <button
          onClick={() => api.reset()}
          className="flex items-center gap-1.5 rounded-md border border-edge bg-panel2 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-800"
        >
          <RotateCcw size={14} /> Reset
        </button>
        <button
          onClick={onRunDemo}
          disabled={snapshot?.demo_mode_active}
          className="flex items-center gap-1.5 rounded-md bg-sky-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-sky-400 disabled:cursor-not-allowed disabled:opacity-50"
        >
          <Zap size={14} /> {snapshot?.demo_mode_active ? "Demo running..." : "Run Signature Demo"}
        </button>
      </div>
    </header>
  );
}

function Stat({ label, value, accent }: { label: string; value: number; accent?: string }) {
  return (
    <div className="text-right">
      <div className={`text-lg font-semibold tabular-nums ${accent ?? "text-white"}`}>{value}</div>
      <div className="text-[10px] uppercase tracking-wide text-slate-500">{label}</div>
    </div>
  );
}

export function GaugeIcon() {
  return <Gauge size={14} />;
}

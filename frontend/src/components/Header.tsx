import { Activity, Lock, Pause, Play, RotateCcw, Unlock, Zap } from "lucide-react";
import type { TwinSnapshot } from "../types/twin";
import { api } from "../services/api";

export type Role = "floor" | "plant_manager" | "leadership";

interface Props {
  snapshot: TwinSnapshot | null;
  connStatus: string;
  onRunDemo: () => void;
  role: Role;
  onRoleChange: (r: Role) => void;
}

const ROLES: { key: Role; label: string }[] = [
  { key: "floor", label: "Floor" },
  { key: "plant_manager", label: "Plant Manager" },
  { key: "leadership", label: "Leadership" },
];

export default function Header({ snapshot, connStatus, onRunDemo, role, onRoleChange }: Props) {
  const running = snapshot?.running ?? false;
  const windowOpen = snapshot?.maintenance_window_open ?? false;
  const activeAlerts = snapshot?.alerts.filter((a) => !a.resolved).length ?? 0;
  const highRisk = snapshot?.stations.filter((s) => s.risk_level === "red").length ?? 0;
  const isLive = connStatus === "open";

  return (
    <header className="border-b border-hairline bg-panel">
      <div className="flex items-center justify-between px-6 py-4">
        <div className="flex items-center gap-3.5">
          <div className="relative flex h-10 w-10 items-center justify-center rounded-md border border-signal/30 bg-gradient-to-br from-raised to-panel text-signal shadow-[0_0_18px_-4px_rgba(45,212,191,0.45)]">
            <Activity size={19} strokeWidth={2.25} />
            <span className={`absolute -right-1 -top-1 h-2.5 w-2.5 rounded-full border-2 border-panel ${isLive ? "bg-go" : "bg-amber"}`} />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="font-display text-[17px] font-bold leading-none tracking-tight text-ink">
                OMNITWIN<span className="text-signal">.AI</span>
              </h1>
              <span className="rounded-sm border border-hairline bg-raised px-1.5 py-0.5 font-mono text-[9px] font-medium tracking-[0.08em] text-dim">
                PREDICTIVE DIGITAL TWIN
              </span>
            </div>
            <div className="mt-1 flex items-center gap-1.5 font-mono text-[10.5px] text-dim">
              <span className="relative flex h-1.5 w-1.5">
                {isLive && <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-go opacity-60" />}
                <span className={`relative inline-flex h-1.5 w-1.5 rounded-full ${isLive ? "bg-go" : "bg-amber"}`} />
              </span>
              <span className={isLive ? "text-go" : "text-amber"}>{isLive ? "LIVE" : connStatus.toUpperCase()}</span>
              {snapshot && <span className="text-dim/70">· tick {snapshot.tick}</span>}
            </div>
          </div>
        </div>

        <div className="flex items-center gap-0.5 rounded border border-hairline bg-raised p-0.5">
          {ROLES.map((r) => (
            <button
              key={r.key}
              onClick={() => onRoleChange(r.key)}
              className={`rounded-sm px-3.5 py-1.5 text-[12px] font-medium transition-all ${
                role === r.key ? "bg-signal text-[#0a0d12] shadow-sm" : "text-dim hover:text-ink"
              }`}
            >
              {r.label}
            </button>
          ))}
        </div>
      </div>

      <div className="flex items-center justify-between border-t border-hairline px-6 py-3">
        <div className="flex items-center divide-x divide-hairline">
          <Stat label="Vehicles in production" value={snapshot?.vehicle_count ?? 0} first />
          <Stat label="Throughput / 100 ticks" value={snapshot?.throughput_rate ?? 0} />
          <Stat label="Active alerts" value={activeAlerts} accent={activeAlerts > 0 ? "text-amber" : undefined} />
          <Stat label="High risk stations" value={highRisk} accent={highRisk > 0 ? "text-crimson" : undefined} />
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={() => (windowOpen ? api.closeMaintenanceWindow() : api.openMaintenanceWindow())}
            title="Real plants only allow tooling/line changes during a scheduled window"
            className={`flex items-center gap-1.5 rounded-sm border px-3 py-1.5 text-[12px] font-medium transition ${
              windowOpen
                ? "border-signal/40 bg-signal/10 text-signal hover:bg-signal/15"
                : "border-hairline bg-raised text-dim hover:text-ink"
            }`}
          >
            {windowOpen ? <Unlock size={13} /> : <Lock size={13} />}
            Maintenance {windowOpen ? "open" : "closed"}
          </button>

          <button
            onClick={() => (running ? api.pause() : api.start())}
            className="flex items-center gap-1.5 rounded-sm border border-hairline bg-raised px-3 py-1.5 text-[12px] font-medium text-ink transition hover:border-dim"
          >
            {running ? <Pause size={13} /> : <Play size={13} />}
            {running ? "Pause" : "Resume"}
          </button>
          <button
            onClick={() => api.reset()}
            className="flex items-center gap-1.5 rounded-sm border border-hairline bg-raised px-3 py-1.5 text-[12px] font-medium text-ink transition hover:border-dim"
          >
            <RotateCcw size={13} /> Reset
          </button>
          <button
            onClick={onRunDemo}
            disabled={snapshot?.demo_mode_active}
            className="flex items-center gap-1.5 rounded-sm bg-signal px-3.5 py-1.5 text-[12px] font-semibold text-[#0a0d12] shadow-[0_0_14px_-4px_rgba(45,212,191,0.6)] transition hover:bg-signal/90 disabled:cursor-not-allowed disabled:opacity-50 disabled:shadow-none"
          >
            <Zap size={13} /> {snapshot?.demo_mode_active ? "Running…" : "Run Signature Demo"}
          </button>
        </div>
      </div>
    </header>
  );
}

function Stat({ label, value, accent, first }: { label: string; value: number; accent?: string; first?: boolean }) {
  return (
    <div className={`${first ? "pr-5" : "px-5"} text-left`}>
      <div className={`font-mono text-[19px] font-semibold leading-none ${accent ?? "text-ink"}`}>{value}</div>
      <div className="mt-1 font-mono text-[9.5px] uppercase tracking-[0.1em] text-dim">{label}</div>
    </div>
  );
}

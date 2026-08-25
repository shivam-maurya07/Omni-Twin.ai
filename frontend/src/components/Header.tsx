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

  return (
    <header className="border-b border-hairline bg-panel">
      <div className="flex items-center justify-between px-6 py-3.5">
        <div className="flex items-center gap-3">
          <div className="flex h-8 w-8 items-center justify-center rounded border border-hairline bg-raised text-signal">
            <Activity size={16} />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="font-display text-[15px] font-semibold tracking-tight text-ink">OMNITWIN.AI</h1>
              <span className="rounded-sm border border-hairline px-1.5 py-px font-mono text-[9.5px] tracking-wide text-dim">
                PREDICTIVE DIGITAL TWIN
              </span>
            </div>
            <div className="mt-0.5 flex items-center gap-1.5 font-mono text-[10.5px] text-dim">
              <span className={`h-1.5 w-1.5 rounded-full ${connStatus === "open" ? "bg-go" : "bg-amber"}`} />
              {connStatus === "open" ? "LIVE" : connStatus.toUpperCase()}
              {snapshot && <span className="text-dim/70">· tick {snapshot.tick}</span>}
            </div>
          </div>
        </div>

        <div className="flex items-center gap-0.5 rounded border border-hairline bg-raised p-0.5">
          {ROLES.map((r) => (
            <button
              key={r.key}
              onClick={() => onRoleChange(r.key)}
              className={`rounded-sm px-3 py-1.5 text-[12px] font-medium transition ${
                role === r.key ? "bg-signal text-[#0a0d12]" : "text-dim hover:text-ink"
              }`}
            >
              {r.label}
            </button>
          ))}
        </div>
      </div>

      <div className="flex items-center justify-between border-t border-hairline px-6 py-2.5">
        <div className="flex items-center divide-x divide-hairline">
          <Stat label="Vehicles in production" value={snapshot?.vehicle_count ?? 0} first />
          <Stat label="Throughput / 100 ticks" value={snapshot?.throughput_rate ?? 0} />
          <Stat label="Active alerts" value={activeAlerts} accent={activeAlerts > 0 ? "text-amber" : undefined} />
          <Stat label="High risk stations" value={highRisk} accent="text-crimson" />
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
            className="flex items-center gap-1.5 rounded-sm border border-hairline bg-raised px-3 py-1.5 text-[12px] font-medium text-ink hover:border-dim"
          >
            {running ? <Pause size={13} /> : <Play size={13} />}
            {running ? "Pause" : "Resume"}
          </button>
          <button
            onClick={() => api.reset()}
            className="flex items-center gap-1.5 rounded-sm border border-hairline bg-raised px-3 py-1.5 text-[12px] font-medium text-ink hover:border-dim"
          >
            <RotateCcw size={13} /> Reset
          </button>
          <button
            onClick={onRunDemo}
            disabled={snapshot?.demo_mode_active}
            className="flex items-center gap-1.5 rounded-sm bg-signal px-3.5 py-1.5 text-[12px] font-semibold text-[#0a0d12] transition hover:bg-signal/90 disabled:cursor-not-allowed disabled:opacity-50"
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
      <div className={`font-mono text-[17px] font-medium leading-none ${accent ?? "text-ink"}`}>{value}</div>
      <div className="mt-1 font-mono text-[9.5px] uppercase tracking-[0.1em] text-dim">{label}</div>
    </div>
  );
}

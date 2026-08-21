import type { Station } from "../types/twin";

const RISK_COLOR: Record<string, string> = {
  green: "bg-emerald-500",
  yellow: "bg-amber-400",
  orange: "bg-orange-500",
  red: "bg-rose-500",
  blue: "bg-sky-400",
};

const RISK_RING: Record<string, string> = {
  green: "ring-emerald-500/40",
  yellow: "ring-amber-400/50",
  orange: "ring-orange-500/60",
  red: "ring-rose-500/70",
  blue: "ring-sky-400/60",
};

interface Props {
  stations: Station[];
  selected: string | null;
  onSelect: (id: string) => void;
  scenarioTarget: string | null;
}

export default function StationGrid({ stations, selected, onSelect, scenarioTarget }: Props) {
  const rows = Math.max(...stations.map((s) => s.row), 0) + 1;
  const cols = Math.max(...stations.map((s) => s.col), 0) + 1;

  return (
    <div className="rounded-lg border border-edge bg-panel p-4">
      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-sm font-semibold text-white">Assembly Line — Digital Twin</h2>
        <Legend />
      </div>
      <div
        className="grid gap-3"
        style={{ gridTemplateRows: `repeat(${rows}, minmax(0,1fr))`, gridTemplateColumns: `repeat(${cols}, minmax(0,1fr))` }}
      >
        {stations.map((s) => (
          <button
            key={s.id}
            onClick={() => onSelect(s.id)}
            style={{ gridRow: s.row + 1, gridColumn: s.col + 1 }}
            className={`group relative flex flex-col justify-between rounded-md border p-2 text-left transition
              ${selected === s.id ? "border-sky-400 bg-slate-800" : "border-edge bg-panel2 hover:border-slate-600"}
              ${s.id === scenarioTarget ? "ring-2 ring-rose-500 animate-pulse" : ""}`}
          >
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-semibold text-slate-300">{s.id}</span>
              <span className={`h-2.5 w-2.5 rounded-full ${RISK_COLOR[s.risk_level]} ring-4 ${RISK_RING[s.risk_level]}`} />
            </div>
            <div className="mt-1 truncate text-[10px] text-slate-500" title={s.type}>{s.name}</div>
            <div className="mt-1 flex items-center justify-between text-[10px] text-slate-400">
              <span>Q {s.queue_length}/{s.capacity}</span>
              <span className={statusColor(s.status)}>{s.status}</span>
            </div>
            {!s.has_physical_sensor && (
              <span className="absolute -top-1.5 -right-1.5 rounded-full bg-indigo-500 px-1 text-[8px] font-bold text-white">
                VS
              </span>
            )}
          </button>
        ))}
      </div>
    </div>
  );
}

function statusColor(status: string) {
  switch (status) {
    case "blocked": return "text-rose-400";
    case "maintenance": return "text-sky-400";
    case "running": return "text-emerald-400";
    default: return "text-slate-500";
  }
}

function Legend() {
  const items: [string, string][] = [
    ["green", "Normal"], ["yellow", "Warning"], ["orange", "Degrading"], ["red", "High risk"], ["blue", "Intervention"],
  ];
  return (
    <div className="flex items-center gap-3 text-[10px] text-slate-400">
      {items.map(([k, label]) => (
        <span key={k} className="flex items-center gap-1">
          <span className={`h-2 w-2 rounded-full ${RISK_COLOR[k]}`} /> {label}
        </span>
      ))}
      <span className="flex items-center gap-1 border-l border-edge pl-3">
        <span className="rounded-full bg-indigo-500 px-1 text-[8px] font-bold text-white">VS</span> Virtual sensor
      </span>
    </div>
  );
}

import type { Station } from "../types/twin";

const RISK_COLOR: Record<string, string> = {
  green: "bg-go",
  yellow: "bg-amber",
  orange: "bg-orange-500",
  red: "bg-crimson",
  blue: "bg-signal",
};

const RISK_RING: Record<string, string> = {
  green: "ring-go/25",
  yellow: "ring-amber/30",
  orange: "ring-orange-500/35",
  red: "ring-crimson/45",
  blue: "ring-signal/40",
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
    <div className="rounded border border-hairline bg-panel p-5">
      <div className="mb-4 flex items-center justify-between">
        <h2 className="font-display text-[13px] font-semibold tracking-tight text-ink">Assembly Line</h2>
        <Legend />
      </div>
      <div
        className="grid gap-2.5"
        style={{ gridTemplateRows: `repeat(${rows}, minmax(0,1fr))`, gridTemplateColumns: `repeat(${cols}, minmax(0,1fr))` }}
      >
        {stations.map((s) => (
          <button
            key={s.id}
            onClick={() => onSelect(s.id)}
            style={{ gridRow: s.row + 1, gridColumn: s.col + 1 }}
            className={`group relative flex flex-col justify-between rounded-sm border p-2.5 text-left transition-colors
              ${selected === s.id ? "border-signal bg-raised" : "border-hairline bg-panel hover:border-dim/60"}
              ${s.id === scenarioTarget ? "ring-1 ring-crimson" : ""}`}
          >
            <div className="flex items-center justify-between">
              <span className="font-mono text-[11px] font-medium text-dim">{s.id}</span>
              <span className={`h-2 w-2 rounded-full ${RISK_COLOR[s.risk_level]} ring-4 ${RISK_RING[s.risk_level]}`} />
            </div>
            <div className="mt-1.5 truncate text-[10.5px] leading-tight text-ink/90" title={s.type}>{s.name}</div>
            <div className="mt-1.5 flex items-center justify-between font-mono text-[9.5px] text-dim">
              <span>Q {s.queue_length}/{s.capacity}</span>
              <span className={statusColor(s.status)}>{s.status}</span>
            </div>
            {s.sensor_tier === "virtual" && (
              <span className="absolute -top-1.5 -right-1.5 rounded-full bg-signal px-1 font-mono text-[8px] font-bold text-[#0a0d12]">
                VS
              </span>
            )}
            {s.sensor_tier === "manual" && (
              <span
                className={`absolute -top-1.5 -right-1.5 rounded-full px-1 font-mono text-[8px] font-bold text-[#0a0d12] ${
                  s.manual_check_result === "flag" ? "bg-crimson text-white" : "bg-amber"
                }`}
                title={`Manual checklist · last result: ${s.manual_check_result ?? "none"} · confidence ${s.manual_check_confidence ?? "?"}%`}
              >
                MC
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
    case "blocked": return "text-crimson";
    case "maintenance": return "text-signal";
    case "running": return "text-go";
    default: return "text-dim";
  }
}

function Legend() {
  const items: [string, string][] = [
    ["green", "Normal"], ["yellow", "Warning"], ["orange", "Degrading"], ["red", "High risk"], ["blue", "Intervention"],
  ];
  return (
    <div className="flex items-center gap-3 font-mono text-[9.5px] text-dim">
      {items.map(([k, label]) => (
        <span key={k} className="flex items-center gap-1">
          <span className={`h-1.5 w-1.5 rounded-full ${RISK_COLOR[k]}`} /> {label}
        </span>
      ))}
      <span className="flex items-center gap-1 border-l border-hairline pl-3">
        <span className="rounded-full bg-signal px-1 text-[8px] font-bold text-[#0a0d12]">VS</span> Virtual sensor
      </span>
      <span className="flex items-center gap-1">
        <span className="rounded-full bg-amber px-1 text-[8px] font-bold text-[#0a0d12]">MC</span> Manual checklist
      </span>
    </div>
  );
}

import { Sparkles } from "lucide-react";

const STEPS = [
  "Normal operation", "Anomaly injected", "Propagating", "Risk predicted",
  "Root cause explained", "Intervention recommended", "Intervention applied", "Recovered",
];

export default function DemoModeBar({ active, step, log }: { active: boolean; step: number; log: string[] }) {
  if (!active && log.length === 0) return null;
  return (
    <div className="rounded-lg border border-sky-500/30 bg-sky-500/5 p-3">
      <div className="mb-2 flex items-center gap-2 text-xs font-semibold text-sky-300">
        <Sparkles size={14} /> Signature Demo {active ? "— running" : "— finished"}
      </div>
      <div className="mb-2 flex gap-1">
        {STEPS.map((label, i) => (
          <div key={label} className="flex-1">
            <div className={`h-1.5 rounded-full ${i <= step ? "bg-sky-400" : "bg-slate-800"}`} />
            <div className={`mt-1 truncate text-[9px] ${i <= step ? "text-sky-300" : "text-slate-600"}`}>{label}</div>
          </div>
        ))}
      </div>
      <div className="max-h-24 space-y-0.5 overflow-y-auto text-[11px] text-slate-400">
        {log.slice(-6).map((l, i) => <div key={i}>› {l}</div>)}
      </div>
    </div>
  );
}

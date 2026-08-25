import { Radio } from "lucide-react";

const STEPS = [
  "Normal", "Anomaly", "Propagating", "Predicted",
  "Explained", "Recommended", "Applied", "Recovered",
];

export default function DemoModeBar({ active, step, log }: { active: boolean; step: number; log: string[] }) {
  if (!active && log.length === 0) return null;
  const progress = STEPS.length > 1 ? step / (STEPS.length - 1) : 0;

  return (
    <div className="rounded border border-hairline bg-panel">
      <div className="flex items-center justify-between border-b border-hairline px-5 py-3">
        <div className="flex items-center gap-2.5">
          <Radio size={14} className={active ? "text-signal" : "text-dim"} />
          <span className="font-display text-[13px] font-semibold tracking-tight text-ink">
            Signature Walkthrough
          </span>
        </div>
        <span className={`font-mono text-[10px] uppercase tracking-[0.14em] ${active ? "text-signal" : "text-dim"}`}>
          {active ? "in progress" : "complete"}
        </span>
      </div>

      <div className="px-5 pt-5">
        <div className="relative">
          <div className="spine-track">
            <span style={{ transform: `scaleX(${progress})` }} />
          </div>
          <div className="mt-3 grid" style={{ gridTemplateColumns: `repeat(${STEPS.length}, 1fr)` }}>
            {STEPS.map((label, i) => {
              const reached = i <= step;
              return (
                <div key={label} className="flex flex-col items-center gap-1.5 text-center">
                  <span
                    className={`h-2 w-2 rounded-full border transition-colors ${
                      reached ? "border-signal bg-signal" : "border-hairline bg-panel"
                    } ${i === step && active ? "animate-pulse" : ""}`}
                  />
                  <span className={`font-mono text-[9.5px] leading-tight ${reached ? "text-ink" : "text-dim"}`}>
                    {label}
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      <div className="telemetry-log max-h-32 space-y-1 overflow-y-auto px-5 py-4 text-dim">
        {log.slice(-8).map((l, i) => (
          <div key={i} className="line flex gap-2">
            <span className="shrink-0 text-signal/70">›</span>
            <span>{l}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

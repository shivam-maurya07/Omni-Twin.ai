import { useEffect, useState } from "react";
import { DollarSign, Info, RefreshCw } from "lucide-react";
import { api } from "../services/api";
import type { RoiBreakdown } from "../types/twin";

export default function LeadershipView() {
  const [roi, setRoi] = useState<RoiBreakdown | null>(null);
  const [loading, setLoading] = useState(false);

  function load() {
    setLoading(true);
    api.roi().then(setRoi).catch(() => {}).finally(() => setLoading(false));
  }

  useEffect(() => {
    load();
    const t = setInterval(load, 10000);
    return () => clearInterval(t);
  }, []);

  return (
    <div className="mx-auto max-w-4xl space-y-4 p-4">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="flex items-center gap-2 text-lg font-semibold text-white">
            <DollarSign size={18} className="text-emerald-400" /> Leadership View — Business Case
          </h2>
          <p className="text-xs text-slate-500">
            A transparent, auditable estimate — every number below is either read straight off the
            live twin or a clearly labeled assumption, never a hidden "AI-generated" figure.
          </p>
        </div>
        <button
          onClick={load}
          className="flex items-center gap-1.5 rounded-md border border-edge bg-panel2 px-3 py-1.5 text-xs text-slate-300 hover:bg-slate-800"
        >
          <RefreshCw size={13} className={loading ? "animate-spin" : ""} /> Refresh
        </button>
      </div>

      {!roi && <p className="text-sm text-slate-500">Loading...</p>}

      {roi && (
        <>
          <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/5 p-5">
            <div className="text-[11px] uppercase tracking-wide text-emerald-300">Estimated savings so far, this session</div>
            <div className="mt-1 text-4xl font-bold text-emerald-300">
              ${roi.estimated_savings_usd.total.toLocaleString()}
            </div>
            <div className="mt-3 grid grid-cols-2 gap-4 text-xs text-emerald-100/80">
              <div>
                <div className="text-slate-400">Defects caught before escape</div>
                <div className="text-lg font-semibold text-white">${roi.estimated_savings_usd.defects_caught_before_escape.toLocaleString()}</div>
              </div>
              <div>
                <div className="text-slate-400">Downtime avoided</div>
                <div className="text-lg font-semibold text-white">${roi.estimated_savings_usd.downtime_avoided.toLocaleString()}</div>
              </div>
            </div>
          </div>

          <div className="rounded-lg border border-edge bg-panel p-4">
            <div className="mb-2 text-sm font-semibold text-white">What's driving this number</div>
            <div className="grid grid-cols-3 gap-3 text-xs">
              <Stat label="Confirmed defect alerts" value={String(roi.inputs_from_live_twin.confirmed_defect_alerts ?? 0)} />
              <Stat label="Interventions applied" value={String(roi.inputs_from_live_twin.interventions_applied ?? 0)} />
              <Stat
                label="Alert precision"
                value={roi.inputs_from_live_twin.alert_precision !== null ? `${Math.round((roi.inputs_from_live_twin.alert_precision as number) * 100)}%` : "n/a yet"}
              />
            </div>
          </div>

          <div className="rounded-lg border border-amber-500/30 bg-amber-500/5 p-4">
            <div className="mb-2 flex items-center gap-1.5 text-sm font-semibold text-amber-200">
              <Info size={14} /> Assumptions used (edit in <code className="rounded bg-black/30 px-1">app/config.py</code> for a real plant)
            </div>
            <ul className="space-y-1 text-xs text-amber-100/80">
              {Object.entries(roi.assumptions).map(([k, v]) => (
                <li key={k} className="flex justify-between gap-4">
                  <span>{k.replaceAll("_", " ")}</span>
                  <span className="shrink-0 font-medium text-amber-100">{typeof v === "number" ? v.toLocaleString() : v}</span>
                </li>
              ))}
            </ul>
          </div>

          <p className="text-[11px] text-slate-500">
            This estimate scales with a single line. Extending it to N lines / plants is a matter of
            running N twins with plant-specific STATION_DEFINITIONS and sensor-tier assignments (see
            docs/architecture.md, "Scaling across plants") and summing this same calculation —
            the model and formula don't change, only the inputs.
          </p>
        </>
      )}
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-md border border-edge bg-panel2 px-3 py-2">
      <div className="text-lg font-semibold text-white tabular-nums">{value}</div>
      <div className="text-[10px] uppercase tracking-wide text-slate-500">{label}</div>
    </div>
  );
}

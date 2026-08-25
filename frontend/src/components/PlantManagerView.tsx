import { useEffect, useState } from "react";
import { BarChart3, RefreshCw, ShieldCheck } from "lucide-react";
import { api } from "../services/api";
import type { TrendData } from "../types/twin";

export default function PlantManagerView() {
  const [trends, setTrends] = useState<TrendData | null>(null);
  const [loading, setLoading] = useState(false);

  function load() {
    setLoading(true);
    api.trends().then(setTrends).catch(() => {}).finally(() => setLoading(false));
  }

  useEffect(() => {
    load();
    const t = setInterval(load, 10000);
    return () => clearInterval(t);
  }, []);

  return (
    <div className="mx-auto max-w-5xl space-y-4 p-4">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="flex items-center gap-2 text-lg font-semibold text-white">
            <BarChart3 size={18} className="text-sky-400" /> Plant Manager View
          </h2>
          <p className="text-xs text-slate-500">
            Aggregated trends from persisted history, not the live tick-by-tick feed — planning
            signal, not operational signal.
          </p>
        </div>
        <button
          onClick={load}
          className="flex items-center gap-1.5 rounded-md border border-edge bg-panel2 px-3 py-1.5 text-xs text-slate-300 hover:bg-slate-800"
        >
          <RefreshCw size={13} className={loading ? "animate-spin" : ""} /> Refresh
        </button>
      </div>

      {!trends && <p className="text-sm text-slate-500">Loading trend data...</p>}

      {trends && (
        <>
          <div className="grid grid-cols-4 gap-3">
            <Card label="Avg. bottleneck risk" value={fmtPct(trends.avg_bottleneck_probability)} />
            <Card label="Avg. defect risk" value={fmtPct(trends.avg_defect_probability)} />
            <Card label="Throughput / 100 ticks" value={trends.current_throughput_rate.toString()} />
            <Card label="Interventions applied" value={trends.interventions_applied.toString()} />
          </div>

          <div className="rounded-lg border border-edge bg-panel p-4">
            <div className="mb-3 flex items-center gap-2 text-sm font-semibold text-white">
              <ShieldCheck size={15} className="text-emerald-400" /> Validation &amp; Trust
            </div>
            <p className="mb-3 text-xs text-slate-500">
              How often a raised alert turned out to be real vs. noise — the metric that determines
              whether floor operators keep trusting the system.
            </p>
            <div className="grid grid-cols-4 gap-3">
              <Card label="Confirmed" value={trends.alert_trust.confirmed.toString()} accent="text-emerald-400" />
              <Card label="False alarms" value={trends.alert_trust.false_alarm.toString()} accent="text-rose-400" />
              <Card label="Pending review" value={trends.alert_trust.pending.toString()} accent="text-slate-400" />
              <Card
                label="Precision"
                value={trends.alert_trust.precision !== null ? `${Math.round(trends.alert_trust.precision * 100)}%` : "n/a yet"}
                accent="text-sky-400"
              />
            </div>
            <p className="mt-2 text-[10px] text-slate-500">{trends.alert_trust.note}</p>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div className="rounded-lg border border-edge bg-panel p-4">
              <div className="mb-2 text-sm font-semibold text-white">Alerts by severity</div>
              {Object.entries(trends.alerts_by_severity).map(([sev, count]) => (
                <Bar key={sev} label={sev} value={count} max={trends.total_alerts || 1} />
              ))}
            </div>
            <div className="rounded-lg border border-edge bg-panel p-4">
              <div className="mb-2 text-sm font-semibold text-white">Top problem stations</div>
              {trends.top_problem_stations.length === 0 && <p className="text-xs text-slate-500">No recurring problem stations yet.</p>}
              {trends.top_problem_stations.map((s) => (
                <Bar key={s.station} label={s.station} value={s.alert_count} max={trends.top_problem_stations[0]?.alert_count || 1} />
              ))}
            </div>
          </div>

          <div className="rounded-lg border border-edge bg-panel p-4">
            <div className="mb-2 text-sm font-semibold text-white">Interventions by type</div>
            <div className="grid grid-cols-3 gap-2">
              {Object.entries(trends.interventions_by_action).map(([action, count]) => (
                <div key={action} className="rounded-md border border-edge bg-panel2 px-3 py-2 text-xs">
                  <div className="text-slate-400">{action.replaceAll("_", " ")}</div>
                  <div className="text-lg font-semibold text-white">{count}</div>
                </div>
              ))}
              {Object.keys(trends.interventions_by_action).length === 0 && (
                <p className="text-xs text-slate-500">No interventions applied yet.</p>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
}

function Card({ label, value, accent }: { label: string; value: string; accent?: string }) {
  return (
    <div className="rounded-lg border border-edge bg-panel p-3">
      <div className={`text-xl font-semibold tabular-nums ${accent ?? "text-white"}`}>{value}</div>
      <div className="text-[10px] uppercase tracking-wide text-slate-500">{label}</div>
    </div>
  );
}

function Bar({ label, value, max }: { label: string; value: number; max: number }) {
  return (
    <div className="mb-2">
      <div className="flex justify-between text-[11px] text-slate-400"><span>{label}</span><span>{value}</span></div>
      <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
        <div className="h-full bg-sky-500" style={{ width: `${Math.min(100, (value / max) * 100)}%` }} />
      </div>
    </div>
  );
}

function fmtPct(v: number | null) {
  return v === null ? "n/a" : `${Math.round(v * 100)}%`;
}

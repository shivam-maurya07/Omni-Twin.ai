import { useEffect, useState } from "react";
import { CheckCircle2, ShieldAlert, X } from "lucide-react";
import { api } from "../services/api";
import type { Explanation, InterventionCandidate, StationDetail } from "../types/twin";
import TelemetryChart from "../charts/TelemetryChart";
import ShapBarChart from "../charts/ShapBarChart";

type Tab = "overview" | "history" | "why" | "fix";

export default function StationDetailDrawer({ stationId, onClose }: { stationId: string; onClose: () => void }) {
  const [tab, setTab] = useState<Tab>("overview");
  const [detail, setDetail] = useState<StationDetail | null>(null);
  const [explanation, setExplanation] = useState<Explanation | null>(null);
  const [candidates, setCandidates] = useState<InterventionCandidate[] | null>(null);
  const [applying, setApplying] = useState<string | null>(null);
  const [appliedMsg, setAppliedMsg] = useState<string | null>(null);
  const [loadingRec, setLoadingRec] = useState(false);

  useEffect(() => {
    let alive = true;
    const load = () => api.station(stationId).then((d) => alive && setDetail(d)).catch(() => {});
    load();
    const t = setInterval(load, 1500);
    return () => { alive = false; clearInterval(t); };
  }, [stationId]);

  useEffect(() => {
    setExplanation(null);
    setCandidates(null);
    setAppliedMsg(null);
  }, [stationId]);

  function loadExplanation() {
    api.explanation(stationId, "defect").then(setExplanation).catch(() => {});
  }

  function loadRecommendations() {
    setLoadingRec(true);
    api.recommend(stationId).then(setCandidates).catch(() => {}).finally(() => setLoadingRec(false));
  }

  async function apply(action: string) {
    setApplying(action);
    try {
      const idx = parseInt(stationId.replace("S", ""), 10);
      const res = await api.applyIntervention(action, idx);
      setAppliedMsg(`Applied ${action} on ${stationId}. Watch the risk gauges recover over the next few ticks.`);
      void res;
    } catch (e) {
      setAppliedMsg(`Failed to apply intervention: ${(e as Error).message}`);
    } finally {
      setApplying(null);
    }
  }

  if (!detail) return null;

  return (
    <div className="fixed inset-y-0 right-0 z-30 w-[430px] overflow-y-auto border-l border-edge bg-panel shadow-2xl">
      <div className="sticky top-0 z-10 flex items-center justify-between border-b border-edge bg-panel px-4 py-3">
        <div>
          <div className="text-sm font-semibold text-white">{detail.id} — {detail.name}</div>
          <div className="text-[11px] text-slate-500">{detail.type} · status: {detail.status}</div>
        </div>
        <button onClick={onClose} className="rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-white">
          <X size={18} />
        </button>
      </div>

      <div className="flex border-b border-edge px-4">
        {(["overview", "history", "why", "fix"] as Tab[]).map((t) => (
          <button
            key={t}
            onClick={() => { setTab(t); if (t === "why" && !explanation) loadExplanation(); if (t === "fix" && !candidates) loadRecommendations(); }}
            className={`px-3 py-2 text-xs font-medium capitalize ${
              tab === t ? "border-b-2 border-sky-400 text-white" : "text-slate-500 hover:text-slate-300"
            }`}
          >
            {t === "why" ? "Why?" : t === "fix" ? "Fix it" : t}
          </button>
        ))}
      </div>

      <div className="p-4">
        {tab === "overview" && <Overview detail={detail} />}
        {tab === "history" && <History detail={detail} />}
        {tab === "why" && <Why explanation={explanation} onRefresh={loadExplanation} />}
        {tab === "fix" && (
          <Fix
            candidates={candidates}
            loading={loadingRec}
            applying={applying}
            appliedMsg={appliedMsg}
            onApply={apply}
            onRefresh={loadRecommendations}
          />
        )}
      </div>
    </div>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-md border border-edge bg-panel2 px-3 py-2">
      <div className="text-[10px] uppercase tracking-wide text-slate-500">{label}</div>
      <div className="text-sm font-semibold text-white tabular-nums">{value}</div>
    </div>
  );
}

function Overview({ detail }: { detail: StationDetail }) {
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-2">
        <Metric label="Queue" value={`${detail.queue_length} / ${detail.capacity}`} />
        <Metric label="Cycle time" value={`${detail.cycle_time.toFixed(1)}s`} />
        <Metric label="Health" value={`${Math.round(detail.health * 100)}%`} />
        <Metric label="Torque" value={detail.torque.toFixed(1)} />
        <Metric
          label={detail.has_physical_sensor ? "Temperature" : "Temperature (estimated)"}
          value={detail.temperature !== null ? `${detail.temperature.toFixed(1)}°C` : "—"}
        />
        <Metric label="Vibration" value={detail.vibration.toFixed(2)} />
      </div>

      {!detail.has_physical_sensor && (
        <div className="rounded-md border border-indigo-500/30 bg-indigo-500/10 p-3 text-xs text-indigo-200">
          <div className="mb-1 font-semibold">VIRTUAL SENSOR — {detail.id}</div>
          <div>Physical sensor: <span className="font-medium text-indigo-100">Unavailable</span></div>
          <div>Estimated temperature: <span className="font-medium text-indigo-100">{detail.temperature?.toFixed(1)}°C</span></div>
          <div>Confidence: <span className="font-medium text-indigo-100">{detail.estimated_confidence?.toFixed(0)}%</span></div>
          <p className="mt-2 text-[11px] text-indigo-300/80">
            Reconstructed from a physics-informed thermal-balance model driven by neighbouring stations
            and this station's own load — not a measurement.
          </p>
        </div>
      )}

      <div>
        <div className="mb-1 text-[10px] uppercase tracking-wide text-slate-500">Risk</div>
        <RiskRow label="Bottleneck probability" value={detail.bottleneck_probability} />
        <RiskRow label="Defect probability" value={detail.defect_probability} />
        {detail.dominant_defect_class && (
          <div className="mt-1 text-[11px] text-rose-300">Predicted defect: {detail.dominant_defect_class}</div>
        )}
      </div>
    </div>
  );
}

function RiskRow({ label, value }: { label: string; value: number }) {
  return (
    <div className="mb-1.5">
      <div className="flex justify-between text-[11px] text-slate-400"><span>{label}</span><span>{Math.round(value * 100)}%</span></div>
      <div className="h-2 w-full overflow-hidden rounded-full bg-slate-800">
        <div
          className={`h-full ${value > 0.65 ? "bg-rose-500" : value > 0.4 ? "bg-orange-500" : "bg-emerald-500"}`}
          style={{ width: `${Math.min(100, value * 100)}%` }}
        />
      </div>
    </div>
  );
}

function History({ detail }: { detail: StationDetail }) {
  const data = detail.history;
  return (
    <div className="space-y-3">
      <TelemetryChart data={data} dataKey="queue_length" color="#38bdf8" label="Queue length" />
      <TelemetryChart data={data} dataKey="cycle_time" color="#a78bfa" label="Cycle time (s)" />
      <TelemetryChart data={data} dataKey="temperature" color="#fb923c" label="Temperature (°C)" />
      <TelemetryChart data={data} dataKey="torque" color="#22d3ee" label="Torque" />
      <TelemetryChart data={data} dataKey="vibration" color="#f472b6" label="Vibration" />
      <TelemetryChart data={data} dataKey="defect_probability" color="#f43f5e" label="Defect probability" domain={[0, 1]} />
      <TelemetryChart data={data} dataKey="bottleneck_probability" color="#f97316" label="Bottleneck probability" domain={[0, 1]} />
    </div>
  );
}

function Why({ explanation, onRefresh }: { explanation: Explanation | null; onRefresh: () => void }) {
  if (!explanation) {
    return <button onClick={onRefresh} className="rounded-md bg-sky-500 px-3 py-1.5 text-xs font-semibold text-slate-950">Compute explanation</button>;
  }
  return (
    <div className="space-y-3">
      <div className="rounded-md border border-edge bg-panel2 p-3 text-xs text-slate-300">
        <div className="mb-1 font-semibold text-white">WHY IS THIS HAPPENING?</div>
        <div>Current defect probability: <span className="font-semibold text-rose-300">{Math.round(explanation.current_probability * 100)}%</span></div>
        <div className="mt-1 text-[10px] text-slate-500">
          Explanation method: {explanation.method === "shap" ? "SHAP (TreeExplainer)" : "feature-importance fallback"}
        </div>
      </div>
      <ShapBarChart factors={explanation.top_factors} />
      <ol className="space-y-1 text-xs text-slate-300">
        {explanation.top_factors.map((f, i) => (
          <li key={f.feature} className="flex items-center justify-between rounded border border-edge bg-panel2 px-2.5 py-1.5">
            <span>{i + 1}. {f.label}</span>
            <span className={f.direction === "increases_risk" ? "text-rose-300" : "text-emerald-300"}>{f.contribution_pct}%</span>
          </li>
        ))}
      </ol>
      <button onClick={onRefresh} className="text-[11px] text-slate-500 hover:text-slate-300">Recompute →</button>
    </div>
  );
}

function Fix({
  candidates, loading, applying, appliedMsg, onApply, onRefresh,
}: {
  candidates: InterventionCandidate[] | null;
  loading: boolean;
  applying: string | null;
  appliedMsg: string | null;
  onApply: (action: string) => void;
  onRefresh: () => void;
}) {
  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-1.5 text-xs font-semibold text-white">
          <ShieldAlert size={14} className="text-violet-400" /> RECOMMENDED INTERVENTIONS
        </div>
        <button onClick={onRefresh} className="text-[11px] text-slate-500 hover:text-slate-300">Refresh</button>
      </div>

      {loading && <p className="text-xs text-slate-500">Running counterfactual rollouts against the digital twin...</p>}

      {appliedMsg && (
        <div className="flex items-start gap-2 rounded-md border border-emerald-500/30 bg-emerald-500/10 p-2.5 text-xs text-emerald-200">
          <CheckCircle2 size={14} className="mt-0.5 shrink-0" /> {appliedMsg}
        </div>
      )}

      {candidates && candidates.slice(0, 5).map((c, i) => (
        <div key={c.action} className={`rounded-md border p-3 ${i === 0 ? "border-sky-400/50 bg-sky-500/5" : "border-edge bg-panel2"}`}>
          <div className="mb-1 flex items-center justify-between">
            <span className="text-xs font-semibold text-white">{c.action.replaceAll("_", " ")}</span>
            <span className="text-[10px] text-slate-400">confidence {c.confidence}%</span>
          </div>
          <p className="mb-2 text-[11px] text-slate-400">{c.description}</p>
          <div className="mb-2 flex gap-4 text-[10px] text-slate-400">
            <span>bottleneck risk {fmtDelta(c.expected_bottleneck_delta)}</span>
            <span>defect risk {fmtDelta(c.expected_defect_delta)}</span>
          </div>
          <button
            disabled={applying !== null}
            onClick={() => onApply(c.action)}
            className="w-full rounded-md bg-sky-500 py-1.5 text-xs font-semibold text-slate-950 hover:bg-sky-400 disabled:opacity-50"
          >
            {applying === c.action ? "Applying..." : "Apply Intervention"}
          </button>
        </div>
      ))}
    </div>
  );
}

function fmtDelta(v: number) {
  const pct = Math.round(v * 100);
  if (pct > 0) return `↓ ${pct}%`;
  if (pct < 0) return `↑ ${Math.abs(pct)}%`;
  return "≈ no change";
}

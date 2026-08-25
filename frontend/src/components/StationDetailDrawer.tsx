import { useEffect, useState } from "react";
import { CheckCircle2, ClipboardList, Lock, ShieldAlert, Unlock, X } from "lucide-react";
import { api, ApiError } from "../services/api";
import type { Explanation, InterventionCandidate, StationDetail } from "../types/twin";
import TelemetryChart from "../charts/TelemetryChart";
import ShapBarChart from "../charts/ShapBarChart";

type Tab = "overview" | "history" | "why" | "fix";

export default function StationDetailDrawer({
  stationId, onClose, maintenanceWindowOpen,
}: {
  stationId: string;
  onClose: () => void;
  maintenanceWindowOpen: boolean;
}) {
  const [tab, setTab] = useState<Tab>("overview");
  const [detail, setDetail] = useState<StationDetail | null>(null);
  const [explanation, setExplanation] = useState<Explanation | null>(null);
  const [candidates, setCandidates] = useState<InterventionCandidate[] | null>(null);
  const [applying, setApplying] = useState<string | null>(null);
  const [appliedMsg, setAppliedMsg] = useState<{ text: string; ok: boolean } | null>(null);
  const [loadingRec, setLoadingRec] = useState(false);
  const [checkSubmitting, setCheckSubmitting] = useState(false);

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
      await api.applyIntervention(action, idx);
      setAppliedMsg({ text: `Applied ${action.replaceAll("_", " ")} on ${stationId}. Watch the risk gauges recover over the next few ticks.`, ok: true });
    } catch (e) {
      if (e instanceof ApiError && e.status === 409) {
        setAppliedMsg({ text: e.message, ok: false });
      } else {
        setAppliedMsg({ text: `Failed to apply intervention: ${(e as Error).message}`, ok: false });
      }
    } finally {
      setApplying(null);
    }
  }

  async function submitCheck(result: "pass" | "flag") {
    setCheckSubmitting(true);
    try {
      await api.submitManualCheck(stationId, result);
      const fresh = await api.station(stationId);
      setDetail(fresh);
    } catch {
      // best-effort; the periodic poll above will pick up state eventually
    } finally {
      setCheckSubmitting(false);
    }
  }

  if (!detail) return null;

  return (
    <div className="fixed inset-y-0 right-0 z-30 w-[440px] overflow-y-auto border-l border-hairline bg-panel shadow-2xl">
      <div className="sticky top-0 z-10 flex items-center justify-between border-b border-hairline bg-panel px-5 py-3.5">
        <div>
          <div className="font-display text-[14px] font-semibold tracking-tight text-ink">{detail.id} — {detail.name}</div>
          <div className="mt-0.5 font-mono text-[10.5px] text-dim">{detail.type} · status: {detail.status}</div>
        </div>
        <button onClick={onClose} className="rounded-sm p-1.5 text-dim transition hover:bg-raised hover:text-ink">
          <X size={16} />
        </button>
      </div>

      <div className="flex border-b border-hairline px-5">
        {(["overview", "history", "why", "fix"] as Tab[]).map((t) => (
          <button
            key={t}
            onClick={() => { setTab(t); if (t === "why" && !explanation) loadExplanation(); if (t === "fix" && !candidates) loadRecommendations(); }}
            className={`px-3 py-2.5 text-[12px] font-medium capitalize transition-colors ${
              tab === t ? "border-b-2 border-signal text-ink" : "text-dim hover:text-ink"
            }`}
          >
            {t === "why" ? "Why?" : t === "fix" ? "Fix it" : t}
          </button>
        ))}
      </div>

      <div className="p-5">
        {tab === "overview" && <Overview detail={detail} onSubmitCheck={submitCheck} checkSubmitting={checkSubmitting} />}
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
            maintenanceWindowOpen={maintenanceWindowOpen}
          />
        )}
      </div>
    </div>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-sm border border-hairline bg-raised px-3 py-2">
      <div className="font-mono text-[9.5px] uppercase tracking-[0.08em] text-dim">{label}</div>
      <div className="mt-0.5 font-mono text-[14px] font-medium text-ink">{value}</div>
    </div>
  );
}

function Overview({
  detail, onSubmitCheck, checkSubmitting,
}: {
  detail: StationDetail;
  onSubmitCheck: (result: "pass" | "flag") => void;
  checkSubmitting: boolean;
}) {
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-2">
        <Metric label="Queue" value={`${detail.queue_length} / ${detail.capacity}`} />
        <Metric label="Cycle time" value={`${detail.cycle_time.toFixed(1)}s`} />
        <Metric label="Health" value={`${Math.round(detail.health * 100)}%`} />
        <Metric label="Torque" value={detail.torque !== null ? detail.torque.toFixed(1) : "no sensor"} />
        <Metric
          label={detail.sensor_tier === "virtual" ? "Temperature (estimated)" : "Temperature"}
          value={detail.temperature !== null ? `${detail.temperature.toFixed(1)}°C` : "no sensor"}
        />
        <Metric label="Vibration" value={detail.vibration !== null ? detail.vibration.toFixed(2) : "no sensor"} />
      </div>

      {detail.sensor_tier === "virtual" && (
        <div className="rounded-sm border border-signal/25 bg-signal/[0.06] p-3 text-[11.5px] text-ink/90">
          <div className="mb-1.5 font-mono text-[10px] font-semibold uppercase tracking-[0.08em] text-signal">Virtual sensor — {detail.id}</div>
          <div>Physical sensor: <span className="font-medium">Unavailable</span></div>
          <div>Estimated temperature: <span className="font-medium">{detail.temperature?.toFixed(1)}°C</span></div>
          <div>Confidence: <span className="font-medium">{detail.estimated_confidence?.toFixed(0)}%</span></div>
          <p className="mt-2 text-[10.5px] leading-relaxed text-dim">
            Reconstructed from a physics-informed thermal-balance model driven by neighbouring stations
            and this station's own load — not a measurement.
          </p>
        </div>
      )}

      {detail.sensor_tier === "manual" && (
        <div className="rounded-sm border border-amber/25 bg-amber/[0.06] p-3 text-[11.5px] text-ink/90">
          <div className="mb-1.5 flex items-center gap-1.5 font-mono text-[10px] font-semibold uppercase tracking-[0.08em] text-amber">
            <ClipboardList size={12} /> Manual checklist — {detail.id}
          </div>
          <div>Automated sensing: <span className="font-medium">None</span></div>
          <div>
            Last result:{" "}
            <span className={`font-medium ${detail.manual_check_result === "flag" ? "text-crimson" : "text-go"}`}>
              {detail.manual_check_result ?? "not yet checked"}
            </span>
          </div>
          <div>Confidence: <span className="font-medium">{detail.manual_check_confidence?.toFixed(0) ?? "—"}%</span> (decays until the next check)</div>
          <div>Last checked: tick {detail.last_manual_check_tick ?? "—"}</div>
          <p className="mt-2 text-[10.5px] leading-relaxed text-dim">
            This station has no automated sensing at all — an operator logs a checklist result
            periodically. You can log one right now, as an operator would:
          </p>
          <div className="mt-2.5 flex gap-2">
            <button
              disabled={checkSubmitting}
              onClick={() => onSubmitCheck("pass")}
              className="flex-1 rounded-sm border border-go/35 bg-go/10 py-1.5 text-[11px] font-semibold text-go transition hover:bg-go/15 disabled:opacity-50"
            >
              Log: Pass
            </button>
            <button
              disabled={checkSubmitting}
              onClick={() => onSubmitCheck("flag")}
              className="flex-1 rounded-sm border border-crimson/35 bg-crimson/10 py-1.5 text-[11px] font-semibold text-crimson transition hover:bg-crimson/15 disabled:opacity-50"
            >
              Log: Flag defect
            </button>
          </div>
        </div>
      )}

      <div>
        <div className="mb-2 font-mono text-[9.5px] uppercase tracking-[0.08em] text-dim">Risk</div>
        <RiskRow label="Bottleneck probability" value={detail.bottleneck_probability} />
        <RiskRow label="Defect probability" value={detail.defect_probability} />
        {detail.dominant_defect_class && (
          <div className="mt-1.5 text-[11px] text-crimson">Predicted defect: {detail.dominant_defect_class}</div>
        )}
      </div>
    </div>
  );
}

function RiskRow({ label, value }: { label: string; value: number }) {
  return (
    <div className="mb-2">
      <div className="mb-1 flex justify-between text-[11px] text-dim">
        <span>{label}</span>
        <span className="font-mono text-ink">{Math.round(value * 100)}%</span>
      </div>
      <div className="h-1.5 w-full overflow-hidden rounded-full bg-raised">
        <div
          className={`h-full rounded-full transition-all ${value > 0.65 ? "bg-crimson" : value > 0.4 ? "bg-amber" : "bg-go"}`}
          style={{ width: `${Math.min(100, value * 100)}%` }}
        />
      </div>
    </div>
  );
}

function History({ detail }: { detail: StationDetail }) {
  const data = detail.history;
  if (detail.sensor_tier === "manual") {
    return (
      <div className="space-y-3">
        <p className="rounded-sm border border-hairline bg-raised p-3 text-[11.5px] leading-relaxed text-dim">
          No continuous telemetry exists for a manual-checklist station — there's nothing to chart
          between checks. Queue length and cycle time are still physically observable, though:
        </p>
        <TelemetryChart data={data} dataKey="queue_length" color="#2dd4bf" label="Queue length" />
        <TelemetryChart data={data} dataKey="cycle_time" color="#a78bfa" label="Cycle time (s)" />
        <TelemetryChart data={data} dataKey="defect_probability" color="#ef4444" label="Defect probability (from checklist)" domain={[0, 1]} />
      </div>
    );
  }
  return (
    <div className="space-y-3">
      <TelemetryChart data={data} dataKey="queue_length" color="#2dd4bf" label="Queue length" />
      <TelemetryChart data={data} dataKey="cycle_time" color="#a78bfa" label="Cycle time (s)" />
      <TelemetryChart data={data} dataKey="temperature" color="#f5a524" label="Temperature (°C)" />
      <TelemetryChart data={data} dataKey="torque" color="#22d3ee" label="Torque" />
      <TelemetryChart data={data} dataKey="vibration" color="#f472b6" label="Vibration" />
      <TelemetryChart data={data} dataKey="defect_probability" color="#ef4444" label="Defect probability" domain={[0, 1]} />
      <TelemetryChart data={data} dataKey="bottleneck_probability" color="#f97316" label="Bottleneck probability" domain={[0, 1]} />
    </div>
  );
}

function Why({ explanation, onRefresh }: { explanation: Explanation | null; onRefresh: () => void }) {
  if (!explanation) {
    return (
      <button
        onClick={onRefresh}
        className="rounded-sm bg-signal px-3 py-1.5 text-[12px] font-semibold text-[#0a0d12] transition hover:bg-signal/90"
      >
        Compute explanation
      </button>
    );
  }
  return (
    <div className="space-y-3">
      <div className="rounded-sm border border-hairline bg-raised p-3">
        <div className="mb-1.5 font-mono text-[10px] font-semibold uppercase tracking-[0.08em] text-dim">Why is this happening?</div>
        <div className="text-[12px] text-ink">
          Current defect probability: <span className="font-mono font-semibold text-crimson">{Math.round(explanation.current_probability * 100)}%</span>
        </div>
        <div className="mt-1.5 font-mono text-[10px] text-dim">
          Explanation method: {explanation.method === "shap" ? "SHAP (TreeExplainer)" : "feature-importance fallback"}
        </div>
        {explanation.note && <div className="mt-1.5 text-[10px] text-amber">{explanation.note}</div>}
      </div>
      <ShapBarChart factors={explanation.top_factors} />
      <ol className="space-y-1.5 text-[12px] text-ink">
        {explanation.top_factors.map((f, i) => (
          <li key={f.feature} className="flex items-center justify-between rounded-sm border border-hairline bg-raised px-2.5 py-2">
            <span>{i + 1}. {f.label}</span>
            <span className={`font-mono ${f.direction === "increases_risk" ? "text-crimson" : "text-go"}`}>{f.contribution_pct}%</span>
          </li>
        ))}
      </ol>
      <button onClick={onRefresh} className="text-[11px] text-dim transition hover:text-ink">Recompute →</button>
    </div>
  );
}

function Fix({
  candidates, loading, applying, appliedMsg, onApply, onRefresh, maintenanceWindowOpen,
}: {
  candidates: InterventionCandidate[] | null;
  loading: boolean;
  applying: string | null;
  appliedMsg: { text: string; ok: boolean } | null;
  onApply: (action: string) => void;
  onRefresh: () => void;
  maintenanceWindowOpen: boolean;
}) {
  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-1.5 font-mono text-[10.5px] font-semibold uppercase tracking-[0.08em] text-ink">
          <ShieldAlert size={13} className="text-signal" /> Recommended interventions
        </div>
        <button onClick={onRefresh} className="text-[11px] text-dim transition hover:text-ink">Refresh</button>
      </div>

      <div className={`flex items-center gap-1.5 rounded-sm border px-2.5 py-2 text-[10.5px] ${
        maintenanceWindowOpen ? "border-signal/30 bg-signal/10 text-signal" : "border-hairline bg-raised text-dim"
      }`}>
        {maintenanceWindowOpen ? <Unlock size={12} /> : <Lock size={12} />}
        {maintenanceWindowOpen
          ? "Maintenance window OPEN — tooling/buffer changes are allowed right now."
          : "Maintenance window CLOSED — tooling/buffer changes will be blocked (toggle it from the header)."}
      </div>

      {loading && <p className="text-[12px] text-dim">Running counterfactual rollouts against the digital twin…</p>}

      {appliedMsg && (
        <div className={`flex items-start gap-2 rounded-sm border p-2.5 text-[12px] ${
          appliedMsg.ok ? "border-go/30 bg-go/10 text-go" : "border-crimson/30 bg-crimson/10 text-crimson"
        }`}>
          {appliedMsg.ok ? <CheckCircle2 size={14} className="mt-0.5 shrink-0" /> : <Lock size={14} className="mt-0.5 shrink-0" />}
          {appliedMsg.text}
        </div>
      )}

      {candidates && candidates.slice(0, 5).map((c, i) => (
        <div key={c.action} className={`rounded-sm border p-3.5 ${i === 0 ? "border-signal/45 bg-signal/[0.05]" : "border-hairline bg-raised"}`}>
          <div className="mb-1 flex items-center justify-between">
            <span className="font-display text-[12.5px] font-semibold text-ink">{c.action.replaceAll("_", " ")}</span>
            <span className="font-mono text-[10px] text-dim">confidence {c.confidence}%</span>
          </div>
          <p className="mb-2 text-[11.5px] leading-relaxed text-dim">{c.description}</p>
          {c.requires_maintenance_window && (
            <div className="mb-2 flex items-center gap-1 text-[10px] text-amber">
              <Lock size={10} /> Requires an open maintenance window
            </div>
          )}
          <div className="mb-2.5 flex gap-4 font-mono text-[10px] text-dim">
            <span>bottleneck risk {fmtDelta(c.expected_bottleneck_delta)}</span>
            <span>defect risk {fmtDelta(c.expected_defect_delta)}</span>
          </div>
          <button
            disabled={applying !== null}
            onClick={() => onApply(c.action)}
            className="w-full rounded-sm bg-signal py-2 text-[12px] font-semibold text-[#0a0d12] transition hover:bg-signal/90 disabled:opacity-50"
          >
            {applying === c.action ? "Applying…" : "Apply Intervention"}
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

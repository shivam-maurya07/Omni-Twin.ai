import type {
  Alert, AlertTrust, Explanation, InterventionCandidate, InterventionRecord, MaintenanceStatus,
  ManualCheckReading, RoiBreakdown, ScenarioOption, StationDetail, TrendData, TwinSnapshot, Vehicle,
  VirtualSensorReading,
} from "../types/twin";

const BASE = "/api";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function j<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    const text = await res.text().catch(() => res.statusText);
    let message = text;
    try {
      message = JSON.parse(text).detail ?? text;
    } catch {
      // not JSON, use raw text
    }
    throw new ApiError(res.status, message);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => j<{ status: string; tick: number; running: boolean }>("/health"),
  snapshot: () => j<TwinSnapshot>("/twin/snapshot"),

  station: (id: string) => j<StationDetail>(`/stations/${id}`),
  vehicles: () => j<Vehicle[]>("/vehicles"),
  alerts: () => j<Alert[]>("/alerts"),
  alertsTrust: () => j<AlertTrust>("/alerts/trust"),
  interventions: () => j<InterventionRecord[]>("/interventions"),
  recommend: (station: string) => j<InterventionCandidate[]>(`/interventions/recommend/${station}`),
  applyIntervention: (action: string, target_station: number) =>
    j<{ applied: boolean; intervention: InterventionRecord }>("/interventions/apply", {
      method: "POST",
      body: JSON.stringify({ action, target_station }),
    }),

  explanation: (station: string, kind: "defect" | "bottleneck" = "defect") =>
    j<Explanation>(`/explanations/${station}?kind=${kind}`),

  causalGraph: () => j<{ nodes: string[]; edges: { source: string; target: string }[] }>("/causal/graph"),
  whatIf: (question: string, target_station: number, horizon_ticks = 15) =>
    j("/causal/whatif", { method: "POST", body: JSON.stringify({ question, target_station, horizon_ticks }) }),

  scenarios: () => j<ScenarioOption[]>("/simulation/scenarios"),
  setScenario: (scenario: string, target_station?: number) =>
    j("/simulation/scenario", { method: "POST", body: JSON.stringify({ scenario, target_station }) }),
  start: () => j("/simulation/start", { method: "POST" }),
  pause: () => j("/simulation/pause", { method: "POST" }),
  reset: () => j("/simulation/reset", { method: "POST" }),
  setSpeed: (speed: number) => j("/simulation/speed", { method: "POST", body: JSON.stringify({ speed }) }),

  runDemo: () => j<{ started: boolean }>("/demo/run", { method: "POST" }),
  demoStatus: () => j<{ active: boolean; step: number; log: string[] }>("/demo/status"),

  virtualSensors: () => j<VirtualSensorReading[]>("/virtual-sensors"),

  manualChecks: () => j<ManualCheckReading[]>("/manual-checks"),
  submitManualCheck: (station: string, result: "pass" | "flag") =>
    j(`/manual-check/${station}`, { method: "POST", body: JSON.stringify({ result }) }),

  maintenanceStatus: () => j<MaintenanceStatus>("/maintenance/status"),
  openMaintenanceWindow: () => j<{ open: boolean }>("/maintenance/open", { method: "POST" }),
  closeMaintenanceWindow: () => j<{ open: boolean }>("/maintenance/close", { method: "POST" }),

  trends: () => j<TrendData>("/analytics/trends"),
  roi: () => j<RoiBreakdown>("/analytics/roi"),
};

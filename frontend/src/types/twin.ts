export type RiskLevel = "green" | "yellow" | "orange" | "red" | "blue";
export type StationStatus = "idle" | "running" | "blocked" | "maintenance";
export type SensorTier = "full" | "virtual" | "manual";

export interface Station {
  id: string;
  index: number;
  name: string;
  type: string;
  row: number;
  col: number;
  status: StationStatus;
  risk_level: RiskLevel;
  cycle_time: number;
  target_cycle_time: number;
  queue_length: number;
  capacity: number;
  temperature: number | null;
  torque: number | null;
  vibration: number | null;
  health: number;
  defect_probability: number;
  bottleneck_probability: number;
  dominant_defect_class: string | null;
  sensor_tier: SensorTier;
  has_physical_sensor: boolean;
  estimated_confidence: number | null;
  manual_check_result: "pass" | "flag" | null;
  manual_check_confidence: number | null;
  last_manual_check_tick: number | null;
  current_vehicle: string | null;
  incoming_risk: number;
}

export interface StationDetail extends Station {
  history: TelemetryPoint[];
  anomaly_flags: Record<string, number>;
}

export interface TelemetryPoint {
  tick: number;
  temperature: number | null;
  torque: number | null;
  vibration: number | null;
  cycle_time: number;
  queue_length: number;
  health: number;
  defect_probability: number;
  bottleneck_probability: number;
}

export interface Vehicle {
  vehicle_id: string;
  model: string;
  entry_tick: number;
  current_station: number | null;
  completed: boolean;
  exit_tick: number | null;
  defect_risk: number;
  predicted_defect_class: string | null;
  quality_state: "nominal" | "at_risk" | "flagged";
  stations_visited: number;
}

export interface Alert {
  id: number;
  severity: "LOW" | "MEDIUM" | "HIGH";
  title: string;
  station: string | null;
  tick: number;
  message: string;
  resolved: boolean;
  outcome: "confirmed" | "false_alarm" | null;
}

export interface InterventionRecord {
  id: number;
  action: string;
  target: string;
  tick: number;
  description: string;
  before: { bottleneck_probability?: number; defect_probability?: number };
  after: { bottleneck_probability?: number; defect_probability?: number } | null;
}

export interface InterventionCandidate {
  action: string;
  target: string;
  description: string;
  expected_bottleneck_delta: number;
  expected_defect_delta: number;
  confidence: number;
  requires_maintenance_window: boolean;
}

export interface TwinSnapshot {
  tick: number;
  running: boolean;
  active_scenario: string;
  scenario_target: string | null;
  maintenance_window_open: boolean;
  stations: Station[];
  vehicles: Vehicle[];
  vehicle_count: number;
  throughput_completed: number;
  throughput_rate: number;
  alerts: Alert[];
  interventions: InterventionRecord[];
  demo_mode_active: boolean;
  demo_step_index: number;
  demo_log: string[];
}

export interface ExplanationFactor {
  feature: string;
  label: string;
  value: number;
  shap_value: number;
  contribution_pct: number;
  direction: "increases_risk" | "decreases_risk";
}

export interface Explanation {
  method: string;
  top_factors: ExplanationFactor[];
  all_factors: ExplanationFactor[];
  station: string;
  kind: string;
  current_probability: number;
  note?: string;
}

export interface ScenarioOption {
  key: string;
  label: string;
  default_target: number | null;
}

export interface VirtualSensorReading {
  station: string;
  sensor_tier: "virtual";
  estimated_temperature: number | null;
  confidence: number | null;
}

export interface ManualCheckReading {
  station: string;
  sensor_tier: "manual";
  last_result: "pass" | "flag" | null;
  last_check_tick: number | null;
  confidence: number | null;
}

export interface MaintenanceStatus {
  open: boolean;
  gated_actions: string[];
}

export interface AlertTrust {
  confirmed: number;
  false_alarm: number;
  pending: number;
  precision: number | null;
  note: string;
}

export interface TrendData {
  period: string;
  avg_bottleneck_probability: number | null;
  avg_defect_probability: number | null;
  total_alerts: number;
  alerts_by_severity: Record<string, number>;
  top_problem_stations: { station: string; alert_count: number }[];
  interventions_applied: number;
  interventions_by_action: Record<string, number>;
  current_throughput_rate: number;
  alert_trust: AlertTrust;
}

export interface RoiBreakdown {
  assumptions: Record<string, number | string>;
  inputs_from_live_twin: Record<string, number | null>;
  estimated_savings_usd: { defects_caught_before_escape: number; downtime_avoided: number; total: number };
}

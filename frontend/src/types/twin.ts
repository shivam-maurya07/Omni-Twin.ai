export type RiskLevel = "green" | "yellow" | "orange" | "red" | "blue";
export type StationStatus = "idle" | "running" | "blocked" | "maintenance";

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
  torque: number;
  vibration: number;
  health: number;
  defect_probability: number;
  bottleneck_probability: number;
  dominant_defect_class: string | null;
  has_physical_sensor: boolean;
  estimated_confidence: number | null;
  current_vehicle: string | null;
  incoming_risk: number;
}

export interface StationDetail extends Station {
  history: TelemetryPoint[];
  anomaly_flags: Record<string, number>;
}

export interface TelemetryPoint {
  tick: number;
  temperature: number;
  torque: number;
  vibration: number;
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
}

export interface TwinSnapshot {
  tick: number;
  running: boolean;
  active_scenario: string;
  scenario_target: string | null;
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
}

export interface ScenarioOption {
  key: string;
  label: string;
  default_target: number | null;
}

export interface VirtualSensorReading {
  station: string;
  physical_sensor: boolean;
  estimated_temperature: number | null;
  confidence: number | null;
}

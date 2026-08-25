"""
Central configuration for the OmniTwin.ai backend.

Kept as plain constants (not a settings framework) on purpose: this is a
hackathon prototype and every value here is meant to be easy to read and
tweak for a live demo. Thresholds that were previously scattered as inline
literals across app/simulation/engine.py, app/api/routes.py etc. are
centralized here so they can be reviewed, tuned, and validated in one
place -- see docs/architecture.md "Validation and trust" for how these
should be calibrated against real outcomes before being trusted in
production.
"""
import os

# ---------------------------------------------------------------------------
# Simulation topology
# ---------------------------------------------------------------------------
NUM_STATIONS = 30
STATIONS_PER_ROW = 5

STATION_TYPE_CYCLE = [
    "Welding", "Chassis Assembly", "Paint", "Door Fitment", "Engine Assembly",
    "Battery Assembly", "Wheel Assembly", "Inspection", "Final Assembly",
    "Quality Control",
]  # unused by the current line builder; kept only for backward-compat imports

# ---------------------------------------------------------------------------
# The realistic 30-station flow (Press Shop -> Body Shop -> Paint Shop ->
# Final Assembly -> Testing). Each entry is (specific station name, phase).
# To scale to 45-50 stations for a different plant profile, extend this
# list and bump NUM_STATIONS accordingly -- nothing else in the simulation,
# graph, or ML feature code assumes exactly 30 stations. See
# docs/architecture.md "Scaling across plants".
# ---------------------------------------------------------------------------
STATION_DEFINITIONS = [
    # -- Press Shop: S01-S05 --------------------------------------------
    ("Material Intake", "Press Shop"),
    ("Blanking", "Press Shop"),
    ("Stamping", "Press Shop"),
    ("Forming", "Press Shop"),
    ("Panel Inspection", "Press Shop"),
    # -- Body Shop: S06-S11 -----------------------------------------------
    ("Underbody Assembly", "Body Shop"),
    ("Side Frame Assembly", "Body Shop"),
    ("Body Framing", "Body Shop"),
    ("Robotic Welding", "Body Shop"),
    ("Structural Inspection", "Body Shop"),
    ("Body-in-White QC", "Body Shop"),
    # -- Paint Shop: S12-S16 ------------------------------------------------
    ("Surface Preparation", "Paint Shop"),
    ("Primer Application", "Paint Shop"),
    ("Base Coat Painting", "Paint Shop"),
    ("Clear Coat & Curing", "Paint Shop"),
    ("Paint Quality Inspection", "Paint Shop"),
    # -- Final Assembly: S17-S25 ---------------------------------------------
    ("Wiring Harness", "Final Assembly"),
    ("Interior Assembly", "Final Assembly"),
    ("Instrument Panel", "Final Assembly"),
    ("Powertrain Installation", "Final Assembly"),
    ("Battery Integration", "Final Assembly"),
    ("Chassis Assembly", "Final Assembly"),
    ("Wheel Assembly", "Final Assembly"),
    ("Door & Exterior Fitment", "Final Assembly"),
    ("Final Assembly Check", "Final Assembly"),
    # -- Testing & Quality: S26-S30 -------------------------------------------
    ("Electrical System Test", "Testing"),
    ("Functional Testing", "Testing"),
    ("Safety & Quality Inspection", "Testing"),
    ("End-of-Line Testing", "Testing"),
    ("Final Approval / Dispatch", "Testing"),
]
assert len(STATION_DEFINITIONS) == NUM_STATIONS

# ---------------------------------------------------------------------------
# Sensor instrumentation tiers
#
# Real assembly lines mix legacy and modern equipment: a majority of
# stations are well instrumented, a minority rely on a physics-based
# estimate instead of a missing sensor (VIRTUAL tier -- see
# app/virtual_sensors/), and a further minority have no automated sensing
# at all and instead depend on a person logging a periodic checklist
# result (MANUAL tier -- see app/simulation/manual_checklist.py). This
# mirrors the brief's "majority instrumented / meaningful minority manual"
# assumption instead of assuming uniform coverage.
#
# Every station not listed below is FULL tier (continuously instrumented).
# Station ids are 1-indexed (S01..S30).
# ---------------------------------------------------------------------------
VIRTUAL_SENSOR_STATION_IDS = [9, 14, 20]
#   S09 Robotic Welding          -> no sensor on the weld-gun tip itself;
#                                    temperature is reconstructed
#   S14 Base Coat Painting       -> booth/oven temperature reconstructed
#   S20 Powertrain Installation  -> legacy torque rig, no digital feed

MANUAL_CHECKLIST_STATION_IDS = [5, 16, 28]
#   S05 Panel Inspection             -> visual check, not sensored in most plants
#   S16 Paint Quality Inspection     -> visual/manual gloss & defect check
#   S28 Safety & Quality Inspection  -> manual sign-off gate

SENSORLESS_STATION_IDS = VIRTUAL_SENSOR_STATION_IDS  # deprecated alias, kept for older imports

MANUAL_CHECK_INTERVAL_TICKS = 25       # how often an operator logs a checklist result
MANUAL_CHECK_CONFIDENCE_FRESH = 92.0   # confidence immediately after a check
MANUAL_CHECK_CONFIDENCE_FLOOR = 45.0   # confidence decays toward this the longer since the last check

# ---------------------------------------------------------------------------
# Simulation engine timing
# ---------------------------------------------------------------------------
TICK_SECONDS = 0.8              # wall-clock seconds between simulation ticks
BASE_CYCLE_TIME = 42.0          # target seconds per vehicle at a station
VEHICLE_SPAWN_EVERY_N_TICKS = 10
MAX_QUEUE_CAPACITY = 6

# rolling in-memory history kept per station for charting
TELEMETRY_HISTORY_LEN = 180

# how often (in ticks) a full snapshot is persisted to SQLite for audit/history
DB_SNAPSHOT_EVERY_N_TICKS = 15

# ---------------------------------------------------------------------------
# Propagation / risk model
# ---------------------------------------------------------------------------
PROPAGATION_DECAY = 0.82        # signal attenuation per hop
PROPAGATION_HOP_DELAY_TICKS = 3 # ticks it takes a risk signal to cross one edge
PROPAGATION_LOOKAHEAD_TICKS = 12  # how far the twin "sees" into the pending queue

BOTTLENECK_QUEUE_THRESHOLD = 4  # queue length considered "bottlenecked"
BOTTLENECK_LABEL_HORIZON = 10   # ticks ahead used to build training labels

# ---------------------------------------------------------------------------
# Risk-level thresholds (UI color-coding) and alert thresholds.
#
# Previously scattered as inline literals in app/simulation/engine.py --
# centralizing them is itself one of the fixes made in this pass, so the
# same number isn't silently duplicated (and able to drift) in multiple
# places.
# ---------------------------------------------------------------------------
RISK_RED_THRESHOLD = 0.70
RISK_ORANGE_THRESHOLD = 0.45
RISK_YELLOW_THRESHOLD = 0.22
INCOMING_RISK_YELLOW_THRESHOLD = 0.25

ALERT_DEFECT_THRESHOLD = 0.65
ALERT_BOTTLENECK_THRESHOLD = 0.65
ALERT_INCOMING_RISK_THRESHOLD = 0.35
ALERT_AGV_DELAY_THRESHOLD = 10.0
ALERT_VIRTUAL_SENSOR_CONFIDENCE_FLOOR = 78.0
ALERT_MANUAL_CHECK_CONFIDENCE_FLOOR = 60.0
ALERT_COOLDOWN_TICKS = 25
ALERT_COOLDOWN_TICKS_LOW_PRIORITY = 20

DEFECT_CLASS_DISPLAY_THRESHOLD = 0.4  # min defect_probability before showing a predicted class

# ---------------------------------------------------------------------------
# Alert outcome evaluation (validation / trust)
#
# Addresses "too many false alarms erode trust": every alert is re-checked
# ALERT_EVAL_HORIZON_TICKS after it fires and scored CONFIRMED (risk stayed
# elevated, or an operator applied an intervention in response) or
# FALSE_ALARM (risk subsided on its own with no corrective action). The
# aggregate precision is surfaced to the Plant Manager / Leadership views --
# see GET /api/alerts/trust.
# ---------------------------------------------------------------------------
ALERT_EVAL_HORIZON_TICKS = 20
ALERT_CONFIRMED_RISK_FLOOR = 0.5

# ---------------------------------------------------------------------------
# Maintenance windows
#
# In a real plant, changes to PLCs/line-control logic or physical tooling
# are only made during scheduled, infrequent maintenance windows -- not
# casually mid-shift, because stopping a live line has a real cost. We
# model this as a togglable flag (TwinState.maintenance_window_open) and
# gate the subset of interventions that represent a physical/control-logic
# change behind it. Interventions that are purely operational (reroute an
# AGV, temporarily slow a station, send someone to look, briefly pause)
# remain available anytime, matching how plants actually operate day to
# day.
# ---------------------------------------------------------------------------
MAINTENANCE_WINDOW_REQUIRED_ACTIONS = {"REPLACE_TOOL", "INCREASE_BUFFER", "REDUCE_BUFFER"}

# ---------------------------------------------------------------------------
# ROI / leadership-view assumptions
#
# Illustrative, clearly-labeled assumptions -- NOT fitted to any real
# company's numbers. Swap these for a real plant's actuals before using the
# ROI view for anything but a demo. Always exposed alongside the
# calculation itself via GET /api/analytics/roi so the formula and inputs
# are auditable, never a hidden "AI-generated" number.
# ---------------------------------------------------------------------------
ASSUMED_COST_PER_ESCAPED_DEFECT_USD = 850.0   # rework/warranty/recall-risk cost if a defect reaches the customer
ASSUMED_COST_PER_DOWNTIME_HOUR_USD = 4000.0   # fully-loaded cost of a stopped line, per hour
ASSUMED_SECONDS_PER_TICK = BASE_CYCLE_TIME    # how much real plant time one simulated tick represents

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO_ROOT = os.path.dirname(BACKEND_DIR)
DATA_DIR = os.path.join(REPO_ROOT, "data")
GENERATED_DATA_DIR = os.path.join(DATA_DIR, "generated")
MODELS_DIR = os.path.join(BACKEND_DIR, "models_store")
DB_PATH = os.path.join(BACKEND_DIR, "omnitwin.db")

os.makedirs(GENERATED_DATA_DIR, exist_ok=True)
os.makedirs(MODELS_DIR, exist_ok=True)

RANDOM_SEED = 42

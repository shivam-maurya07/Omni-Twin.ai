"""
Central configuration for the OmniTwin.ai backend.

Kept as plain constants (not a settings framework) on purpose: this is a
hackathon prototype and every value here is meant to be easy to read and
tweak for a live demo.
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
]

# ---------------------------------------------------------------------------
# The realistic 30-station flow.
#
# Each entry is (specific station name, phase). This replaces cycling
# `STATION_TYPE_CYCLE` every 10 stations (which made S11-S20 and S21-S30
# visually and functionally identical to S01-S10 -- the "repetition" a real
# car line does not have). `STATION_TYPE_CYCLE` above is kept only for
# backward-compatible imports; the line is now built from STATION_DEFINITIONS.
#
# Phase boundaries and the S09 (welding) / S14 (paint) virtual-sensor
# placements follow the automotive press shop -> body shop -> paint shop ->
# final assembly -> testing flow.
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

# Stations that do NOT have a physical sensor installed. Their telemetry is
# reconstructed by the physics-informed virtual sensor module instead of
# being read "directly" from the simulator. Station ids are 1-indexed
# (S01..S30).
#   S09 Robotic Welding      -> "virtual sensor detects abnormal welding
#                                temperature" (no physical sensor on the weld
#                                gun tip)
#   S14 Base Coat Painting   -> booth/oven temperature reconstructed from
#                                neighbouring stations rather than measured
SENSORLESS_STATION_IDS = [9, 14]

# ---------------------------------------------------------------------------
# Simulation engine timing
# ---------------------------------------------------------------------------
TICK_SECONDS = 0.8              # wall-clock seconds between simulation ticks
BASE_CYCLE_TIME = 42.0          # target seconds per vehicle at a station
VEHICLE_SPAWN_EVERY_N_TICKS = 6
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

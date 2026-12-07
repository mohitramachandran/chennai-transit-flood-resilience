"""All assumptions for the Chennai transit flood-resilience case study, in one place."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
GTFS_DIR = ROOT / "data" / "raw" / "gtfs" / "feed"
FLOOD_DIR = ROOT / "data" / "raw" / "flood"
PROCESSED = ROOT / "data" / "processed"
OUTPUTS = ROOT / "outputs"

# Metric CRS for distances (UTM zone 44N covers Chennai)
CRS_METRIC = "EPSG:32644"
CRS_WGS84 = "EPSG:4326"

# Network building
WALK_LINK_M = 400          # max walking distance for metro <-> suburban interchanges
WALK_SPEED_M_PER_MIN = 75  # ~4.5 km/h
WALK_PENALTY_MIN = 5       # extra time per interchange (stairs, ticketing)

# Exposure: recorded inundation points (GCC, depth in inches)
POINT_BUFFER_M = 300       # a stop is exposed if an inundation point lies within this distance
SEVERE_DEPTH_IN = 12       # >= 12 inches (~30 cm) treated as severe

# Exposure: modelled flood hazard maps (CFLOWS, by return period in years)
HAZARD_RETURN_PERIODS = [5, 25, 100]
HAZARD_BUFFER_M = 100      # station counted as in a hazard zone if within this distance of the polygon
HAZARD_FILES = {T: FLOOD_DIR / f"chennai_cflows_{T}_yr_rp.kml" for T in HAZARD_RETURN_PERIODS}
POINTS_FILE = FLOOD_DIR / "chennai_flood_inundation_inches.kml"

# Simulation (used from script 04 on)
N_EVENTS = 1000                 # simulated years
CLIMATE_UPLIFT = [0.0, 0.10, 0.25]
RANDOM_SEED = 42
K_PROTECT = 5
# Yearly flood chance for stations with recorded flooding but no modelled hazard zone (e.g. Mambalam)
P_RECORDED_SEVERE = 1 / 5      # recorded flooding >= 12 in nearby: treat like the 5-year zone
P_RECORDED_OTHER = 1 / 25      # recorded flooding < 12 in nearby: treat like the 25-year zone
LOCAL_CLOSURE_PROB = 0.8       # in a flood year, a station in a flooded zone actually closes with this chance
TIPPING_UPLIFT = [1.0, 1.25, 1.5, 1.75, 2.0, 3.0]   # flood chances multiplied by these factors
# Tipping point limit = today's expected yearly loss without protection (the status quo)

for d in (PROCESSED, OUTPUTS):
    d.mkdir(parents=True, exist_ok=True)

"""Step 1: check the community Chennai GTFS feed and write a data-quality report."""
import pandas as pd

import config as C

g = C.GTFS_DIR
routes = pd.read_csv(g / "routes.txt", dtype=str)
trips = pd.read_csv(g / "trips.txt", dtype=str)
stops = pd.read_csv(g / "stops.txt", dtype=str)
cal = pd.read_csv(g / "calendar.txt", dtype=str)
st = pd.read_csv(g / "stop_times.txt", dtype=str, usecols=["trip_id", "stop_id"])

op = lambda s: s.str.split("-").str[0]
routes["operator"] = op(routes.route_id)
trips["operator"] = op(trips.route_id)
stops["operator"] = op(stops.stop_id)

lines = ["# GTFS data-quality report", ""]
lines += ["## Coverage by operator", "", "| Operator | Route variants | Trips | Stops |", "|---|---|---|---|"]
names = {"MTC": "MTC buses", "SRR": "Southern Railway suburban/MRTS", "CMRL": "Chennai Metro"}
for o, name in names.items():
    lines.append(f"| {name} | {(routes.operator == o).sum():,} | {(trips.operator == o).sum():,} | {(stops.operator == o).sum():,} |")

issues = []
missing_agency = routes.agency_id.isna().sum()
if missing_agency:
    issues.append(f"{missing_agency} routes have no agency_id (all CMRL metro routes).")
bad_route = ~trips.route_id.isin(routes.route_id)
if bad_route.any():
    issues.append(f"{bad_route.sum()} trips point to a route that does not exist.")
bad_stop = ~st.stop_id.isin(stops.stop_id)
if bad_stop.any():
    issues.append(f"{bad_stop.sum():,} stop_times rows point to a stop that does not exist.")
used = set(trips.service_id)
for _, row in cal.iterrows():
    sid = row.service_id
    if sid not in used:
        issues.append(f"service_id `{sid.strip()}` has no trips (junk or test entry).")
    if row.end_date < "20261126":
        issues.append(f"service_id `{sid}` expired on {row.end_date} (metro timetable is from 2021).")
no_trip_stops = ~stops.stop_id.isin(st.stop_id) & stops.location_type.isna()
issues.append(f"{no_trip_stops.sum():,} boarding stops are never served by any trip.")

lines += ["", "## Issues found", ""] + [f"- {i}" for i in issues]
(C.OUTPUTS / "gtfs_quality_report.md").write_text("\n".join(lines) + "\n")
print("\n".join(lines))

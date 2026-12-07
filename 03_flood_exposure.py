"""Step 3: flood exposure of rail stations, bus stops and bus routes.

Two evidence sources:
  A. Recorded inundation points (GCC, depth in inches): what has flooded.
  B. Modelled hazard maps for 5/25/100-year return periods (CFLOWS): how often it may flood.
Stations outside the hazard-map extent are marked 'outside coverage', never 'safe'.
"""
import geopandas as gpd
import pandas as pd
from shapely.geometry import box

import config as C
from kml import read_kml

RANK = {"LOW": 1, "MODERATE": 2, "HIGH": 3}
NAME = {0: "none", 1: "low", 2: "moderate", 3: "high"}

# ---------- flood data ----------
pts = read_kml(C.POINTS_FILE).to_crs(C.CRS_METRIC)
pts["depth_in"] = pts.DEPTH.astype(float)
pts["severe"] = pts.depth_in >= C.SEVERE_DEPTH_IN

hazard = {}
for T, f in C.HAZARD_FILES.items():
    h = read_kml(f).to_crs(C.CRS_METRIC)
    h["rank"] = h.CATEGORY.map(RANK)
    hazard[T] = h
# Area the hazard maps actually model: convex hull of all hazard polygons (any category, any return period).
# Conservative stand-in for the GCC boundary; stations outside it are 'outside coverage', not 'safe'.
extent = pd.concat([h.geometry for h in hazard.values()]).union_all().convex_hull.buffer(-500)


def point_exposure(g):
    """Nearest-point stats within POINT_BUFFER_M."""
    j = gpd.sjoin_nearest(g[["geometry"]], pts[["geometry", "depth_in", "severe"]],
                          max_distance=C.POINT_BUFFER_M, distance_col="dist_m", how="left")
    agg = j.groupby(level=0).agg(n_points=("depth_in", "count"), max_depth_in=("depth_in", "max"),
                                 nearest_m=("dist_m", "min"))
    # count all points in buffer (sjoin_nearest only returns ties)
    buf = g[["geometry"]].copy()
    buf["geometry"] = buf.buffer(C.POINT_BUFFER_M)
    w = gpd.sjoin(buf, pts[["geometry", "depth_in", "severe"]], predicate="contains", how="left")
    agg2 = w.groupby(level=0).agg(n_points=("depth_in", "count"), max_depth_in=("depth_in", "max"),
                                  n_severe=("severe", "sum"))
    out = agg2.join(agg[["nearest_m"]])
    out["n_severe"] = out.n_severe.astype(int)
    return out


def hazard_exposure(g):
    out = pd.DataFrame(index=g.index)
    for T, h in hazard.items():
        j = gpd.sjoin(g[["geometry"]].assign(geometry=g.buffer(C.HAZARD_BUFFER_M)),
                      h[["geometry", "rank"]], predicate="intersects", how="left")
        out[f"hazard_{T}yr"] = j.groupby(level=0)["rank"].max().fillna(0).astype(int)
    out["in_coverage"] = g.within(extent)
    # smallest return period with moderate-or-high hazard -> annual chance 1/T
    def first_T(r):
        for T in C.HAZARD_RETURN_PERIODS:
            if r[f"hazard_{T}yr"] >= 2:
                return T
        return None
    out["return_period_yr"] = out.apply(first_T, axis=1)
    out["annual_chance"] = 1 / out.return_period_yr
    return out


# ---------- rail stations ----------
st = gpd.read_file(C.PROCESSED / "rail_stations.geojson").to_crs(C.CRS_METRIC)
st = st.join(point_exposure(st)).join(hazard_exposure(st))


def label(r):
    if r.n_severe > 0 or (r.return_period_yr == 5):
        return "high"
    if r.n_points > 0 or pd.notna(r.return_period_yr):
        return "moderate"
    if not r.in_coverage:
        return "outside coverage"
    return "low"


st["exposure"] = st.apply(label, axis=1)
cols = ["stop_id", "stop_name", "mode", "betweenness", "n_points", "n_severe", "max_depth_in", "nearest_m",
        "hazard_5yr", "hazard_25yr", "hazard_100yr", "return_period_yr", "annual_chance", "in_coverage", "exposure"]
st_out = st[cols].copy()
st_out["stop_name"] = st_out.stop_name.str.title().str.strip()
for T in C.HAZARD_RETURN_PERIODS:
    st_out[f"hazard_{T}yr"] = st_out[f"hazard_{T}yr"].map(NAME)
st_out.sort_values(["exposure", "betweenness"], ascending=[True, False]).to_csv(C.OUTPUTS / "station_exposure.csv", index=False)
st.to_crs(C.CRS_WGS84).to_file(C.PROCESSED / "station_exposure.geojson", driver="GeoJSON")

# ---------- bus stops and routes ----------
g = C.GTFS_DIR
stops = pd.read_csv(g / "stops.txt", dtype=str)
bus = stops[stops.stop_id.str.startswith("MTC")].copy()
bus = gpd.GeoDataFrame(bus, geometry=gpd.points_from_xy(bus.stop_lon.astype(float), bus.stop_lat.astype(float)),
                       crs=C.CRS_WGS84).to_crs(C.CRS_METRIC).reset_index(drop=True)
bus = bus.join(point_exposure(bus)).join(hazard_exposure(bus)[["hazard_5yr", "in_coverage", "return_period_yr"]])
bus["exp_points"] = bus.n_points > 0
bus["exp_5yr"] = bus.hazard_5yr >= 2

trips = pd.read_csv(g / "trips.txt", dtype=str, usecols=["trip_id", "route_id"])
trips = trips[trips.route_id.str.startswith("MTC")]
stt = pd.read_csv(g / "stop_times.txt", dtype=str, usecols=["trip_id", "stop_id"])
stt = stt[stt.stop_id.str.startswith("MTC")].merge(trips, on="trip_id")
rs = stt[["route_id", "stop_id"]].drop_duplicates()
rs = rs.merge(bus[["stop_id", "exp_points", "exp_5yr", "in_coverage"]], on="stop_id")
routes_exp = rs.groupby("route_id").agg(n_stops=("stop_id", "count"), stops_points=("exp_points", "sum"),
                                        stops_5yr=("exp_5yr", "sum"), any_in_coverage=("in_coverage", "any"))
routes_exp["exposed_points"] = routes_exp.stops_points > 0
routes_exp["exposed_5yr"] = routes_exp.stops_5yr > 0
rnames = pd.read_csv(g / "routes.txt", dtype=str).set_index("route_id")[["route_short_name", "route_long_name"]]
routes_exp.join(rnames).sort_values("stops_points", ascending=False).to_csv(C.OUTPUTS / "bus_route_exposure.csv")

served = bus.stop_id.isin(rs.stop_id)
bus_s = bus[served]
cov_r = routes_exp[routes_exp.any_in_coverage]

# ---------- summary ----------
L = []
L.append("# Flood exposure summary\n")
L.append(f"Inundation points: {len(pts)} ({pts.severe.sum()} severe, >= {C.SEVERE_DEPTH_IN} in). "
         f"Hazard maps: {', '.join(str(t) for t in C.HAZARD_RETURN_PERIODS)}-year return periods.\n")
L.append("## Rail stations\n")
L.append("| Exposure | Stations |\n|---|---|")
for k in ["high", "moderate", "low", "outside coverage"]:
    L.append(f"| {k} | {(st.exposure == k).sum()} |")
L.append(f"\nNear a recorded inundation point (<= {C.POINT_BUFFER_M} m): {(st.n_points > 0).sum()} of {len(st)}.")
for T in C.HAZARD_RETURN_PERIODS:
    L.append(f"In a moderate/high hazard zone at {T}-year flood: {(st[f'hazard_{T}yr'] >= 2).sum()}.")
L.append("\n### Exposed stations that matter most to the network (highest betweenness)\n")
L.append("| Station | Mode | Exposure | Points within 300 m | Max depth (in) | First flooded at |\n|---|---|---|---|---|---|")
top = st[st.exposure.isin(["high", "moderate"])].sort_values("betweenness", ascending=False).head(12)
for _, r in top.iterrows():
    rp = f"{int(r.return_period_yr)}-yr" if pd.notna(r.return_period_yr) else "-"
    md = f"{r.max_depth_in:g}" if pd.notna(r.max_depth_in) else "-"
    L.append(f"| {r.stop_name.title().strip()} | {r['mode']} | {r.exposure} | {r.n_points} | {md} | {rp} |")
L.append("\n## Bus network\n")
L.append(f"Served bus stops: {len(bus_s):,}; within {C.POINT_BUFFER_M} m of an inundation point: "
         f"{bus_s.exp_points.sum():,} ({bus_s.exp_points.mean()*100:.1f}%); in a moderate/high 5-year hazard zone: "
         f"{bus_s.exp_5yr.sum():,} ({bus_s.exp_5yr.mean()*100:.1f}%).")
L.append(f"Route variants: {len(routes_exp):,}; pass at least one stop near an inundation point: "
         f"{routes_exp.exposed_points.sum():,} ({routes_exp.exposed_points.mean()*100:.1f}%); "
         f"pass a 5-year moderate/high hazard stop: {routes_exp.exposed_5yr.sum():,} ({routes_exp.exposed_5yr.mean()*100:.1f}%).")
L.append(f"Among the {len(cov_r):,} route variants that enter the hazard-map area: "
         f"{cov_r.exposed_5yr.mean()*100:.1f}% pass a 5-year moderate/high hazard stop.")
(C.OUTPUTS / "exposure_summary.md").write_text("\n".join(L) + "\n")
print("\n".join(L))

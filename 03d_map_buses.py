"""Map: bus stops near recorded flood points, sized by how many route variants serve them.

Shows why few flooded stops (4%) touch about half of all bus route variants: some exposed stops are hubs.
"""
import geopandas as gpd
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

import config as C
from kml import read_kml

g = C.GTFS_DIR
stops = pd.read_csv(g / "stops.txt", dtype=str)
bus = stops[stops.stop_id.str.startswith("MTC")].copy()
bus = gpd.GeoDataFrame(bus, geometry=gpd.points_from_xy(bus.stop_lon.astype(float), bus.stop_lat.astype(float)),
                       crs=C.CRS_WGS84).to_crs(C.CRS_METRIC)

# Route variants per stop
trips = pd.read_csv(g / "trips.txt", dtype=str, usecols=["trip_id", "route_id"])
stt = pd.read_csv(g / "stop_times.txt", dtype=str, usecols=["trip_id", "stop_id"])
stt = stt[stt.stop_id.str.startswith("MTC")].merge(trips, on="trip_id")
routes_per_stop = stt[["route_id", "stop_id"]].drop_duplicates().groupby("stop_id").size()
bus["n_routes"] = bus.stop_id.map(routes_per_stop).fillna(0).astype(int)
bus = bus[bus.n_routes > 0]

# Exposed = a recorded flood point within POINT_BUFFER_M
pts = read_kml(C.POINTS_FILE).to_crs(C.CRS_METRIC)
near = gpd.sjoin(bus[["geometry"]].assign(geometry=bus.buffer(C.POINT_BUFFER_M)), pts[["geometry"]],
                 predicate="intersects", how="inner").index.unique()
bus["exposed"] = bus.index.isin(near)

haz5 = read_kml(C.HAZARD_FILES[5])
haz5 = haz5[haz5.CATEGORY.isin(["MODERATE", "HIGH"])]

b = bus.to_crs(C.CRS_WGS84)
p = pts.to_crs(C.CRS_WGS84)
fig, ax = plt.subplots(figsize=(9, 11))
haz5.plot(ax=ax, color="#cfe2f3", edgecolor="none", zorder=1)
safe, exp = b[~b.exposed], b[b.exposed]
ax.scatter(safe.geometry.x, safe.geometry.y, s=2, color="#9a9a9a", alpha=0.5, zorder=2, linewidths=0)
p.plot(ax=ax, marker="x", color="#333", markersize=8, linewidth=0.7, zorder=3)
ax.scatter(exp.geometry.x, exp.geometry.y, s=4 + exp.n_routes * 0.6, color="#c0392b", alpha=0.8,
           edgecolor="white", linewidth=0.4, zorder=4)

# Label the five exposed stops served by the most route variants
NAMES = {"Thiyagarayanagar Terminus": "T. Nagar Terminus"}
OFFSET = {"T. Nagar Terminus": (55, 35), "Ashok Pillar": (-115, 25), "Guindy Railway Station": (60, 20),
          "Maduvankarai": (-120, -15), "Perungudi": (15, 10)}
for _, r in exp.sort_values("n_routes", ascending=False).drop_duplicates("stop_name").head(5).iterrows():
    name = NAMES.get(r.stop_name.strip(), r.stop_name.strip())
    ax.annotate(f"{name} ({r.n_routes})", (r.geometry.x, r.geometry.y), xytext=OFFSET.get(name, (10, 6)),
                textcoords="offset points", fontsize=7.5, fontweight="bold", zorder=5,
                bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="#999", lw=0.5, alpha=0.95),
                arrowprops=dict(arrowstyle="-", color="#555", lw=0.6))

ax.set_xlim(80.12, 80.33)
ax.set_ylim(12.88, 13.24)
ax.set_aspect(1 / 0.974)
ax.set_axis_off()
share_stops = exp.shape[0] / b.shape[0] * 100
ax.set_title(f"Only {share_stops:.1f}% of bus stops sit near a recorded flood point,\n"
             "but some are hubs served by dozens of route variants", fontsize=11, loc="left")
legend = [Line2D([], [], marker="o", ls="", markersize=7, markerfacecolor="#c0392b", markeredgecolor="white",
                 label="Bus stop within 300 m of a flood point (size = route variants)"),
          Line2D([], [], marker="o", ls="", markersize=3, markerfacecolor="#9a9a9a", markeredgecolor="none",
                 label="Other bus stop"),
          Line2D([], [], marker="x", ls="", color="#333", label="Recorded flood point"),
          Patch(color="#cfe2f3", label="Floods in a 5-year event")]
ax.legend(handles=legend, loc="lower right", fontsize=7.5, framealpha=0.95)
ax.text(0, -0.03, "Number in brackets = route variants serving the stop. Data: MTC via ChennaiGTFS; "
        "Greater Chennai Corporation via OpenCity.", transform=ax.transAxes, fontsize=7, color="#555", va="top")
fig.tight_layout()
fig.savefig(C.OUTPUTS / "fig_bus_exposure_map.png", dpi=200, bbox_inches="tight")

top = exp.sort_values("n_routes", ascending=False).drop_duplicates("stop_name").head(10)
top[["stop_name", "n_routes"]].to_csv(C.OUTPUTS / "top_exposed_bus_stops.csv", index=False)
print(f"{len(exp)} exposed stops of {len(b)} served ({share_stops:.1f}%)")
print("Exposed stops served by the most route variants:")
print(top[["stop_name", "n_routes"]].to_string(index=False))

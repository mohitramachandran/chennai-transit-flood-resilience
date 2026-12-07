"""Map: flood hazard zones, recorded flood points and rail stations by exposure (sized by importance)."""
import pickle

import geopandas as gpd
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

import config as C
from kml import read_kml

haz = {T: read_kml(f) for T, f in C.HAZARD_FILES.items()}
pts = read_kml(C.POINTS_FILE)
st = gpd.read_file(C.PROCESSED / "station_exposure.geojson")
G = pickle.load(open(C.PROCESSED / "rail_graph.pkl", "rb"))

SHORT = {"PURATCHI THALAIVAR DR.M.G.RAMACHANDRAN CENTRAL METRO": "Central Metro"}
ZONE = {100: "#d6e6f4", 25: "#8fbfe0", 5: "#2f7fc1"}
STATION = {"high": "#c0392b", "moderate": "#e67e22", "low": "#27ae60", "outside coverage": "#b0b0b0"}

fig, ax = plt.subplots(figsize=(9, 11))

# 1. Flood hazard zones, biggest (rarest) flood first so the frequent ones sit on top
for T in (100, 25, 5):
    h = haz[T][haz[T].CATEGORY.isin(["MODERATE", "HIGH"])]
    h.plot(ax=ax, color=ZONE[T], edgecolor="none", zorder=1)

# 2. Rail links and walking interchanges
for u, v, k in G.edges(data="kind"):
    a, b = G.nodes[u], G.nodes[v]
    ax.plot([a["lon"], b["lon"]], [a["lat"], b["lat"]], color="#444" if k == "rail" else "#888",
            lw=1.3 if k == "rail" else 1.0, ls="-" if k == "rail" else ":", zorder=2)

# 3. Recorded flood points
pts.plot(ax=ax, marker="x", color="#333", markersize=9, linewidth=0.8, zorder=3)

# 4. Stations: colour = exposure, size = how many shortest trips pass through
for k, c in STATION.items():
    s = st[st.exposure == k]
    ax.scatter(s.geometry.x, s.geometry.y, s=15 + 220 * s.betweenness, color=c,
               edgecolor="white", linewidth=0.7, zorder=4)

# 5. Label the most important high-exposure stations
# Label offsets in points, set by hand so the crowded centre stays readable
OFFSET = {"Chennai Park": (45, 35), "Central Metro": (55, 8), "Chennai Egmore": (-95, 25),
          "Chintadaripet": (45, -25), "Mambalam": (40, 5), "Vyasarpadi Jeeva": (30, 22)}
top = st[st.exposure == "high"].sort_values("betweenness", ascending=False).head(6)
for _, r in top.iterrows():
    name = SHORT.get(r.stop_name.strip(), r.stop_name.strip().title())
    ax.annotate(name, (r.geometry.x, r.geometry.y), xytext=OFFSET.get(name, (8, 6)), textcoords="offset points",
                fontsize=8, fontweight="bold", color="#222", zorder=6,
                bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="#999", lw=0.5, alpha=0.95),
                arrowprops=dict(arrowstyle="-", color="#555", lw=0.7))

# Zoom to the area the flood maps cover
ax.set_xlim(80.12, 80.33)
ax.set_ylim(12.88, 13.24)
ax.set_aspect(1 / 0.974)  # correct for latitude ~13 deg
ax.set_axis_off()

legend = [Patch(color=ZONE[5], label="Floods in a 5-year event"),
          Patch(color=ZONE[25], label="Floods in a 25-year event"),
          Patch(color=ZONE[100], label="Floods in a 100-year event"),
          Line2D([], [], marker="x", ls="", color="#333", label="Recorded flood point"),
          Line2D([], [], color="#444", lw=1.3, label="Rail line"),
          Line2D([], [], color="#888", lw=1.0, ls=":", label="Walking interchange")]
legend += [Line2D([], [], marker="o", ls="", markersize=7, markerfacecolor=c, markeredgecolor="white",
                  label=f"Station: {k}") for k, c in STATION.items()]
ax.legend(handles=legend, loc="lower right", fontsize=7.5, frameon=True, framealpha=0.95)

ax.set_title("Chennai Park, Egmore and Central Metro: central stations that flood in a 5-year event",
             fontsize=11, loc="left")
ax.text(0, -0.03, "Station size = share of shortest rail trips passing through it. Zones show moderate/high hazard.\n"
        "Data: Greater Chennai Corporation via OpenCity (flood points, CFLOWS hazard maps); ChennaiGTFS.",
        transform=ax.transAxes, fontsize=7, color="#555", va="top")
fig.tight_layout()
fig.savefig(C.OUTPUTS / "fig_station_exposure_map.png", dpi=200, bbox_inches="tight")
print("saved outputs/fig_station_exposure_map.png")

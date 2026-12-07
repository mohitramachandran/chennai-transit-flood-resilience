"""Export map-ready files for QGIS: rail links (lines) and stations with exposure (points)."""
import pickle

import geopandas as gpd
from shapely.geometry import LineString

import config as C

G = pickle.load(open(C.PROCESSED / "rail_graph.pkl", "rb"))
rows = []
for u, v, d in G.edges(data=True):
    a, b = G.nodes[u], G.nodes[v]
    rows.append({"from": a["name"], "to": b["name"], "kind": d["kind"], "minutes": round(d["weight"], 1),
                 "geometry": LineString([(a["lon"], a["lat"]), (b["lon"], b["lat"])])})
gpd.GeoDataFrame(rows, crs=C.CRS_WGS84).to_file(C.OUTPUTS / "rail_links.geojson", driver="GeoJSON")

st = gpd.read_file(C.PROCESSED / "station_exposure.geojson")
cols = ["stop_name", "mode", "betweenness", "exposure", "n_points", "max_depth_in", "return_period_yr", "geometry"]
st[cols].to_file(C.OUTPUTS / "stations_for_qgis.geojson", driver="GeoJSON")
print(f"{len(rows)} links, {len(st)} stations -> outputs/rail_links.geojson, outputs/stations_for_qgis.geojson")

"""Step 2: build the rail station graph (suburban, MRTS, metro) with walking interchanges."""
import pickle

import geopandas as gpd
import networkx as nx
import numpy as np
import pandas as pd

import config as C

g = C.GTFS_DIR
stops = pd.read_csv(g / "stops.txt", dtype={"stop_id": str, "parent_station": str})
trips = pd.read_csv(g / "trips.txt", dtype=str)
rail_trips = trips[trips.route_id.str.startswith(("SRR", "CMRL"))]
st = pd.read_csv(g / "stop_times.txt", dtype={"trip_id": str, "stop_id": str},
                 usecols=["trip_id", "stop_id", "stop_sequence", "arrival_time", "departure_time"])
st = st[st.trip_id.isin(rail_trips.trip_id)].copy()


def to_min(t):
    h, m, s = (int(x) for x in t.split(":"))
    return h * 60 + m + s / 60


st["arr"] = st.arrival_time.map(to_min)
st["dep"] = st.departure_time.map(to_min)

# Map platforms to their parent station
parent = stops.set_index("stop_id").parent_station
st["station"] = st.stop_id.map(lambda s: parent.get(s) if isinstance(parent.get(s), str) else s)
st = st.sort_values(["trip_id", "stop_sequence"])

# Consecutive station pairs -> in-vehicle time
nxt = st.groupby("trip_id").shift(-1)
seg = pd.DataFrame({"u": st.station, "v": nxt.station, "t": nxt.arr - st.dep}).dropna()
seg = seg[(seg.u != seg.v) & (seg.t > 0) & (seg.t < 60)]
edges = seg.groupby(["u", "v"]).t.median().reset_index()

stations = stops[stops.stop_id.isin(set(edges.u) | set(edges.v))].copy()
stations["mode"] = np.where(stations.stop_id.str.startswith("CMRL"), "metro", "suburban")
gst = gpd.GeoDataFrame(stations, geometry=gpd.points_from_xy(stations.stop_lon, stations.stop_lat), crs=C.CRS_WGS84)

G = nx.Graph()
for _, r in gst.iterrows():
    G.add_node(r.stop_id, name=r.stop_name.title(), mode=r["mode"], lat=r.stop_lat, lon=r.stop_lon)
for _, e in edges.iterrows():
    w = e.t
    if G.has_edge(e.u, e.v):
        w = min(w, G[e.u][e.v]["weight"])
    G.add_edge(e.u, e.v, weight=w, kind="rail")

# Walking interchanges between metro and suburban stations
m = gst.to_crs(C.CRS_METRIC)
metro, sub = m[m["mode"] == "metro"], m[m["mode"] == "suburban"]
walk = []
for _, a in metro.iterrows():
    d = sub.distance(a.geometry)
    for sid, dist in d[d <= C.WALK_LINK_M].items():
        b = sub.loc[sid]
        t = dist / C.WALK_SPEED_M_PER_MIN + C.WALK_PENALTY_MIN
        G.add_edge(a.stop_id, b.stop_id, weight=t, kind="walk")
        walk.append((G.nodes[a.stop_id]["name"], G.nodes[b.stop_id]["name"], round(dist)))


def global_efficiency(H):
    n = H.number_of_nodes()
    if n < 2:
        return 0.0
    tot = 0.0
    for _, lengths in nx.all_pairs_dijkstra_path_length(H, weight="weight"):
        tot += sum(1 / d for d in lengths.values() if d > 0)
    return tot / (n * (n - 1))


G_nowalk = G.copy()
G_nowalk.remove_edges_from([(u, v) for u, v, k in G.edges(data="kind") if k == "walk"])
e_with, e_without = global_efficiency(G), global_efficiency(G_nowalk)
bc = nx.betweenness_centrality(G, weight="weight")
nx.set_node_attributes(G, bc, "betweenness")

pickle.dump(G, open(C.PROCESSED / "rail_graph.pkl", "wb"))
gst.assign(betweenness=gst.stop_id.map(bc)).to_file(C.PROCESSED / "rail_stations.geojson", driver="GeoJSON")

print(f"Stations: {G.number_of_nodes()} ({(gst['mode']=='metro').sum()} metro, {(gst['mode']=='suburban').sum()} suburban/MRTS)")
print(f"Rail links: {sum(1 for *_, k in G.edges(data='kind') if k=='rail')}, walking interchanges: {len(walk)}")
print(f"Connected components without walks: {nx.number_connected_components(G_nowalk)}, with walks: {nx.number_connected_components(G)}")
print(f"Global efficiency: {e_with:.4f} with walks vs {e_without:.4f} without (+{(e_with/e_without-1)*100:.0f}%)")
print("Interchanges:", *[f"  {a} <-> {b} ({d} m)" for a, b, d in walk], sep="\n")
print("Most central stations:")
for s, v in sorted(bc.items(), key=lambda x: -x[1])[:8]:
    print(f"  {G.nodes[s]['name']} ({G.nodes[s]['mode']}): {v:.3f}")

"""Shared simulation engine for scripts 04 and 05.

Model of one simulated year:
  1. Draw the year's storm severity u ~ Uniform(0, 1). Small u = rare, big storm.
  2. A station's zone floods if u <= its yearly chance p (times the climate factor).
     Because all stations share the same u, one big storm floods many stations together, as in reality.
  3. Each station in a flooded zone actually closes with LOCAL_CLOSURE_PROB (drainage, raised platforms vary).
  4. Closed stations are removed; loss = drop in global efficiency of the rail network.
Global efficiency = average of 1 / travel time over all station pairs (0 when unreachable).
"""
import pickle

import geopandas as gpd
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

import config as C


def load(with_walks=True):
    G = pickle.load(open(C.PROCESSED / "rail_graph.pkl", "rb"))
    if not with_walks:
        G = G.copy()
        G.remove_edges_from([(u, v) for u, v, k in G.edges(data="kind") if k == "walk"])
    st = gpd.read_file(C.PROCESSED / "station_exposure.geojson").set_index("stop_id")
    nodes = list(G.nodes)
    idx = {n: i for i, n in enumerate(nodes)}
    n = len(nodes)
    rows, cols, w = [], [], []
    for u, v, d in G.edges(data=True):
        rows += [idx[u], idx[v]]; cols += [idx[v], idx[u]]; w += [d["weight"], d["weight"]]
    W = csr_matrix((w, (rows, cols)), shape=(n, n))
    p = np.zeros(n)
    for node, i in idx.items():
        r = st.loc[node]
        cand = []
        if r.return_period_yr == r.return_period_yr and r.return_period_yr:   # not NaN
            cand.append(1 / r.return_period_yr)
        if r.n_severe > 0:
            cand.append(C.P_RECORDED_SEVERE)
        elif r.n_points > 0:
            cand.append(C.P_RECORDED_OTHER)
        p[i] = max(cand) if cand else 0.0
    names = [G.nodes[x]["name"] for x in nodes]
    return G, nodes, names, W, p


def efficiency(W, removed=None):
    n = W.shape[0]
    if removed is not None and removed.any():
        keep = ~removed
        M = W.tolil(); M[removed, :] = 0; M[:, removed] = 0; M = M.tocsr()
    else:
        keep = np.ones(n, bool); M = W
    D = dijkstra(M, directed=False)
    with np.errstate(divide="ignore"):
        inv = np.where(np.isfinite(D) & (D > 0), 1.0 / D, 0.0)
    inv[~keep, :] = 0; inv[:, ~keep] = 0
    return inv.sum() / (n * (n - 1))


def draw_years(n_nodes, n_years=C.N_EVENTS, seed=C.RANDOM_SEED):
    """Random numbers shared by every scenario (common random numbers = fair comparisons)."""
    rng = np.random.default_rng(seed)
    return rng.random(n_years), rng.random((n_years, n_nodes))


def simulate(W, p, U, L, uplift=1.0, protected=None, e0=None):
    """Return the efficiency loss (0..1) in each simulated year."""
    e0 = e0 or efficiency(W)
    p_adj = np.minimum(p * uplift, 1.0)
    losses = np.zeros(len(U))
    cache = {}
    for y, u in enumerate(U):
        closed = (u <= p_adj) & (L[y] < C.LOCAL_CLOSURE_PROB) & (p_adj > 0)
        if protected is not None:
            closed &= ~protected
        if not closed.any():
            continue
        key = closed.tobytes()
        if key not in cache:
            cache[key] = 1 - efficiency(W, closed) / e0
        losses[y] = cache[key]
    return losses

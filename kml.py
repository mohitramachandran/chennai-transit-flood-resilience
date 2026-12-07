"""Minimal KML reader for the OpenCity Chennai flood files (points and polygons with SimpleData)."""
import xml.etree.ElementTree as ET

import geopandas as gpd
from shapely.geometry import Point, Polygon, MultiPolygon

NS = {"k": "http://www.opengis.net/kml/2.2"}


def _coords(text):
    pts = []
    for tok in text.split():
        parts = tok.split(",")
        pts.append((float(parts[0]), float(parts[1])))
    return pts


def read_kml(path):
    root = ET.parse(path).getroot()
    rows, geoms = [], []
    for pm in root.iter(f"{{{NS['k']}}}Placemark"):
        attrs = {sd.get("name"): sd.text for sd in pm.iter(f"{{{NS['k']}}}SimpleData")}
        polys = []
        for poly in pm.iter(f"{{{NS['k']}}}Polygon"):
            outer = poly.find("k:outerBoundaryIs/k:LinearRing/k:coordinates", NS)
            holes = [_coords(h.text) for h in poly.findall("k:innerBoundaryIs/k:LinearRing/k:coordinates", NS)]
            ring = _coords(outer.text)
            if len(ring) >= 4:
                polys.append(Polygon(ring, holes))
        pt = pm.find(".//k:Point/k:coordinates", NS)
        if polys:
            geom = polys[0] if len(polys) == 1 else MultiPolygon(polys)
        elif pt is not None:
            geom = Point(_coords(pt.text)[0])
        else:
            continue
        rows.append(attrs)
        geoms.append(geom)
    gdf = gpd.GeoDataFrame(rows, geometry=geoms, crs="EPSG:4326")
    gdf["geometry"] = gdf.geometry.make_valid()
    return gdf

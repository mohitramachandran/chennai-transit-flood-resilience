# Monsoon-proofing Chennai's public transport

**Chennai's rail network is held together by a few central stations that flood often. Protecting five of them, chosen by how often they flood rather than how busy they are, cuts expected disruption by a third and absorbs floods up to about 1.5 times more frequent than today.**

An independent case study by Mohit Ramachandran: how exposed are Chennai's suburban rail, MRTS, metro and buses to monsoon flooding, and which stations should be protected first? It uses open data only, to test whether network-resilience methods transfer to a Global South monsoon city.

📄 **[Read the case study (PDF)](docs/Chennai_transit_flood_resilience.pdf)**

## Key findings

| Finding | Number |
|---|---|
| Walking interchanges join metro and suburban rail into one network | 10 walks, +39% network efficiency |
| Rail stations with high / moderate exposure (58 outside hazard-map coverage) | 18 / 34 of 142 |
| Stations in a moderate or high hazard zone at 5- / 25- / 100-year floods | 12 / 30 / 44 |
| Years with rail disruption, and efficiency lost in such a year | 22 in 100; about 57% |
| Expected yearly efficiency loss, today and with floods 25% more frequent | 12.3% → 14.9% |
| Bus stops near a recorded flood point, vs bus route variants passing one | 4.4% vs 48% |
| Loss cut by protecting 5 stations: optimisation / flood-frequency rule / importance rule | 32% / 32% / 15% |
| Flood frequency up to which protection keeps losses below today's level | about 1.5× today |

The five stations to protect first (greedy optimisation): **Mambalam, Guindy Metro, Central Metro, Egmore Metro, Chintadaripet.**

![Rail stations by flood exposure](outputs/fig_station_exposure_map.png)

![Bus stops near recorded flood points](outputs/fig_bus_exposure_map.png)

## Data

| Dataset | Use | Source |
|---|---|---|
| Chennai unified GTFS (MTC buses, Southern Railway suburban/MRTS, Chennai Metro) | Network model | [ChennaiGTFS](https://github.com/ungalsoththu/ChennaiGTFS), Ithu Ungal Soththu |
| Inundation points with depth (192 points, inches) | Recorded flooding | Greater Chennai Corporation via [OpenCity](https://data.opencity.in/dataset/chennai-flooding-data) |
| CFLOWS flood hazard maps, 5/25/100-year return periods | Flood likelihood | Same OpenCity dataset |

Download steps are in [`data/README.md`](data/README.md). Raw data is not stored in this repository.

## Method

| Script | What it does |
|---|---|
| `01_validate_gtfs.py` | Checks the timetable feed: coverage by operator, broken references, expired calendars, junk entries |
| `02_build_rail_network.py` | One node per station; links weighted by median in-vehicle time; walking links (≤ 400 m) between metro and suburban stations; global efficiency and betweenness |
| `03_flood_exposure.py` | Matches stations, bus stops and route variants to recorded flood points (≤ 300 m; severe ≥ 12 in) and to moderate/high hazard zones per return period. Yearly flood chance = 1 / smallest flooding return period. Stations beyond the hazard maps are "outside coverage", not safe |
| `03b`, `03c`, `03d` | Rail map, GeoJSON export for QGIS, bus map |
| `04_simulate_floods.py` | 1,000 simulated years with one storm severity per year shared by all stations; a station in a flooded zone closes with 80% chance; loss = drop in global efficiency; climate sensitivity +10% and +25%. Engine in `sim.py` |
| `05_protect_stations.py` | Greedy choice of 5 stations to protect vs simple rules; tipping point where losses with protection exceed today's unprotected level |

All assumptions are in [`config.py`](config.py).

## How to run

```
pip install -r requirements.txt
python 01_validate_gtfs.py
python 02_build_rail_network.py
python 03_flood_exposure.py
python 03b_map_exposure.py
python 03c_export_for_qgis.py
python 03d_map_buses.py
python 04_simulate_floods.py
python 05_protect_stations.py
```

Download the data first (see `data/README.md`). Results and figures are written to `outputs/`.

## Limitations

- **Two key inputs are assumptions:** the 80% closure chance and treating recorded deep flooding like the 5-year zone. Rankings and comparisons are more robust than exact percentages.
- **Return periods describe rain, not closures.** A station in a hazard zone may stay open.
- **The hazard maps cover the city corporation only:** 58 outer stations are outside coverage and not counted as safe.
- **Underground metro stations** are matched by surface location; walking links are treated as always open.
- **Dated timetable:** the metro timetable is from 2021, and the Phase 2 Poonamallee–Vadapalani corridor (opened October 2026) is missing.
- **No passenger numbers:** efficiency counts station pairs equally, not people affected.

## Use of AI

Code was developed with AI assistance (Claude). Analysis design, parameter choices, checks and interpretation are my own.

## License

Code: MIT. Data belongs to its publishers (see Data).

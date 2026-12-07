# GTFS data-quality report

## Coverage by operator

| Operator | Route variants | Trips | Stops |
|---|---|---|---|
| MTC buses | 4,611 | 47,047 | 5,580 |
| Southern Railway suburban/MRTS | 763 | 763 | 708 |
| Chennai Metro | 28 | 625 | 254 |

## Issues found

- 28 routes have no agency_id (all CMRL metro routes).
- service_id `MTC-Weekend` has no trips (junk or test entry).
- service_id `MTC-Hybrid` has no trips (junk or test entry).
- service_id `MTC-test` has no trips (junk or test entry).
- service_id `MTC-'/><script>alert(1)</script>` has no trips (junk or test entry).
- service_id `CMRL-WD` expired on 20211231 (metro timetable is from 2021).
- service_id `SRR-service_1111101` has no trips (junk or test entry).
- service_id `SRR-service_0000010` has no trips (junk or test entry).
- 103 boarding stops are never served by any trip.

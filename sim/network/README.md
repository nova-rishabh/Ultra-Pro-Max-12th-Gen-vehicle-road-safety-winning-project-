# Road networks

Both networks follow real roads. Their shapes come from OpenStreetMap; `build.py` cuts each road to the stretch we use and turns it into a SUMO network. The traffic on them is still placeholder (task T19), so no result goes in the README, deck or video yet.

Map data © OpenStreetMap contributors, available under the Open Database Licence (ODbL).

## Scenario A: curve
| | |
|---|---|
| Road | NH-5 at Kharaban, between Kufri and Theog, Shimla district, Himachal Pradesh |
| Bend | 31.0936 N, 77.2849 E; OSM way 42095347 |
| Stretch | 700 m, from 31.09418 N, 77.28110 E to 31.09083 N, 77.28576 E |
| Why it qualifies (TRD section 5) | One undivided two-lane carriageway (OSM: `lanes=2`, no `oneway`). The road turns about 100° in about 50 m. The ground 40 m towards the inside of the bend is about 17 to 24 m higher than the road, and the outside falls away, so the hill hides oncoming vehicles. Posted limit in OSM: 50 km/h. The curve flow only warns, so it uses no limit; the 40 km/h shown with a curve run is the village setting |
| Positions used | Along `east`: bend from about 345 to 395 m; blind zone 315 to 425 m (our estimate, 30 m either side of the bend); units CA at 315 m, CB at 425 m |

## Scenario B: village
| | |
|---|---|
| Road | NH-503 south-east of Una, Una district, Himachal Pradesh |
| Stretch | 1250 m of the south-east bound carriageway, from 31.46309 N, 76.29445 E to 31.46016 N, 76.30620 E; OSM ways 122065481 and 226993602 |
| Why it qualifies (TRD section 5) | Divided, two lanes each way (OSM: `oneway=yes`, `lanes=2` on each carriageway). OSM has buildings within 60 m on both sides for most of it: about 74% of the checked points on one side, 81% on the other |
| Positions used | Units U1 to U4 on `main` at 250, 500, 750, 1000 m; U4 is the gateway |

### Still to check by a person
- **Village:** OSM has no village name on this stretch; the nearest mapped ones are over 2 km away. It is a built-up roadside strip just outside Una town. If Aaryav films another road (T06), use that one.
- **Village:** OSM has no posted limit here, so the model keeps 40 km/h, our assumption.
- **Curve:** look at the satellite view and confirm the blind zone. The heights come from a terrain model with cells of roughly 30 m, so they show a hillside, not the exact sight line.

## How the roads were chosen
On 15 Dec 2026 we searched every trunk, primary and secondary road in Geofabrik's `northern-zone` extract of India. The village search ranked 1250 m stretches of divided road by the share with buildings on both sides. The curve search looked in the hills for two-lane roads turning 70° or more within 120 m, with fairly straight approaches and higher ground inside the bend.

## What the networks leave out
Side roads, junctions, buildings, parked vehicles and gradients. SUMO does not slow vehicles for a sharp bend, so vehicles in the curve run keep their drawn speed through it; real drivers would be slower and spend longer in the blind zone.

## Build
```
python sim/network/build.py
```
`roads.toml` holds the OSM way, start point, length and lanes of each edge. The area exports (openstreetmap.org, Export, 15 Dec 2026) were cut down to the ways we use, without mappers' user names:
```
python sim/network/build.py --trim <export.osm> village     # bounding box 76.292,31.456,76.309,31.467
python sim/network/build.py --trim <export.osm> curve       # bounding box 77.277,31.088,77.292,31.100
```
This replaces the `netedit` cut in TRD section 5, so anyone can rebuild the same file without a graphical tool.

## Swapping in another road (for example the one Aaryav films)
1. Export the area from openstreetmap.org (Export). Click the road on the map to get its way number.
2. In `roads.toml`, change `road`, `way`, `start` and `length_m`. The edge runs in the direction the way is drawn.
3. Run `build.py --trim <export.osm> <scenario>`, then `build.py`.
4. In `sim/scenarios/<scenario>.toml`, update `road`, the unit and blind-zone positions, and `road_length_m`.
5. Run `pytest tests/test_network.py`: it checks the road against TRD section 5. Update this file and `docs/DECISIONS.md`.

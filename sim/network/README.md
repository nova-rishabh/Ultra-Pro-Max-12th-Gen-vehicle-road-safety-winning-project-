# Road networks

For each scenario, record here: road name, lat/lon of the stretch, why it qualifies (TRD section 5), the OSM export date, and the exact commands used.

Map data © OpenStreetMap contributors, available under the Open Database Licence (ODbL).

## Status: placeholder geometry
Task T03 (pick the two real roads) is not done yet, so `curve.net.xml` and `village.net.xml` are **placeholders** built by `python sim/network/build.py`. They have the shape TRD section 5 asks for but are not real roads. `sim/run.py` prints a warning and every row in `results/` carries `placeholder = True` until both are replaced. Nothing made on them goes in the README, deck or video.

| File | Shape | Positions used by `sim/scenarios/*.toml` |
|---|---|---|
| `curve.net.xml` | Two-lane undivided road (one lane each way, edges `east` and `west`): 300 m straight, a 90° bend of radius 60 m, 300 m straight | Bend from about 300 m to 394 m along `east`; blind zone 270 to 424 m (our estimate); units CA at 270 m, CB at 424 m |
| `village.net.xml` | Divided four-lane road, 1250 m (edges `main` and `opp`, two lanes each) | Units U1 to U4 on `main` at 250, 500, 750, 1000 m; U4 is the gateway |

## Scenario A: curve
Not chosen yet (task T03).

## Scenario B: village
Not chosen yet (task T03). Prefer the road Aaryav films.

## Replacing a placeholder with a real road
1. Export the area from openstreetmap.org (Export) or `python $SUMO_HOME/tools/osmGet.py --bbox <w,s,e,n> --prefix area`.
2. Convert:
   ```
   netconvert --osm-files area.osm --geometry.remove --ramps.guess --junctions.join --tls.guess-signals --output-file area.net.xml
   ```
3. Cut to the stretch in `netedit`, save as `curve.net.xml` or `village.net.xml`, and commit the `.osm` file next to it.
4. Update `sim/scenarios/<scenario>.toml`: edge ids in `[[routes]]`, unit and blind-zone positions, `road_length_m`, and set `placeholder_network = false`.
5. Write the road's name, lat/lon and why it qualifies above and in `docs/DECISIONS.md`.

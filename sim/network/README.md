# Road networks

For each scenario, record here: road name, lat/lon of the stretch, why it qualifies (TRD section 5), the OSM export date, and the exact commands used.

Map data © OpenStreetMap contributors, available under the Open Database Licence (ODbL).

## Scenario A: curve
Not chosen yet (task T03).

## Scenario B: village
Not chosen yet (task T03).

## Commands
```
netconvert --osm-files area.osm --geometry.remove --ramps.guess --junctions.join --tls.guess-signals --output-file area.net.xml
```
Then cut to the stretch in netedit.

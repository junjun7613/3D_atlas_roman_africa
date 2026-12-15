# Modern dam lakes on Roman roads

Builds `scripts/data/modern_reservoirs.geojson` (split for the atlas into `web/data/reservoirs/` by `split.py`), run in this order (needs shapely, mapbox-vector-tile;
writes its working files next to the scripts):

1. `cross.py` samples every Itiner-e road every 50 m against the water layer of the base map
   (OpenFreeMap z11 vector tiles) → `crossings.json` (266 stretches).
2. `isin.py` asks Overpass for the OSM water area containing each stretch → `crossings_tagged.json`.
3. `res.py` fetches the outlines of those tagged water=reservoir / basin (and Lac El Houareb, a dam lake
   tagged as a lake) → `reservoirs_raw.json`.
4. `out.py` keeps reservoirs and basins, simplifies, buffers 80 m → `scripts/data/modern_reservoirs.geojson`.

Paths in the scripts point at the author's working folders; adjust before running.

## All dam lakes in the extent (current file)

Since then the file holds every dam lake / basin in 27–38°N, 5–21°E, not only those on roads:

    python allres_pbf.py allres_pbf.json tunisia.osm.pbf algeria.osm.pbf libya.osm.pbf malta.osm.pbf isole.osm.pbf
    python allout.py allres_pbf.json

The extracts come from https://download.geofabrik.de/ (africa/…, europe/malta, europe/italy/isole).
`allout.py` keeps polygons of 0.01 km² or more, drops natural salt lakes mistagged as reservoirs
(names with sebkha / chott / garaet), keeps Lac El Houareb from the previous file, buffers 80 m.
Needs pyosmium and shapely.

## West of 5°E (Mauretania, western Numidia)

    python allres_overpass.py allres_west.json   # Overpass API, 27–38°N, 10°W–5°E, Iberia excluded
    python allout.py --add allres_west.json       # keeps the features already in the file

The Iberian peninsula the same way (84,000 areas, 8,200 of 1 ha or more):

    python allres_overpass.py allres_iberia.json 36 44 -10 4.4
    python allout.py --add allres_iberia.json

Needs shapely only.

## For the atlas

    python split.py   # web/data/reservoirs/: far-/low-<region>.geojson (zoom < 7, < 9), <lon>_<lat>.geojson by 1° square (zoom 9+), index.json

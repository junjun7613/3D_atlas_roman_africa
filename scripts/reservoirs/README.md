# Modern dam lakes on Roman roads

Builds `web/data/modern_reservoirs.geojson`, run in this order (needs shapely, mapbox-vector-tile;
writes its working files next to the scripts):

1. `cross.py` samples every Itiner-e road every 50 m against the water layer of the base map
   (OpenFreeMap z11 vector tiles) → `crossings.json` (266 stretches).
2. `isin.py` asks Overpass for the OSM water area containing each stretch → `crossings_tagged.json`.
3. `res.py` fetches the outlines of those tagged water=reservoir / basin (and Lac El Houareb, a dam lake
   tagged as a lake) → `reservoirs_raw.json`.
4. `out.py` keeps reservoirs and basins, simplifies, buffers 80 m → `web/data/modern_reservoirs.geojson`.

Paths in the scripts point at the author's working folders; adjust before running.

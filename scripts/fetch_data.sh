#!/bin/sh
# Download source datasets into raw/. Re-run to refresh.
set -eu
cd "$(dirname "$0")/../raw" 2>/dev/null || { mkdir -p "$(dirname "$0")/../raw"; cd "$(dirname "$0")/../raw"; }
AWMC=https://raw.githubusercontent.com/AWMC/geodata/master
curl -sSLO https://atlantides.org/downloads/pleiades/dumps/pleiades-places-latest.csv.gz
# Itiner-e static version 2024 (CC BY 4.0), DOI 10.5281/zenodo.17122148
curl -sSL -o itinere_roads.gpkg "https://zenodo.org/records/17122148/files/itinere_roads.gpkg?download=1"
[ "$(md5 -q itinere_roads.gpkg)" = 3e2d318978e42dd551301f739e0d9a16 ] || { echo "itinere_roads.gpkg: md5 mismatch" >&2; exit 1; }
curl -sSL -o awmc_provinces_200.geojson "$AWMC/Cultural-Data/political_shading/roman_empire_ce_200_provinces/roman_empire_ce_200_provinces.geojson"
curl -sSL -o awmc_attribute_information.md "$AWMC/attribute_information.md"
# LIRE v3.0 (CC BY 4.0), DOI 10.5281/zenodo.8431452: Latin inscriptions with location and date (milestones)
mkdir -p lire
curl -sSL -o lire/LIRE_v3-0.parquet "https://zenodo.org/records/8431452/files/LIRE_v3-0.parquet?download=1"
[ "$(md5 -q lire/LIRE_v3-0.parquet)" = fbe6e4c19c7a76b4283ec9c8f76c6fba ] || { echo "LIRE_v3-0.parquet: md5 mismatch" >&2; exit 1; }
curl -sSL -o lire/LI_metadata.csv "https://zenodo.org/records/8431452/files/LI_metadata.csv?download=1"
ls -la

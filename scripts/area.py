"""The atlas's study area, shared by the data scripts.

Roman North Africa from the Atlantic coast of Mauretania Tingitana to Arae Philaenorum: Mauretania
Tingitana and Caesariensis, Numidia, Africa Proconsularis and Tripolitania, with a margin. Points in the box
that are not in Africa drop out: Sicily, Malta and the Pelagie/Pantelleria islands, and the south of the
Iberian peninsula (north of 36°N west of Greenwich; the African coast there stays below 35.95°N), and the sea
towards the Balearics (north of 37.2°N west of 8°E; the coast of Numidia reaches 37.1°N at Cap Bougaroun).
"""
WEST, SOUTH, EAST, NORTH = -10.0, 29.5, 19.5, 37.7


def in_area(lon, lat):
    return WEST <= lon <= EAST and SOUTH <= lat <= NORTH


def is_african(lon, lat):
    return not (lon > 11.3 and lat > 35.4) and not (lon < 0 and lat >= 36.0) and not (lon < 8 and lat > 37.2)


def in_africa(lon, lat):
    return in_area(lon, lat) and is_african(lon, lat)


def in_africa_df(df):
    """Rows of a pandas frame with Longitude / Latitude columns that fall in the study area."""
    lon, lat = df.Longitude, df.Latitude
    return df[lon.between(WEST, EAST) & lat.between(SOUTH, NORTH) & ~((lon > 11.3) & (lat > 35.4)) & ~((lon < 0) & (lat >= 36.0)) & ~((lon < 8) & (lat > 37.2))]

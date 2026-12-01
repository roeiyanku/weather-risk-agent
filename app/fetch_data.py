"""Step 1: download weather and hazard data for every hub and save it to SQLite.

Sources (both free, no API key):
  1. NOAA NCEI Access Data Service, dataset "daily-summaries" (GHCN-Daily):
     daily snow, rain, temperature and wind. One request per hub, 10 full years.
  2. FEMA National Risk Index (county level, via its public ArcGIS service):
     hurricane, inland flood and coastal flood exposure for the hub's county.

Run:  python -m app.fetch_data
"""
import csv
import io
import json
import sqlite3
import urllib.parse
import urllib.request

API_URL = "https://www.ncei.noaa.gov/access/services/data/v1"
START_DATE = "2016-01-01"
END_DATE = "2025-12-31"
from app.scoring import DB_PATH, HUBS_PATH  # data/weather.db, data/hubs.json

# What each NOAA column means (units=standard -> inches, °F, mph):
#   SNOW = snowfall (in)   PRCP = rain/melted precipitation (in)
#   TMAX / TMIN = daily high / low temperature (°F)
#   WSF2 = fastest 2-minute wind speed (mph)
DATA_TYPES = ["SNOW", "PRCP", "TMAX", "TMIN", "WSF2"]


def fetch_station(station_id):
    """Ask NOAA for one station's daily data. Returns a list of dict rows."""
    params = {
        "dataset": "daily-summaries",
        "stations": station_id,
        "startDate": START_DATE,
        "endDate": END_DATE,
        "dataTypes": ",".join(DATA_TYPES),
        "units": "standard",
        "format": "csv",
    }
    url = API_URL + "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=120) as response:
        text = response.read().decode("utf-8")
    return list(csv.DictReader(io.StringIO(text)))


FEMA_URL = ("https://services.arcgis.com/XG15cJAlne2vxtgt/arcgis/rest/services/"
            "National_Risk_Index_Counties/FeatureServer/0/query")

# FEMA field prefixes: HRCN = hurricane, IFLD = inland flooding, CFLD = coastal flooding,
#                      ISTM = ice storm, TRND = tornado, HAIL = hail.
# Suffixes: _AFREQ = events per year, _EALT = expected annual loss ($),
#           _RISKS = risk score 0-100 (national percentile).
FEMA_FIELDS = ["COUNTY", "STATEABBRV", "NRI_VER",
               "HRCN_AFREQ", "HRCN_EALT", "HRCN_RISKS",
               "IFLD_AFREQ", "IFLD_EALT", "IFLD_RISKS",
               "CFLD_AFREQ", "CFLD_EALT", "CFLD_RISKS",
               "ISTM_AFREQ", "TRND_AFREQ", "HAIL_AFREQ"]


def fetch_fema_risk(lat, lon):
    """Ask FEMA which county contains this point, and return that county's hazard numbers."""
    params = {
        "geometry": f"{lon},{lat}",
        "geometryType": "esriGeometryPoint",
        "inSR": "4326",
        "spatialRel": "esriSpatialRelIntersects",
        "outFields": ",".join(FEMA_FIELDS),
        "returnGeometry": "false",
        "f": "json",
    }
    url = FEMA_URL + "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=60) as response:
        data = json.load(response)
    return data["features"][0]["attributes"]


def to_number(value):
    """NOAA sends numbers as text, and a blank when it has no reading."""
    return float(value) if value not in (None, "") else None


def main():
    hubs = json.load(open(HUBS_PATH, encoding="utf-8"))
    db = sqlite3.connect(DB_PATH)
    db.execute("""
        CREATE TABLE IF NOT EXISTS daily_weather (
            hub_id TEXT, date TEXT,
            snow_in REAL, precip_in REAL, tmax_f REAL, tmin_f REAL, wind_mph REAL,
            PRIMARY KEY (hub_id, date)
        )
    """)

    for hub in hubs:
        rows = fetch_station(hub["station_id"])
        db.executemany(
            "INSERT OR REPLACE INTO daily_weather VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                (hub["id"], r["DATE"], to_number(r.get("SNOW")), to_number(r.get("PRCP")),
                 to_number(r.get("TMAX")), to_number(r.get("TMIN")), to_number(r.get("WSF2")))
                for r in rows
            ],
        )
        db.commit()
        print(f"{hub['name']:<13} {len(rows)} days")

    db.execute("DROP TABLE IF EXISTS fema_risk")  # columns may change, so rebuild it each run
    db.execute(f"""
        CREATE TABLE fema_risk (
            hub_id TEXT PRIMARY KEY, {", ".join(FEMA_FIELDS)}
        )
    """)
    for hub in hubs:
        risk = fetch_fema_risk(hub["lat"], hub["lon"])
        db.execute(
            f"INSERT OR REPLACE INTO fema_risk VALUES (?, {', '.join('?' * len(FEMA_FIELDS))})",
            [hub["id"]] + [risk[f] for f in FEMA_FIELDS],
        )
        db.commit()
        print(f"{hub['name']:<13} FEMA: {risk['COUNTY']} County, {risk['STATEABBRV']}")

    db.close()
    print(f"Saved to {DB_PATH}")


if __name__ == "__main__":
    main()

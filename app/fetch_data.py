"""Step 1: download weather and hazard data for every hub and save it to SQLite.

Sources (both free, no API key):
  1. NOAA NCEI Access Data Service, dataset "daily-summaries" (GHCN-Daily):
     daily snow, rain, temperature and wind. One request per hub, the last 30 complete calendar years
     (worked out from today's date, so a new year is added each January). Scores use the most recent
     20 of them (scoring.WINDOW_YEARS); the older years serve the 10/20/30-year sensitivity check.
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
from datetime import date, datetime, timezone

from app.scoring import DB_PATH, HUBS_PATH  # data/weather.db, data/hubs.json

API_URL = "https://www.ncei.noaa.gov/access/services/data/v1"
DOWNLOAD_YEARS = 30
LAST_YEAR = date.today().year - 1  # the last complete calendar year
START_DATE = f"{LAST_YEAR - DOWNLOAD_YEARS + 1}-01-01"
END_DATE = f"{LAST_YEAR}-12-31"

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
    with urllib.request.urlopen(url, timeout=300) as response:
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

    # 1. Download everything first. If NOAA or FEMA fails part-way, nothing in the database has changed.
    weather = {}
    for hub in hubs:
        weather[hub["id"]] = fetch_station(hub["station_id"])
        print(f"{hub['name']:<13} {len(weather[hub['id']])} days")
    risks = {}
    for hub in hubs:
        risks[hub["id"]] = fetch_fema_risk(hub["lat"], hub["lon"])
        print(f"{hub['name']:<13} FEMA: {risks[hub['id']]['COUNTY']} County, {risks[hub['id']]['STATEABBRV']}")

    # 2. Write it all in one transaction: either the whole refresh lands, or none of it.
    db = sqlite3.connect(DB_PATH)
    with db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS daily_weather (
                hub_id TEXT, date TEXT,
                snow_in REAL, precip_in REAL, tmax_f REAL, tmin_f REAL, wind_mph REAL,
                PRIMARY KEY (hub_id, date)
            )
        """)
        # Keep exactly the download range: drop years that have rolled out of it.
        db.execute("DELETE FROM daily_weather WHERE date < ? OR date > ?", (START_DATE, END_DATE))
        for hub in hubs:
            db.executemany(
                "INSERT OR REPLACE INTO daily_weather VALUES (?, ?, ?, ?, ?, ?, ?)",
                [
                    (hub["id"], r["DATE"], to_number(r.get("SNOW")), to_number(r.get("PRCP")),
                     to_number(r.get("TMAX")), to_number(r.get("TMIN")), to_number(r.get("WSF2")))
                    for r in weather[hub["id"]]
                ],
            )
        # When the data was downloaded, shown in the page's sidebar so users can see how fresh it is.
        db.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)")
        db.execute("INSERT OR REPLACE INTO meta VALUES ('refreshed_at', ?)",
                   (datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),))
        db.execute("DROP TABLE IF EXISTS fema_risk")  # columns may change, so rebuild it each run
        db.execute(f"CREATE TABLE fema_risk (hub_id TEXT PRIMARY KEY, {', '.join(FEMA_FIELDS)})")
        for hub in hubs:
            db.execute(
                f"INSERT INTO fema_risk VALUES (?, {', '.join('?' * len(FEMA_FIELDS))})",
                [hub["id"]] + [risks[hub["id"]][f] for f in FEMA_FIELDS],
            )
    db.close()
    print(f"Saved to {DB_PATH}")


if __name__ == "__main__":
    main()

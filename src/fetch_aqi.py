"""
Air quality pipeline: Extract -> Transform -> Load

Fetches hourly air-quality data for Indian cities from the Open-Meteo Air Quality API
(free, no API key needed) and upserts it into a local SQLite database.

Usage:
    python src/fetch_aqi.py --past-days 30    # first run: backfill the last 30 days
    python src/fetch_aqi.py                   # normal run (last 2 days, picks up revisions)

Data: Open-Meteo Air Quality API (CAMS model data), licence CC BY 4.0.
"""
import argparse
import csv
import sqlite3
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

API_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
# order matters: it matches the columns pm2_5, pm10, no2, so2, o3, co, us_aqi in the readings table
HOURLY_VARS = ["pm2_5", "pm10", "nitrogen_dioxide", "sulphur_dioxide",
               "ozone", "carbon_monoxide", "us_aqi"]
IST = timezone(timedelta(hours=5, minutes=30))

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "air_quality.db"
SCHEMA_PATH = ROOT / "sql" / "schema.sql"
CITIES_PATH = ROOT / "config" / "cities.csv"

UPSERT_SQL = """
INSERT INTO readings (city_id, ts, pm2_5, pm10, no2, so2, o3, co, us_aqi, fetched_at)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT(city_id, ts) DO UPDATE SET
    pm2_5 = excluded.pm2_5, pm10 = excluded.pm10, no2 = excluded.no2,
    so2 = excluded.so2, o3 = excluded.o3, co = excluded.co,
    us_aqi = excluded.us_aqi, fetched_at = excluded.fetched_at
"""


def now_ist():
    return datetime.now(IST)


def connect(db_path=DB_PATH):
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(conn):
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))


def load_cities(conn, path=CITIES_PATH):
    with open(path, newline="", encoding="utf-8") as f:
        cities = list(csv.DictReader(f))
    for c in cities:
        conn.execute(
            """INSERT INTO cities (city_id, city, state, latitude, longitude)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(city_id) DO UPDATE SET
                   city = excluded.city, state = excluded.state,
                   latitude = excluded.latitude, longitude = excluded.longitude""",
            (int(c["city_id"]), c["city"], c["state"],
             float(c["latitude"]), float(c["longitude"])),
        )
    conn.commit()
    return cities


# ---------------------------------------------------------------- Extract
def fetch_city(city, past_days, session=None):
    """Call the API for one city. Retries 3 times, then raises RuntimeError."""
    params = {
        "latitude": city["latitude"],
        "longitude": city["longitude"],
        "hourly": ",".join(HOURLY_VARS),
        "past_days": past_days,
        "forecast_days": 1,
        "timezone": "Asia/Kolkata",
    }
    getter = session if session is not None else requests
    last_error = None
    for attempt in range(1, 4):
        try:
            resp = getter.get(API_URL, params=params, timeout=30)
            resp.raise_for_status()
            return resp.json()
        except (requests.RequestException, ValueError) as exc:
            last_error = exc
            time.sleep(2 * attempt)
    raise RuntimeError(f"API request failed after 3 attempts: {last_error}")


# -------------------------------------------------------------- Transform
def parse_hourly(payload, now=None):
    """Turn the API response into rows: (ts, pm2_5, pm10, no2, so2, o3, co, us_aqi).

    Skips hours in the future and hours where every value is missing.
    """
    hourly = payload.get("hourly") or {}
    times = hourly.get("time") or []
    now = now or now_ist().replace(tzinfo=None)
    columns = [hourly.get(var) or [None] * len(times) for var in HOURLY_VARS]

    rows = []
    for i, t in enumerate(times):
        stamp = datetime.fromisoformat(t)          # local India time, e.g. 2026-12-05T14:00
        if stamp > now:
            continue
        values = [col[i] for col in columns]
        if all(v is None for v in values):
            continue
        if values[-1] is not None:                  # us_aqi is a whole number
            values[-1] = int(round(values[-1]))
        rows.append((stamp.strftime("%Y-%m-%d %H:%M:%S"), *values))
    return rows


# ------------------------------------------------------------------- Load
def load_readings(conn, city_id, rows):
    fetched_at = now_ist().strftime("%Y-%m-%d %H:%M:%S")
    conn.executemany(UPSERT_SQL, [(city_id, *r, fetched_at) for r in rows])


def log_run(conn, city_id, rows_fetched, status, message=""):
    conn.execute(
        "INSERT INTO pipeline_runs (run_at, city_id, rows_fetched, status, message) "
        "VALUES (?, ?, ?, ?, ?)",
        (now_ist().strftime("%Y-%m-%d %H:%M:%S"), city_id, rows_fetched, status, message[:500]),
    )


def run(past_days, db_path=DB_PATH, fetcher=fetch_city, pause=0.5):
    conn = connect(db_path)
    init_db(conn)
    cities = load_cities(conn)
    ok = failed = 0
    for city in cities:
        city_id = int(city["city_id"])
        try:
            rows = parse_hourly(fetcher(city, past_days))
            load_readings(conn, city_id, rows)
            log_run(conn, city_id, len(rows), "success")
            conn.commit()
            ok += 1
            print(f"OK      {city['city']:<10} {len(rows):>5} hourly rows")
        except Exception as exc:                    # keep going with the other cities
            conn.rollback()
            log_run(conn, city_id, 0, "failed", str(exc))
            conn.commit()
            failed += 1
            print(f"FAILED  {city['city']:<10} {exc}")
        time.sleep(pause)
    conn.close()
    print(f"\nDone: {ok} cities loaded, {failed} failed. Database: {db_path}")
    return ok, failed


def main():
    p = argparse.ArgumentParser(description="Fetch hourly air quality data into SQLite.")
    p.add_argument("--past-days", type=int, default=2,
                   help="days of history to fetch, 0-92 (default 2)")
    args = p.parse_args()
    if not 0 <= args.past_days <= 92:
        sys.exit("--past-days must be between 0 and 92")
    ok, _ = run(args.past_days)
    if ok == 0:
        sys.exit(1)


if __name__ == "__main__":
    main()

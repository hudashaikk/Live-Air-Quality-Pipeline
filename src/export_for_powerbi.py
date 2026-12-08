"""
Export tables from the SQLite database to CSV files for Power BI.

Usage:
    python src/export_for_powerbi.py
Creates powerbi/dim_city.csv, powerbi/fact_readings.csv and powerbi/daily_city.csv
"""
import csv
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "air_quality.db"
OUT_DIR = ROOT / "powerbi"

EXPORTS = {
    "dim_city.csv":
        "SELECT city_id, city, state, latitude, longitude FROM cities ORDER BY city_id",
    "fact_readings.csv":
        "SELECT city_id, ts, reading_date, hour_of_day, pm2_5, pm10, no2, so2, o3, co, "
        "us_aqi, aqi_category, aqi_sort FROM vw_readings ORDER BY city_id, ts",
    "daily_city.csv":
        "SELECT city_id, city, reading_date, avg_aqi, max_aqi, avg_pm25, unhealthy_hours, "
        "hours_recorded FROM vw_daily_city ORDER BY city_id, reading_date",
}


def export(db_path=DB_PATH, out_dir=OUT_DIR):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    for name, query in EXPORTS.items():
        cur = conn.execute(query)
        headers = [d[0] for d in cur.description]
        with open(out_dir / name, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            count = 0
            for row in cur:
                writer.writerow(row)
                count += 1
        print(f"wrote {count:>6,} rows -> {out_dir / name}")
    conn.close()


if __name__ == "__main__":
    export()

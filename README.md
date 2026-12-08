# Live Air Quality Pipeline: Indian Cities (Python, SQL, Power BI)

An automated data pipeline that collects **hourly air quality data for 10 Indian cities**, stores it in a SQL database, analyses it with window functions, and feeds an interactive **Power BI dashboard**. A scheduled GitHub Actions job refreshes the data twice a day.

![Dashboard](docs/screenshots/dashboard_overview.png)

## Business problem
Residents, schools and city planners need to know when and where the air is unhealthy. This project turns raw hourly pollution data into a clear picture: which cities are worst, how often the air is unhealthy, and at what time of day it gets bad.

## Architecture
```
Open-Meteo API -> Python (extract, clean, load) -> SQLite -> SQL views and analysis -> CSV export -> Power BI
        ^                                                                    |
        +------------- GitHub Actions (twice a day: fetch, test, commit) ----+
```

## Tech stack
- **Python** (`requests`, `sqlite3`): API extraction with retries, cleaning, idempotent upserts, per-city error handling and run logging
- **SQL (SQLite):** schema with keys and indexes, views, and 11 analysis queries using CTEs, `LAG`, `RANK`, `ROW_NUMBER` and rolling-window averages
- **Power BI:** data model, DAX measures, heatmap and trend visuals with AQI colour scales
- **GitHub Actions:** scheduled automation that runs the tests, refreshes the data and commits it
- **unittest:** offline tests with a fake API (no internet needed)

## Data
[Open-Meteo Air Quality API](https://open-meteo.com/en/docs/air-quality-api) (free, no API key): PM2.5, PM10, NO2, SO2, ozone, CO and US AQI for Delhi, Mumbai, Kolkata, Chennai, Bengaluru, Hyderabad, Ahmedabad, Pune, Lucknow and Jaipur. Data licence: CC BY 4.0. The values are CAMS model data, not ground-station readings, and the AQI is on the US scale.

## Key insights
Period: 8 Nov to 8 Dec 2026, 7,360 hourly readings across 10 cities.
- **79% of city-days had unhealthy air** (daily average AQI above 100), and 7 of 10 cities had no "Good" hours at all.
- **Lucknow, Delhi and Kolkata averaged 207-223 AQI** in the last week of data ("Very Unhealthy"); Delhi had 99% of hours at Unhealthy or worse.
- **Mumbai is unusual:** bad air on all 30 days with a peak AQI of 262, even though its PM2.5 is about half of Delhi's.
- **Fine particles dominate:** PM2.5 is 83-95% of PM10 in every city.
- **The afternoon is cleanest:** PM2.5 averages 50 µg/m³ in the afternoon versus 72-73 at night and in the evening (about 30% lower).
- **Conditions swing fast:** daily average AQI changed by up to 83 points in a single day.

See [docs/insights.md](docs/insights.md) for the full write-up and recommendations.

## Project structure
```
air-quality-pipeline/
├── config/cities.csv                 # cities and coordinates
├── src/
│   ├── fetch_aqi.py                  # extract, transform, load
│   ├── export_for_powerbi.py         # SQLite -> CSV
│   └── run_sql.py                    # run any .sql file and print results
├── sql/
│   ├── schema.sql                    # tables, views, indexes
│   └── analysis_queries.sql          # 11 analysis queries
├── tests/test_pipeline.py            # offline tests
├── data/air_quality.db               # the database (updated by the scheduled job)
├── powerbi/                          # CSV exports and the .pbix dashboard
├── docs/                             # build guide, insights, screenshots
└── .github/workflows/update_data.yml # twice-daily automation
```

## How to run it
```bash
pip install -r requirements.txt
python -m unittest discover -s tests          # offline tests
python src/fetch_aqi.py --past-days 30        # first run: backfill 30 days
python src/run_sql.py sql/analysis_queries.sql
python src/export_for_powerbi.py              # CSVs for Power BI
```
The full step-by-step guide, including the Power BI measures, is in [docs/build_guide.md](docs/build_guide.md).

## Design choices
- **Idempotent loads:** the primary key is (city, hour) with an upsert, so re-running never creates duplicates and late revisions overwrite old values.
- **Resilient:** each API call retries three times, and one failing city is logged without stopping the others.
- **Observable:** every run is recorded per city in a `pipeline_runs` table (query Q10 shows pipeline health).
- **Tested:** unit tests use fake API responses, so they run without internet in the automated job.

## Limitations
- The data is model-based and uses the US AQI scale, so it can differ from official Indian (CPCB) figures.
- The history starts when the pipeline was first run (plus a 30-day backfill).

## What I learned
- Designing a repeatable ETL pipeline with idempotent loads and logging
- Window functions for ranking, rolling averages and day-over-day change
- Modelling data for Power BI and writing DAX measures
- Automating a data refresh with GitHub Actions

Air quality data: Copernicus Atmosphere Monitoring Service (CAMS) via [Open-Meteo.com](https://open-meteo.com/) (CC BY 4.0).

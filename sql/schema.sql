-- =====================================================================
-- Air quality pipeline | SQLite schema (safe to run many times)
-- =====================================================================
CREATE TABLE IF NOT EXISTS cities (
    city_id   INTEGER PRIMARY KEY,
    city      TEXT NOT NULL UNIQUE,
    state     TEXT,
    latitude  REAL,
    longitude REAL
);

-- One row per city per hour (local India time)
CREATE TABLE IF NOT EXISTS readings (
    city_id    INTEGER NOT NULL REFERENCES cities(city_id),
    ts         TEXT    NOT NULL,          -- 'YYYY-MM-DD HH:MM:SS', India Standard Time
    pm2_5      REAL,                      -- ug/m3
    pm10       REAL,                      -- ug/m3
    no2        REAL,                      -- ug/m3 (nitrogen dioxide)
    so2        REAL,                      -- ug/m3 (sulphur dioxide)
    o3         REAL,                      -- ug/m3 (ozone)
    co         REAL,                      -- ug/m3 (carbon monoxide)
    us_aqi     INTEGER,                   -- US AQI, 0-500
    fetched_at TEXT    NOT NULL,
    PRIMARY KEY (city_id, ts)
);
CREATE INDEX IF NOT EXISTS idx_readings_ts ON readings(ts);

-- One row per city per pipeline run, so failures are visible
CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    run_at       TEXT NOT NULL,
    city_id      INTEGER,
    rows_fetched INTEGER,
    status       TEXT NOT NULL,           -- 'success' or 'failed'
    message      TEXT
);

-- Views are dropped and recreated so changes here always take effect
DROP VIEW IF EXISTS vw_daily_city;
DROP VIEW IF EXISTS vw_readings;

CREATE VIEW vw_readings AS
SELECT r.city_id,
       c.city,
       c.state,
       r.ts,
       substr(r.ts, 1, 10)                      AS reading_date,
       CAST(substr(r.ts, 12, 2) AS INTEGER)     AS hour_of_day,
       r.pm2_5, r.pm10, r.no2, r.so2, r.o3, r.co,
       r.us_aqi,
       CASE WHEN r.us_aqi IS NULL  THEN 'No data'
            WHEN r.us_aqi <= 50    THEN 'Good'
            WHEN r.us_aqi <= 100   THEN 'Moderate'
            WHEN r.us_aqi <= 150   THEN 'Unhealthy for Sensitive Groups'
            WHEN r.us_aqi <= 200   THEN 'Unhealthy'
            WHEN r.us_aqi <= 300   THEN 'Very Unhealthy'
            ELSE 'Hazardous' END                AS aqi_category,
       CASE WHEN r.us_aqi IS NULL  THEN 0
            WHEN r.us_aqi <= 50    THEN 1
            WHEN r.us_aqi <= 100   THEN 2
            WHEN r.us_aqi <= 150   THEN 3
            WHEN r.us_aqi <= 200   THEN 4
            WHEN r.us_aqi <= 300   THEN 5
            ELSE 6 END                          AS aqi_sort
FROM readings r
JOIN cities c ON c.city_id = r.city_id;

CREATE VIEW vw_daily_city AS
SELECT city_id,
       city,
       state,
       reading_date,
       ROUND(AVG(us_aqi), 1)  AS avg_aqi,
       MAX(us_aqi)            AS max_aqi,
       ROUND(AVG(pm2_5), 1)   AS avg_pm25,
       SUM(us_aqi > 100)      AS unhealthy_hours,
       COUNT(*)               AS hours_recorded
FROM vw_readings
WHERE us_aqi IS NOT NULL
GROUP BY city_id, city, state, reading_date;

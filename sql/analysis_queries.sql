-- =====================================================================
-- Air quality analysis | 10 business questions (SQLite)
-- Run:  python src/run_sql.py sql/analysis_queries.sql
-- Uses the views vw_readings and vw_daily_city from sql/schema.sql
-- US AQI scale: 0-50 Good | 51-100 Moderate | 101-150 Unhealthy for Sensitive Groups
--               151-200 Unhealthy | 201-300 Very Unhealthy | 301+ Hazardous
-- =====================================================================

-- Q1. What is the latest reading for each city, worst first?
WITH ranked AS (
    SELECT city, ts, us_aqi, aqi_category, pm2_5,
           ROW_NUMBER() OVER (PARTITION BY city_id ORDER BY ts DESC) AS rn
    FROM vw_readings
    WHERE us_aqi IS NOT NULL
)
SELECT city, ts, us_aqi, aqi_category, ROUND(pm2_5, 1) AS pm2_5
FROM ranked
WHERE rn = 1
ORDER BY us_aqi DESC;

-- Q2. Which cities had the worst air over the last 7 days of data?
WITH anchor AS (SELECT MAX(ts) AS max_ts FROM readings)
SELECT RANK() OVER (ORDER BY AVG(us_aqi) DESC) AS aqi_rank,
       city,
       ROUND(AVG(us_aqi), 1) AS avg_aqi,
       MAX(us_aqi)           AS peak_aqi,
       ROUND(AVG(pm2_5), 1)  AS avg_pm25
FROM vw_readings, anchor
WHERE ts > datetime(anchor.max_ts, '-7 days')
  AND us_aqi IS NOT NULL
GROUP BY city
ORDER BY aqi_rank;

-- Q3. What share of hours does each city spend in each AQI category?
SELECT city,
       aqi_category,
       COUNT(*) AS hours,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (PARTITION BY city), 1) AS pct_of_hours
FROM vw_readings
WHERE us_aqi IS NOT NULL
GROUP BY city, aqi_category, aqi_sort
ORDER BY city, aqi_sort;

-- Q4. At what hour of the day is each city's air worst?
WITH hourly AS (
    SELECT city, hour_of_day, AVG(us_aqi) AS avg_aqi
    FROM vw_readings
    WHERE us_aqi IS NOT NULL
    GROUP BY city, hour_of_day
),
ranked AS (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY city ORDER BY avg_aqi DESC) AS rn
    FROM hourly
)
SELECT city, hour_of_day AS worst_hour, ROUND(avg_aqi, 1) AS avg_aqi
FROM ranked
WHERE rn = 1
ORDER BY avg_aqi DESC;

-- Q5. Which city-days saw the biggest jump or drop in average AQI versus the day before?
WITH d AS (
    SELECT city, reading_date, avg_aqi,
           LAG(avg_aqi) OVER (PARTITION BY city ORDER BY reading_date) AS prev_day_aqi
    FROM vw_daily_city
    WHERE hours_recorded >= 20
)
SELECT city, reading_date, prev_day_aqi, avg_aqi,
       ROUND(avg_aqi - prev_day_aqi, 1) AS change
FROM d
WHERE prev_day_aqi IS NOT NULL
ORDER BY ABS(avg_aqi - prev_day_aqi) DESC
LIMIT 10;

-- Q6. How many "bad air days" (daily average AQI above 100) has each city had?
SELECT city,
       SUM(avg_aqi > 100)                                   AS bad_air_days,
       COUNT(*)                                             AS days_measured,
       ROUND(100.0 * SUM(avg_aqi > 100) / COUNT(*), 1)      AS pct_of_days
FROM vw_daily_city
WHERE hours_recorded >= 20
GROUP BY city
ORDER BY bad_air_days DESC, city;

-- Q7. What is the 3-day rolling average AQI for Delhi? (latest 14 complete days)
SELECT city, reading_date, avg_aqi,
       ROUND(AVG(avg_aqi) OVER (PARTITION BY city ORDER BY reading_date
                                ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 1) AS rolling_3day_aqi
FROM vw_daily_city
WHERE city = 'Delhi'
  AND hours_recorded >= 20          -- skip today if it is only a partial day
ORDER BY reading_date DESC
LIMIT 14;

-- Q8. How does air quality change across the day (all cities combined)?
SELECT CASE
           WHEN hour_of_day BETWEEN 0  AND 5  THEN '1. Night (00-05)'
           WHEN hour_of_day BETWEEN 6  AND 11 THEN '2. Morning (06-11)'
           WHEN hour_of_day BETWEEN 12 AND 17 THEN '3. Afternoon (12-17)'
           ELSE '4. Evening (18-23)'
       END AS time_of_day,
       ROUND(AVG(us_aqi), 1) AS avg_aqi,
       ROUND(AVG(pm2_5), 1)  AS avg_pm25
FROM vw_readings
WHERE us_aqi IS NOT NULL
GROUP BY time_of_day
ORDER BY time_of_day;

-- Q9. How much of the coarse dust (PM10) is fine particles (PM2.5), by city?
SELECT city,
       ROUND(AVG(pm2_5), 1)  AS avg_pm25,
       ROUND(AVG(pm10), 1)   AS avg_pm10,
       ROUND(100.0 * AVG(pm2_5) / AVG(pm10), 1) AS pm25_pct_of_pm10
FROM vw_readings
WHERE pm2_5 IS NOT NULL AND pm10 IS NOT NULL AND pm10 > 0
GROUP BY city
ORDER BY avg_pm25 DESC;

-- Q10. Pipeline health: what was the outcome of the latest run for each city?
WITH last_run AS (
    SELECT city_id, MAX(run_id) AS run_id
    FROM pipeline_runs
    GROUP BY city_id
)
SELECT c.city, p.run_at, p.status, p.rows_fetched
FROM last_run l
JOIN pipeline_runs p ON p.run_id = l.run_id
JOIN cities c ON c.city_id = l.city_id
ORDER BY c.city;

-- Q11. At what hour of the day are fine particles (PM2.5) highest and lowest, by city?
-- (The AQI itself is smoothed over past hours, so raw PM2.5 shows the daily cycle more clearly.)
WITH hourly AS (
    SELECT city, hour_of_day, AVG(pm2_5) AS avg_pm25
    FROM vw_readings
    WHERE pm2_5 IS NOT NULL
    GROUP BY city, hour_of_day
),
ranked AS (
    SELECT *,
           ROW_NUMBER() OVER (PARTITION BY city ORDER BY avg_pm25 DESC) AS rn_high,
           ROW_NUMBER() OVER (PARTITION BY city ORDER BY avg_pm25 ASC)  AS rn_low
    FROM hourly
)
SELECT city,
       MAX(CASE WHEN rn_high = 1 THEN hour_of_day END)            AS worst_hour,
       ROUND(MAX(CASE WHEN rn_high = 1 THEN avg_pm25 END), 1)     AS worst_hour_pm25,
       MAX(CASE WHEN rn_low = 1 THEN hour_of_day END)             AS cleanest_hour,
       ROUND(MAX(CASE WHEN rn_low = 1 THEN avg_pm25 END), 1)      AS cleanest_hour_pm25
FROM ranked
GROUP BY city
ORDER BY worst_hour_pm25 DESC;

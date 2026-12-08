# Build guide: Live Air Quality Pipeline (Python + SQL + Power BI)

**Time:** about 6-8 hours in 3-4 short sessions.
**Needs:** Python 3.9+, internet access, and Power BI Desktop (free, Windows). Close other programs while using Power BI, because it needs a fair amount of memory.

**What you are building**
```
Open-Meteo API  ->  Python script  ->  SQLite database  ->  SQL views and analysis  ->  CSV export  ->  Power BI dashboard
                         ^                                                       |
                         +------------- GitHub Actions refreshes it twice a day -+
```
The data is hourly air quality for 10 Indian cities (PM2.5, PM10, NO2, SO2, ozone, CO and the US AQI). It comes from the free Open-Meteo Air Quality API, which needs no account or API key. It is **model-based data (CAMS), not readings from ground stations**, so say that in your README.

---

## Session 1: Run the pipeline (30 minutes)
1. Extract the kit and open Command Prompt in the `air-quality-pipeline` folder (type `cmd` in the folder's address bar).
2. Install the one dependency and run the tests (the tests need no internet):
   ```
   python -m pip install -r requirements.txt
   python -m unittest discover -s tests
   ```
   You should see `Ran 6 tests ... OK`.
3. **First run, backfilling 30 days of history** (needs internet):
   ```
   python src/fetch_aqi.py --past-days 30
   ```
   You should see ten lines like `OK  Delhi  721 hourly rows`, then `Done: 10 cities loaded, 0 failed.`
4. Run it a second time. The row counts should stay the same, which shows that re-running never creates duplicates.
5. A new file `data\air_quality.db` now exists. That is your SQL database.

**If a city says FAILED:** read the message. "Failed after 3 attempts" usually means no internet or a temporary API problem. Wait a minute and run it again. Send me the message if it keeps failing.

## Session 2: SQL analysis (1.5 hours)
1. Look at the tables and views in `sql\schema.sql`: `cities`, `readings`, `pipeline_runs`, and the views `vw_readings` and `vw_daily_city`.
2. Run all 10 analysis queries at once:
   ```
   python src/run_sql.py sql/analysis_queries.sql --rows 15
   ```
   To save the output to a file for your insights:
   ```
   python src/run_sql.py sql/analysis_queries.sql --rows 40 > docs\query_results.txt
   ```
3. Read each query and its comment. They cover latest readings, worst cities, AQI category shares, worst hour of the day, day-over-day jumps, bad air days, rolling averages, time-of-day patterns, PM2.5 share, and pipeline health.
4. Optional: install **DB Browser for SQLite** (free) to browse `air_quality.db` and write your own queries.
5. Write down 5-6 findings (see `docs\insights.md`).

## Session 3: Power BI dashboard (2-3 hours)
1. Export the CSV files:
   ```
   python src/export_for_powerbi.py
   ```
   This creates `powerbi\dim_city.csv`, `powerbi\fact_readings.csv` and `powerbi\daily_city.csv`.
2. Open **Power BI Desktop > Get Data > Text/CSV** and load all three files. Click **Transform Data**.
3. **Set the data types:**
   - `fact_readings[ts]`: **Date/Time**
   - `fact_readings[reading_date]` and `daily_city[reading_date]`: **Date**
   - `hour_of_day`, `aqi_sort`, `us_aqi`, `city_id`: **Whole Number**
   - the pollutant columns, `avg_aqi`, `avg_pm25`: **Decimal Number**
   Then **Close & Apply**.
4. **Build the model** (Model view): drag `dim_city[city_id]` onto `fact_readings[city_id]` and onto `daily_city[city_id]`. Both should be **one-to-many**, single direction, with `dim_city` as the "one" side.
5. **Sort the categories:** select `fact_readings[aqi_category]`, then in the **Column tools** tab choose **Sort by column > aqi_sort**. This puts Good, Moderate, Unhealthy... in the right order.
6. **Create the measures** (Home > New measure), one at a time:
   ```
   Avg AQI = AVERAGE(fact_readings[us_aqi])
   ```
   ```
   Max AQI = MAX(fact_readings[us_aqi])
   ```
   ```
   Latest Timestamp = MAX(fact_readings[ts])
   ```
   ```
   Latest AQI =
   VAR LastTs = MAX(fact_readings[ts])
   RETURN CALCULATE(AVERAGE(fact_readings[us_aqi]), fact_readings[ts] = LastTs)
   ```
   ```
   Unhealthy Hours = CALCULATE(COUNTROWS(fact_readings), fact_readings[us_aqi] > 100)
   ```
   ```
   % Unhealthy Hours = DIVIDE([Unhealthy Hours], COUNTROWS(fact_readings))
   ```
   ```
   Latest Category =
   SWITCH(TRUE(),
       [Latest AQI] <= 50,  "Good",
       [Latest AQI] <= 100, "Moderate",
       [Latest AQI] <= 150, "Unhealthy for Sensitive Groups",
       [Latest AQI] <= 200, "Unhealthy",
       [Latest AQI] <= 300, "Very Unhealthy",
       "Hazardous")
   ```
7. **Build the visuals** (one page, Report view):

   | Visual | Fields |
   |---|---|
   | 4 KPI cards | Latest AQI, Latest Category, % Unhealthy Hours, Max AQI |
   | Line chart | X: `fact_readings[reading_date]`, Y: Avg AQI, Legend: `dim_city[city]` |
   | Bar chart | Axis: `dim_city[city]`, Value: Avg AQI (sort descending) |
   | Matrix heatmap | Rows: `dim_city[city]`, Columns: `hour_of_day`, Values: Avg AQI (colour by value) |
   | 100% stacked bar | Axis: `dim_city[city]`, Legend: `aqi_category`, Value: count of rows |
   | Slicers | `dim_city[city]` and `reading_date` (Between) |
   | Map (optional) | Latitude/Longitude from `dim_city`, size by Avg AQI |

8. **Use the standard AQI colours** in the bar and matrix (Format > Conditional formatting > Rules): Good `#00E400`, Moderate `#F2C500`, Unhealthy for Sensitive Groups `#FF7E00`, Unhealthy `#FF0000`, Very Unhealthy `#8F3F97`, Hazardous `#7E0023`.
9. **Style it:** same rules as the Excel project (one font, light grey background, white panels, left-aligned titles, aligned grid, a footer with the source).
10. Save as `powerbi\Air_Quality_Dashboard.pbix`.

**Optional: make Power BI refresh from GitHub.** After step 3 of the GitHub session below, in Power BI choose **Transform Data > Advanced Editor** on `fact_readings` and replace its source with:
```
Csv.Document(Web.Contents("https://raw.githubusercontent.com/hudashaikk/air-quality-pipeline/main/powerbi/fact_readings.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv])
```
Do the same for the other two files. Then **Home > Refresh** pulls whatever the scheduled job last committed.

## Session 4: Publish and automate (1 hour)
1. **Screenshot** the dashboard (Win + Shift + S) and save it as `docs\screenshots\dashboard_overview.png`.
2. Fill in `docs\insights.md` and the README placeholders.
3. Create a **Public** repository on GitHub named `air-quality-pipeline` (no README, .gitignore or licence ticked).
4. In Command Prompt in the project folder:
   ```
   git init
   git add .
   git status
   ```
   Check that the list includes `data/air_quality.db`, the three CSV files in `powerbi/`, and `.github/workflows/update_data.yml`. Then:
   ```
   git commit -m "Add live air quality pipeline"
   git branch -M main
   git remote add origin https://github.com/hudashaikk/air-quality-pipeline.git
   git push -u origin main
   ```
   If you get a 403 error, remove the saved login (`cmdkey /delete:git:https://github.com`) and push again, signing in as `hudashaikk`.
5. **Run the automation once by hand:** on GitHub open the **Actions** tab, choose **Update air quality data**, and click **Run workflow**. After about a minute, a new commit named "Update air quality data" should appear in the repository.
6. If the workflow fails with a permissions error, go to **Settings > Actions > General > Workflow permissions** and choose **Read and write permissions**.

GitHub pauses scheduled workflows after 60 days with no repository activity. If that happens, re-enable it on the Actions tab.

## Common problems
| Problem | Fix |
|---|---|
| `ModuleNotFoundError: requests` | Run `python -m pip install -r requirements.txt` |
| A city fails every time | Check your internet connection; try again in a few minutes |
| Power BI shows dates as text | Set the column type to Date or Date/Time in Transform Data |
| Category chart is in alphabetical order | Use Sort by column > `aqi_sort` |
| `Latest AQI` shows the same value for every city | Put it in a visual grouped by `dim_city[city]`, not in a card with no filter |
| Workflow can't push | Set workflow permissions to read and write (step 6 above) |

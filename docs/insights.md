# Insights & Recommendations

Air quality for 10 Indian cities: hourly US AQI and pollutants from the Open-Meteo Air Quality API (CAMS model data).
**Period:** 8 Nov to 8 Dec 2026 (30 full days plus the hours up to 3 pm on 8 Dec), **7,360 hourly readings** (736 per city). Every city loaded successfully in the latest pipeline run (Q10).
All findings below come from `docs/query_results.txt` and the Power BI dashboard.

## Questions the project answers
1. Which cities have the worst air right now, and over the last week?
2. How much of the time is the air unhealthy in each city?
3. At what time of day is the air worst?
4. How much do conditions change from one day to the next?
5. Which pollutants dominate?

## Findings

**1. The air was unhealthy most of the time.**
Across the 10 cities, **238 of 300 city-days (79%)** had a daily average AQI above 100 (Q6). Even the cleanest city, Bengaluru, had 11 bad days out of 30. **Seven of the ten cities had no "Good" hours at all** in the 30 days (Q3).

**2. Delhi, Lucknow and Kolkata are in a class of their own.**
Over the last 7 days of data, Lucknow averaged **223.2**, Delhi **221.4** and Kolkata **207.1**, all in the "Very Unhealthy" range (Q2). Delhi had **99% of hours at Unhealthy or worse** (54.9% Very Unhealthy, 44.0% Unhealthy), and Lucknow had 94.5% (Q3). Bengaluru (68.3) and Chennai (84.9) were the cleanest.

**3. Mumbai is a surprise.**
Mumbai had a bad air day on **all 30 days** (Q6), spent 78.9% of hours at Unhealthy or worse (Q3), and hit a peak AQI of **262** in the last week (Q2), even though its average PM2.5 (65.2 µg/m³) is only about half of Delhi's (124.9). That suggests something besides fine particles is pushing its AQI up.

**4. Fine particles dominate everywhere.**
PM2.5 makes up **83% to 95% of PM10** in every city (Q9), so the particle pollution is mostly fine particles. Five cities averaged more than 60 µg/m³ of PM2.5 over the 30 days (Delhi 124.9, Lucknow 121.3, Kolkata 94.5, Mumbai 65.2, Jaipur 60.9). India's national 24-hour limit is 60 µg/m³, so this is a rough comparison, because those are 30-day averages.

**5. Pollution has a daily cycle, and the afternoon is cleanest.**
The AQI itself looks almost flat across the day (141 to 148, Q8), but raw PM2.5 shows a clear pattern: **50.3 µg/m³ in the afternoon versus 72.1 at night and 73.2 in the evening**, about 30% lower. For 8 of the 10 cities the worst hour by AQI falls between **5 pm and 7 pm** (Q4).

**6. Air quality can change dramatically from one day to the next.**
Daily averages swung by as much as **83 AQI points** in a day (Kolkata fell from 178.4 to 95.5 on 20 Nov), and Chennai dropped from 148.0 to 33.4 in two days (22 to 24 Nov) (Q5). Delhi's daily average stayed between 176 and 255 over its last 14 complete days (Q7). These swings are probably weather-driven, but this dataset has no weather data to confirm it.

## Recommendations
1. **Trigger health alerts on a rolling average,** for example when a city's 3-day rolling AQI passes 200, which Delhi, Lucknow and Kolkata did repeatedly.
2. **Schedule outdoor activity (school sports, exercise, commutes on foot) for the afternoon where possible.** PM2.5 is about 30% lower than at night or in the evening, and the worst AQI hours cluster around 5 to 7 pm.
3. **Focus on fine-particle sources** (for example vehicles, industry and burning), since fine particles are 83-95% of PM10. This data cannot identify sources, so it should be combined with emissions data.
4. **Investigate Mumbai separately.** Its AQI is high relative to its PM2.5, so check the ozone, NO2, SO2 and CO columns already in the pipeline.
5. **Add weather data** (wind, rain, temperature) to the pipeline to explain the large day-to-day swings.

## Pipeline notes
- The job runs twice a day through GitHub Actions and re-fetches the last 2 days, so late revisions overwrite older values (upsert on city + hour).
- Every run is logged per city in `pipeline_runs`, and one failing city does not stop the others.
- Tests run offline with fake API data (`python -m unittest discover -s tests`).

## Limitations
- The values are **model estimates (CAMS), not readings from physical monitoring stations**, so they can differ from official CPCB figures.
- The AQI is the **US AQI scale**, not India's national AQI. Open-Meteo calculates it inside the API, which includes averaging over past hours, so the AQI at a given hour can differ from that hour's PM2.5 (for example Delhi at 3 pm on 8 Dec: PM2.5 28.6 but AQI 136).
- Only **30 days of late autumn and early winter** are covered, so the results cannot be generalised to other seasons.
- The latest day (8 Dec) is partial, and is excluded from daily statistics.
- No city reached the "Hazardous" category in this period.

"""Offline tests: the API is replaced by fake data, so no internet is needed.
Run:  python -m unittest discover -s tests -v
"""
import sqlite3
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import fetch_aqi  # noqa: E402


def fake_payload(hours_back=72, hours_ahead=12, aqi_base=120):
    """Build an Open-Meteo style response around 'now' (India time)."""
    now = fetch_aqi.now_ist().replace(tzinfo=None, minute=0, second=0, microsecond=0)
    times = [(now + timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M")
             for h in range(-hours_back, hours_ahead + 1)]
    n = len(times)
    return {
        "hourly": {
            "time": times,
            "pm2_5": [50.0 + (i % 24) for i in range(n)],
            "pm10": [90.0 + (i % 24) for i in range(n)],
            "nitrogen_dioxide": [30.0] * n,
            "sulphur_dioxide": [10.0] * n,
            "ozone": [60.0] * n,
            "carbon_monoxide": [400.0] * n,
            "us_aqi": [aqi_base + (i % 24) for i in range(n)],
        }
    }


class ParseTests(unittest.TestCase):
    def test_future_hours_are_dropped(self):
        rows = fetch_aqi.parse_hourly(fake_payload(hours_back=5, hours_ahead=10))
        self.assertEqual(len(rows), 6)  # 5 hours back + the current hour

    def test_all_missing_rows_are_dropped(self):
        payload = fake_payload(hours_back=3, hours_ahead=0)
        for key in fetch_aqi.HOURLY_VARS:
            payload["hourly"][key][0] = None
        rows = fetch_aqi.parse_hourly(payload)
        self.assertEqual(len(rows), 3)  # 4 hours, first one had every value missing

    def test_aqi_is_whole_number(self):
        payload = fake_payload(hours_back=1, hours_ahead=0)
        payload["hourly"]["us_aqi"] = [101.6, 102.4]
        self.assertEqual([r[-1] for r in fetch_aqi.parse_hourly(payload)], [102, 102])


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "test.db"

    def tearDown(self):
        self.tmp.cleanup()

    def count(self, table):
        conn = sqlite3.connect(self.db)
        n = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        conn.close()
        return n

    def test_running_twice_does_not_duplicate(self):
        fetcher = lambda city, past_days: fake_payload()
        fetch_aqi.run(3, db_path=self.db, fetcher=fetcher, pause=0)
        first = self.count("readings")
        fetch_aqi.run(3, db_path=self.db, fetcher=fetcher, pause=0)
        self.assertEqual(first, self.count("readings"))
        self.assertGreater(first, 0)

    def test_one_failing_city_does_not_stop_the_rest(self):
        def fetcher(city, past_days):
            if city["city"] == "Delhi":
                raise RuntimeError("boom")
            return fake_payload()
        ok, failed = fetch_aqi.run(3, db_path=self.db, fetcher=fetcher, pause=0)
        self.assertEqual((ok, failed), (9, 1))
        conn = sqlite3.connect(self.db)
        status = conn.execute(
            "SELECT status FROM pipeline_runs WHERE city_id = 1").fetchone()[0]
        conn.close()
        self.assertEqual(status, "failed")

    def test_revised_values_overwrite_old_ones(self):
        fetch_aqi.run(3, db_path=self.db, fetcher=lambda c, p: fake_payload(aqi_base=100), pause=0)
        fetch_aqi.run(3, db_path=self.db, fetcher=lambda c, p: fake_payload(aqi_base=200), pause=0)
        conn = sqlite3.connect(self.db)
        low = conn.execute("SELECT MIN(us_aqi) FROM readings").fetchone()[0]
        conn.close()
        self.assertGreaterEqual(low, 200)


if __name__ == "__main__":
    unittest.main()

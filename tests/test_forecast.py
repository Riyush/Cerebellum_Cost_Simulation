import unittest
from unittest.mock import patch

from src.preview_test.projections import (
    cost_per_request, cumulative_totals, forecast, measured_usage, monthly_requests, sample_month,
)
from src.simulate_test.runner import run_test


class ForecastTests(unittest.TestCase):
    def test_monthly_cost_uses_unrounded_rate(self):
        volume = monthly_requests(2, 12, 30, 5, 45, 24, 30)
        unit = cost_per_request(149.4, 7, 0, 0.75, 0.375, 2.25)
        self.assertEqual(volume, 3_888_000)
        self.assertAlmostEqual(unit * 1000, 0.1278)
        monthly = forecast(volume, unit, 0, 20)[0]
        self.assertEqual(round(monthly["expected"], 2), 496.89)
        self.assertEqual(sample_month(volume, unit, 30)[-1]["spend"], monthly["expected"])

    def test_sample_month_preserves_totals_and_operating_days(self):
        unit = 0.0001278
        for operating_days in range(31):
            with self.subTest(operating_days=operating_days):
                volume = monthly_requests(2, 10, 30, 5, 60, 12, operating_days)
                days = sample_month(volume, unit, operating_days)
                self.assertEqual(len(days), 30)
                self.assertEqual(sum(day["requests"] > 0 for day in days), operating_days)
                self.assertAlmostEqual(sum(day["requests"] for day in days), volume)
                self.assertAlmostEqual(sum(day["cost"] for day in days), volume * unit)
                self.assertEqual(days[-1]["spend"], volume * unit)
                self.assertEqual(any(day["peak"] for day in days), operating_days > 1)
                previous = 0
                for day in days:
                    self.assertAlmostEqual(day["spend"] - previous, day["cost"])
                    previous = day["spend"]

    def test_sample_month_reprices_without_changing_daily_traffic(self):
        first = sample_month(300_000, 0.001, 30)
        second = sample_month(300_000, 0.002, 30)
        self.assertEqual(sum(bool(day["peak"]) for day in first), 3)
        for a, b in zip(first, second):
            self.assertEqual(a["requests"], b["requests"])
            self.assertEqual(a["spend"] * 2, b["spend"])
        self.assertFalse(any(day["peak"] for day in sample_month(0, 0.001, 30)))

    def test_cycle_includes_idle(self):
        volume = monthly_requests(2, 10, 30, 5, 60, 24, 30)
        self.assertAlmostEqual(volume, 110 * 30 * 86400 / 95)
        self.assertEqual(monthly_requests(2, 10, 30, 5, 60, 0, 30), 0)

    def test_usage_excludes_rejections_and_missing_counts(self):
        usage = measured_usage([
            dict(status=200, input_tokens=132, output_tokens=7, cached_tokens=96),
            dict(status=429, input_tokens=0, output_tokens=0),
            dict(status=200, input_tokens=100, output_tokens=None),
        ])
        self.assertEqual(usage.samples, 1)
        self.assertEqual(usage.cache_samples, 1)
        cost = cost_per_request(usage.input_tokens, usage.output_tokens, usage.cached_percent,
                                0.75, 0.375, 2.25)
        self.assertAlmostEqual(cost, 0.00007875, places=10)
        self.assertIsNone(cost_per_request(None, None, 0, 0.75, 0.375, 2.25))

    def test_growth_and_demand_range(self):
        months = forecast(1000, .01, 10, 20)
        self.assertEqual(len(months), 12)
        self.assertAlmostEqual(months[1]["expected"], 11)
        self.assertAlmostEqual(months[1]["low"], 8.8)
        self.assertAlmostEqual(months[1]["high"], 13.2)
        totals = cumulative_totals(months)
        self.assertAlmostEqual(totals[1]["expected"], 21)
        self.assertAlmostEqual(totals[1]["requests"], 2100)
        self.assertAlmostEqual(months[1]["expected"], 11)

    @patch("src.simulate_test.runner.time.sleep")
    @patch("src.simulate_test.sample_data.generate_json")
    @patch("requests.Session.post")
    def test_progress_preserves_schedule(self, post, generate, sleep):
        config = {
            "request_schema": {}, "output_schema": {},
            "workflow_profile": {"task": "test", "expected_outputs": "object"},
            "traffic_profile": {
                "idle_before_first_request_seconds": 60,
                "steady": {"duration_seconds": 30, "requests_per_second": 2},
                "spike": {"duration_seconds": 5, "requests_per_second": 10},
            },
        }
        generate.return_value = {"records": [{} for _ in range(10)]}
        post.return_value.status_code = 200
        post.return_value.json.return_value = {
            "choices": [{"message": {"content": "{}"}}],
            "usage": {"prompt_tokens": 132, "completion_tokens": 7,
                      "prompt_tokens_details": {"cached_tokens": 96}},
        }
        events = []
        rows = run_test(config, "test", "test", lambda *event: events.append(event))
        self.assertEqual(len(rows), 110)
        self.assertEqual(post.call_count, 110)
        self.assertEqual(rows[0]["scheduled_s"], 60)
        self.assertEqual(rows[60]["scheduled_s"], 90)
        self.assertAlmostEqual(rows[-1]["scheduled_s"], 94.9)
        self.assertEqual(measured_usage(rows).cached_tokens, 110 * 96)
        self.assertEqual(events[0], ("Preparing inputs", 0, 110))
        self.assertIn(("Preparing inputs", 10, 110), events)
        self.assertIn(("Idle", 59, 60), events)
        self.assertIn(("Steady", 29, 30), events)
        self.assertIn(("Spike", 4, 5), events)
        self.assertEqual(events[-1], ("Collecting responses", 110, 110))

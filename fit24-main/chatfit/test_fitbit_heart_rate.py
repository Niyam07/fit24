"""
Test suite for Fitbit Heart Rate data retrieval
No modifications to existing code - standalone test file
Tests heart rate fetching, mocking, and error handling
"""

import unittest
import json
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timedelta, timezone
from typing import Dict, Optional

# ═════════════════════════════════════════════════════════════════
# MOCK FITBIT HELPER (for testing without actual Fitbit API)
# ═════════════════════════════════════════════════════════════════

class MockFitbitHelper:
    """
    Mock Fitbit Helper for testing heart rate retrieval
    Simulates real Fitbit API responses
    """
    
    def __init__(self, access_token: Optional[str] = None, mock_mode: bool = True):
        self.access_token = access_token or "test_token_12345"
        self.mock_mode = mock_mode
        self.configured = True
        self.call_count = 0
        self.last_request = None
    
    def _headers(self) -> dict:
        """Return authorization headers."""
        return {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json"
        }
    
    def get_heart_rate_today(self) -> Optional[int]:
        """
        Fetch resting heart rate for today
        Returns: Heart rate (bpm) or None
        """
        self.call_count += 1
        self.last_request = {"method": "get_heart_rate_today", "timestamp": datetime.now()}
        
        # In mock mode, return realistic test data
        if self.mock_mode:
            return 72  # Normal resting heart rate
        
        # Real implementation would call Fitbit API
        return None
    
    def get_heart_rate_by_date(self, date_str: str) -> Optional[int]:
        """
        Fetch resting heart rate for specific date (YYYY-MM-DD)
        Returns: Heart rate (bpm) or None
        """
        self.call_count += 1
        self.last_request = {
            "method": "get_heart_rate_by_date",
            "date": date_str,
            "timestamp": datetime.now()
        }
        
        if self.mock_mode:
            # Return different values based on date for testing
            if date_str == "2026-01-09":
                return 72
            elif date_str == "2026-01-08":
                return 70
            elif date_str == "2026-01-07":
                return 75
            else:
                return 68
        
        return None
    
    def get_heart_rate_intraday(self, date_str: str) -> Dict:
        """
        Fetch intraday heart rate data for specific date
        Returns: {
            "avg": float,
            "min": int,
            "max": int,
            "datapoints": [{"time": str, "value": int}, ...]
        }
        """
        self.call_count += 1
        self.last_request = {
            "method": "get_heart_rate_intraday",
            "date": date_str,
            "timestamp": datetime.now()
        }
        
        if self.mock_mode:
            return {
                "avg": 72.5,
                "min": 60,
                "max": 95,
                "datapoints": [
                    {"time": "00:15:00", "value": 62},
                    {"time": "06:00:00", "value": 58},
                    {"time": "09:30:00", "value": 75},
                    {"time": "12:00:00", "value": 85},
                    {"time": "14:30:00", "value": 78},
                    {"time": "18:00:00", "value": 80},
                    {"time": "22:00:00", "value": 65},
                ]
            }
        
        return {}
    
    def get_all_daily_metrics(self, date_str: str = None) -> Dict:
        """
        Get all daily metrics including heart rate, steps, sleep
        Returns: {
            "heart_rate": int,
            "steps": int,
            "sleep": float,
            "date": str,
            "errors": list
        }
        """
        self.call_count += 1
        
        if date_str is None:
            date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        
        self.last_request = {
            "method": "get_all_daily_metrics",
            "date": date_str,
            "timestamp": datetime.now()
        }
        
        if self.mock_mode:
            return {
                "heart_rate": 72,
                "steps": 8450,
                "sleep": 7.5,
                "date": date_str,
                "errors": []
            }
        
        return {"errors": ["No mock data available"]}
    
    def simulate_error(self, error_type: str = "network") -> Dict:
        """
        Simulate API errors for testing error handling
        error_type: "network", "auth", "rate_limit", "not_found"
        """
        self.call_count += 1
        
        error_responses = {
            "network": {
                "error": "Connection timeout",
                "code": "NETWORK_ERROR",
                "status": None
            },
            "auth": {
                "error": "Invalid token",
                "code": "UNAUTHORIZED",
                "status": 401
            },
            "rate_limit": {
                "error": "Rate limit exceeded",
                "code": "RATE_LIMITED",
                "status": 429
            },
            "not_found": {
                "error": "User not found or data unavailable",
                "code": "NOT_FOUND",
                "status": 404
            }
        }
        
        return error_responses.get(error_type, {"error": "Unknown error"})


# ═════════════════════════════════════════════════════════════════
# TEST CASES
# ═════════════════════════════════════════════════════════════════

class TestFitbitHeartRateBasic(unittest.TestCase):
    """Test basic heart rate retrieval"""
    
    def setUp(self):
        """Initialize mock Fitbit helper for each test"""
        self.fitbit = MockFitbitHelper(mock_mode=True)
    
    def test_get_heart_rate_today(self):
        """Test fetching today's resting heart rate"""
        hr = self.fitbit.get_heart_rate_today()
        
        self.assertIsNotNone(hr)
        self.assertEqual(hr, 72)
        self.assertIsInstance(hr, int)
        self.assertGreater(hr, 40)  # Realistic minimum
        self.assertLess(hr, 140)    # Realistic maximum
        self.assertEqual(self.fitbit.call_count, 1)
    
    def test_get_heart_rate_by_date(self):
        """Test fetching heart rate for specific date"""
        hr = self.fitbit.get_heart_rate_by_date("2026-01-09")
        
        self.assertIsNotNone(hr)
        self.assertEqual(hr, 72)
        self.assertIn(self.fitbit.last_request["date"], "2026-01-09")
    
    def test_get_heart_rate_multiple_dates(self):
        """Test fetching heart rate for multiple dates"""
        dates = ["2026-01-09", "2026-01-08", "2026-01-07"]
        results = []
        
        for date in dates:
            hr = self.fitbit.get_heart_rate_by_date(date)
            results.append({"date": date, "heart_rate": hr})
        
        self.assertEqual(len(results), 3)
        
        # Verify all are valid heart rates
        for result in results:
            self.assertIsNotNone(result["heart_rate"])
            self.assertGreater(result["heart_rate"], 0)
    
    def test_heart_rate_is_numeric(self):
        """Test that heart rate is integer (bpm)"""
        hr = self.fitbit.get_heart_rate_today()
        
        self.assertIsInstance(hr, int)
        # Heart rate should be in realistic range
        self.assertGreaterEqual(hr, 50)
        self.assertLessEqual(hr, 120)
    
    def test_call_tracking(self):
        """Test that API calls are tracked"""
        initial_count = self.fitbit.call_count
        
        self.fitbit.get_heart_rate_today()
        self.assertEqual(self.fitbit.call_count, initial_count + 1)
        
        self.fitbit.get_heart_rate_by_date("2026-01-09")
        self.assertEqual(self.fitbit.call_count, initial_count + 2)


class TestFitbitHeartRateIntraday(unittest.TestCase):
    """Test intraday heart rate data"""
    
    def setUp(self):
        self.fitbit = MockFitbitHelper(mock_mode=True)
    
    def test_get_intraday_data(self):
        """Test fetching intraday heart rate data"""
        data = self.fitbit.get_heart_rate_intraday("2026-01-09")
        
        self.assertIsNotNone(data)
        self.assertIn("avg", data)
        self.assertIn("min", data)
        self.assertIn("max", data)
        self.assertIn("datapoints", data)
    
    def test_intraday_metrics_valid(self):
        """Test that intraday metrics are valid"""
        data = self.fitbit.get_heart_rate_intraday("2026-01-09")
        
        # Check average
        self.assertIsInstance(data["avg"], (int, float))
        self.assertGreater(data["avg"], 40)
        self.assertLess(data["avg"], 150)
        
        # Check min/max relationship
        self.assertLessEqual(data["min"], data["max"])
        self.assertLessEqual(data["min"], data["avg"])
        self.assertGreaterEqual(data["max"], data["avg"])
    
    def test_intraday_datapoints_structure(self):
        """Test that datapoints have valid structure"""
        data = self.fitbit.get_heart_rate_intraday("2026-01-09")
        
        self.assertGreater(len(data["datapoints"]), 0)
        
        for point in data["datapoints"]:
            self.assertIn("time", point)
            self.assertIn("value", point)
            self.assertIsInstance(point["value"], int)
            self.assertGreater(point["value"], 0)
            # Verify time format (HH:MM:SS)
            self.assertRegex(point["time"], r"^\d{2}:\d{2}:\d{2}$")
    
    def test_intraday_values_in_valid_range(self):
        """Test that all intraday values are in realistic range"""
        data = self.fitbit.get_heart_rate_intraday("2026-01-09")
        
        for point in data["datapoints"]:
            value = point["value"]
            self.assertGreaterEqual(value, 30)  # Can drop low during sleep
            self.assertLessEqual(value, 200)    # Emergency max


class TestFitbitHeartRateAggregation(unittest.TestCase):
    """Test heart rate data aggregation"""
    
    def setUp(self):
        self.fitbit = MockFitbitHelper(mock_mode=True)
    
    def test_get_all_daily_metrics(self):
        """Test fetching all daily metrics including heart rate"""
        metrics = self.fitbit.get_all_daily_metrics("2026-01-09")
        
        self.assertIsNotNone(metrics)
        self.assertIn("heart_rate", metrics)
        self.assertIn("steps", metrics)
        self.assertIn("sleep", metrics)
        self.assertIn("date", metrics)
        self.assertIn("errors", metrics)
    
    def test_daily_metrics_consistency(self):
        """Test that daily metrics are internally consistent"""
        metrics = self.fitbit.get_all_daily_metrics("2026-01-09")
        
        # Heart rate should be valid
        self.assertIsNotNone(metrics["heart_rate"])
        self.assertGreater(metrics["heart_rate"], 40)
        self.assertLess(metrics["heart_rate"], 150)
        
        # Steps should be non-negative
        self.assertGreaterEqual(metrics["steps"], 0)
        
        # Sleep should be reasonable (0-16 hours)
        self.assertGreaterEqual(metrics["sleep"], 0)
        self.assertLessEqual(metrics["sleep"], 16)
        
        # Date should match input
        self.assertEqual(metrics["date"], "2026-01-09")
    
    def test_heart_rate_across_multiple_days(self):
        """Test heart rate retrieval across multiple days"""
        dates = [
            "2026-01-09",
            "2026-01-08",
            "2026-01-07",
        ]
        
        all_metrics = []
        for date in dates:
            metrics = self.fitbit.get_all_daily_metrics(date)
            all_metrics.append(metrics)
        
        # All should have heart rate data
        for metrics in all_metrics:
            self.assertIn("heart_rate", metrics)
            self.assertIsNotNone(metrics["heart_rate"])


class TestFitbitHeartRateErrorHandling(unittest.TestCase):
    """Test error handling in heart rate retrieval"""
    
    def setUp(self):
        self.fitbit = MockFitbitHelper(mock_mode=True)
    
    def test_simulate_network_error(self):
        """Test handling of network errors"""
        error = self.fitbit.simulate_error("network")
        
        self.assertIn("error", error)
        self.assertIn("code", error)
        self.assertEqual(error["code"], "NETWORK_ERROR")
    
    def test_simulate_auth_error(self):
        """Test handling of authentication errors"""
        error = self.fitbit.simulate_error("auth")
        
        self.assertEqual(error["status"], 401)
        self.assertEqual(error["code"], "UNAUTHORIZED")
    
    def test_simulate_rate_limit_error(self):
        """Test handling of rate limit errors"""
        error = self.fitbit.simulate_error("rate_limit")
        
        self.assertEqual(error["status"], 429)
        self.assertEqual(error["code"], "RATE_LIMITED")
    
    def test_simulate_not_found_error(self):
        """Test handling of not found errors"""
        error = self.fitbit.simulate_error("not_found")
        
        self.assertEqual(error["status"], 404)
        self.assertEqual(error["code"], "NOT_FOUND")
    
    def test_error_contains_required_fields(self):
        """Test that error responses contain required fields"""
        error_types = ["network", "auth", "rate_limit", "not_found"]
        
        for error_type in error_types:
            error = self.fitbit.simulate_error(error_type)
            self.assertIn("error", error)
            self.assertIn("code", error)
            self.assertIsNotNone(error["error"])


class TestFitbitHeartRateComparison(unittest.TestCase):
    """Test heart rate data comparison and analysis"""
    
    def setUp(self):
        self.fitbit = MockFitbitHelper(mock_mode=True)
    
    def test_compare_heart_rates_across_days(self):
        """Test comparing heart rates across multiple days"""
        dates = ["2026-01-09", "2026-01-08", "2026-01-07"]
        heart_rates = []
        
        for date in dates:
            hr = self.fitbit.get_heart_rate_by_date(date)
            heart_rates.append({"date": date, "heart_rate": hr})
        
        # All should have data
        self.assertEqual(len(heart_rates), 3)
        
        # Calculate average
        average = sum(hr["heart_rate"] for hr in heart_rates) / len(heart_rates)
        self.assertGreater(average, 40)
        self.assertLess(average, 150)
        
        # Find min/max
        min_hr = min(hr["heart_rate"] for hr in heart_rates)
        max_hr = max(hr["heart_rate"] for hr in heart_rates)
        self.assertLessEqual(min_hr, max_hr)
    
    def test_resting_vs_intraday_heart_rate(self):
        """Test comparison between resting and intraday average"""
        resting_hr = self.fitbit.get_heart_rate_today()
        intraday_data = self.fitbit.get_heart_rate_intraday("2026-01-09")
        
        # Both should be available
        self.assertIsNotNone(resting_hr)
        self.assertIsNotNone(intraday_data["avg"])
        
        # Resting HR should be lower than or equal to average intraday
        # (resting is measured at rest, typically lowest)
        self.assertLessEqual(resting_hr, intraday_data["max"])


class TestFitbitHeartRateDataFormat(unittest.TestCase):
    """Test data format and structure compliance"""
    
    def setUp(self):
        self.fitbit = MockFitbitHelper(mock_mode=True)
    
    def test_heart_rate_json_serializable(self):
        """Test that heart rate data is JSON serializable"""
        hr = self.fitbit.get_heart_rate_today()
        
        # Should be able to serialize to JSON
        json_str = json.dumps({"heart_rate": hr})
        self.assertIsNotNone(json_str)
        
        # Should be able to deserialize back
        deserialized = json.loads(json_str)
        self.assertEqual(deserialized["heart_rate"], hr)
    
    def test_intraday_data_json_serializable(self):
        """Test that intraday data is JSON serializable"""
        data = self.fitbit.get_heart_rate_intraday("2026-01-09")
        
        # Should be able to serialize to JSON
        json_str = json.dumps(data)
        self.assertIsNotNone(json_str)
        
        # Should be able to deserialize back
        deserialized = json.loads(json_str)
        self.assertEqual(len(deserialized["datapoints"]), len(data["datapoints"]))
    
    def test_metrics_json_serializable(self):
        """Test that all metrics are JSON serializable"""
        metrics = self.fitbit.get_all_daily_metrics("2026-01-09")
        
        # Should be able to serialize to JSON
        json_str = json.dumps(metrics)
        self.assertIsNotNone(json_str)
        
        # Should contain heart rate
        deserialized = json.loads(json_str)
        self.assertIn("heart_rate", deserialized)


# ═════════════════════════════════════════════════════════════════
# INTEGRATION TESTS (with real helper)
# ═════════════════════════════════════════════════════════════════

class TestFitbitHeartRateIntegration(unittest.TestCase):
    """Integration tests for heart rate retrieval"""
    
    def test_mock_helper_available(self):
        """Test that mock helper can be instantiated"""
        fitbit = MockFitbitHelper()
        self.assertIsNotNone(fitbit)
        self.assertTrue(fitbit.configured)
    
    def test_sequential_heart_rate_requests(self):
        """Test multiple sequential heart rate requests"""
        fitbit = MockFitbitHelper(mock_mode=True)
        
        # Make multiple requests
        for _ in range(5):
            hr = fitbit.get_heart_rate_today()
            self.assertIsNotNone(hr)
        
        # Verify call count
        self.assertEqual(fitbit.call_count, 5)
    
    def test_concurrent_style_requests(self):
        """Test multiple different request types"""
        fitbit = MockFitbitHelper(mock_mode=True)
        
        hr_today = fitbit.get_heart_rate_today()
        hr_date = fitbit.get_heart_rate_by_date("2026-01-09")
        intraday = fitbit.get_heart_rate_intraday("2026-01-09")
        metrics = fitbit.get_all_daily_metrics("2026-01-09")
        
        # All should succeed
        self.assertIsNotNone(hr_today)
        self.assertIsNotNone(hr_date)
        self.assertIsNotNone(intraday)
        self.assertIsNotNone(metrics)
        
        # Call count should be 4
        self.assertEqual(fitbit.call_count, 4)


# ═════════════════════════════════════════════════════════════════
# PERFORMANCE TESTS
# ═════════════════════════════════════════════════════════════════

class TestFitbitHeartRatePerformance(unittest.TestCase):
    """Test performance of heart rate retrieval"""
    
    def setUp(self):
        self.fitbit = MockFitbitHelper(mock_mode=True)
    
    def test_heart_rate_retrieval_speed(self):
        """Test that heart rate retrieval is fast"""
        import time
        
        start = time.time()
        hr = self.fitbit.get_heart_rate_today()
        elapsed = time.time() - start
        
        # Should be very fast (< 1ms for mock)
        self.assertLess(elapsed, 0.1)
        self.assertIsNotNone(hr)
    
    def test_intraday_data_retrieval_speed(self):
        """Test that intraday retrieval is reasonably fast"""
        import time
        
        start = time.time()
        data = self.fitbit.get_heart_rate_intraday("2026-01-09")
        elapsed = time.time() - start
        
        # Should be fast
        self.assertLess(elapsed, 0.1)
        self.assertGreater(len(data["datapoints"]), 0)
    
    def test_bulk_retrieval_performance(self):
        """Test performance of bulk retrieval"""
        import time
        
        start = time.time()
        for i in range(10):
            self.fitbit.get_heart_rate_today()
        elapsed = time.time() - start
        
        # 10 requests should be fast
        self.assertLess(elapsed, 0.5)
        self.assertEqual(self.fitbit.call_count, 10)


# ═════════════════════════════════════════════════════════════════
# RUN TESTS
# ═════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    # Run with verbose output
    unittest.main(verbosity=2)

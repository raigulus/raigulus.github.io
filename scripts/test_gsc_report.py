"""Regression checks for search totals when no queries are disclosed."""
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from scripts.seo import gsc_tool as gsc


class SearchReportTest(unittest.TestCase):
    def test_hidden_queries_keep_property_totals(self):
        def fake(endpoint, token, method, data):
            self.assertEqual(data["dataState"], "final")
            self.assertEqual((date.fromisoformat(data["endDate"]) - date.fromisoformat(data["startDate"])).days, 6)
            if data.get("dimensions") == ["query"]:
                return {"responseAggregationType": "byProperty"}
            if data.get("dimensions") == ["page"]:
                return {"rows": [{"keys": ["/test/"], "clicks": 0, "impressions": 2}]}
            return {"rows": [{"clicks": 0, "impressions": 3}]}

        with tempfile.TemporaryDirectory() as folder, patch.object(gsc, "DATA", Path(folder)), patch.object(
            gsc, "get_gsc_credentials", return_value=True
        ), patch.object(gsc, "get_access_token", return_value="fixture"), patch.object(gsc, "gsc_request", fake):
            gsc.fetch_analytics(7)
            report = gsc.generate_report(gsc.load_cached_analytics(), Path(folder) / "report.md")
            self.assertIn("| Total Impressions | 3 |", report)
            self.assertIn("| /test/ | 0 | 2 |", report)
            self.assertIn("| Reported Queries | 0 |", report)

    def test_missing_credentials_do_not_report_zero(self):
        with patch.object(gsc, "get_gsc_credentials", return_value=None), self.assertRaises(RuntimeError):
            gsc.fetch_analytics(7)

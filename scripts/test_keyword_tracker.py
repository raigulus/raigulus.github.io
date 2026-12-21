"""Offline regression tests for the SEO keyword collection and reporting."""
import io
import json
import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from scripts.seo import keyword_tracker as tracker

CREDS = {"GSC_CLIENT_ID": "test-id", "GSC_CLIENT_SECRET": "secret-value",
         "GSC_REFRESH_TOKEN": "refresh-value"}
LEGACY = {"date": "2026-12-15T06:11:54", "results": [
    {"keyword": "division 2 DLC", "clicks": 0, "impressions": 0, "ctr": 0, "position": 0}]}


def response(payload):
    return io.BytesIO(json.dumps(payload).encode())


def row(clicks=2, impressions=20, ctr=.1, position=8, keys=None):
    result = dict(clicks=clicks, impressions=impressions, ctr=ctr, position=position)
    if keys is not None:
        result["keys"] = keys
    return result


def http_error(code):
    return HTTPError("https://example.invalid", code, "secret-value", {}, None)


class KeywordTrackerTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.history = self.root / "rankings-history.json"
        self.keywords = self.root / "tracked-keywords.json"
        self.reports = self.root / "reports"
        self.history.write_text(json.dumps({"snapshots": [LEGACY]}))
        self.keywords.write_text(json.dumps({"keywords": [{"keyword": "division 2 DLC"},
                                                           {"keyword": "division 2 build"}]}))
        self.original = self.history.read_bytes()
        mocks = [patch.object(tracker, "RANKINGS_HISTORY", self.history),
                 patch.object(tracker, "KEYWORDS_FILE", self.keywords),
                 patch.object(tracker, "REPORTS", self.reports),
                 patch.dict(os.environ, CREDS, clear=True),
                 patch.object(tracker, "query_window", return_value=("2026-12-12", "2026-12-18")),
                 patch.object(tracker.time, "sleep"),
                 patch.object(tracker.urllib.request, "urlopen")]
        for mock in mocks:
            result = mock.start()
            self.addCleanup(mock.stop)
        self.open = result

    def arrange(self, *results):
        self.open.side_effect = [response({"access_token": "access-value"}),
                                 response({"rows": [row(impressions=100, ctr=.02)]}), *results]

    def success(self):
        self.arrange(response({"rows": [row(keys=["division 2 dlc"])]}),
                     response({"responseAggregationType": "byProperty"}))
        tracker.track_rankings()
        return json.loads(self.history.read_text())["snapshots"][-1]

    def assert_failed_without_write(self):
        with self.assertRaises(tracker.CollectionError):
            tracker.track_rankings()
        self.assertEqual(self.history.read_bytes(), self.original)

    def test_success_and_empty_query_are_distinct(self):
        snapshot = self.success()
        self.assertEqual(snapshot["site_metrics"]["impressions"], 100)
        self.assertEqual(snapshot["schema_version"], 2)
        self.assertEqual(snapshot["results"][0]["status"], "ok")
        self.assertEqual(snapshot["results"][0]["impressions"], 20)
        self.assertEqual(snapshot["results"][1]["status"], "no_data")
        self.assertIsNone(snapshot["results"][1]["impressions"])
        self.assertIsNone(snapshot["results"][1]["position"])
        self.assertEqual(json.loads(self.history.read_text())["snapshots"][0], LEGACY)
        query = json.loads(self.open.call_args_list[2].args[0].data)
        self.assertEqual(query["type"], "web")
        self.assertEqual(query["dataState"], "final")
        self.assertEqual(query["dimensionFilterGroups"][0]["filters"][0],
                         {"dimension": "query", "operator": "equals", "expression": "division 2 dlc"})

    def test_explicit_zero_row(self):
        self.arrange(response({"rows": [row(0, 0, 0, 0, ["division 2 dlc"])]}),
                     response({"rows": []}))
        result = tracker.track_rankings()[0]
        self.assertEqual((result["status"], result["impressions"], result["position"]), ("ok", 0, None))

    def test_all_queries_absent_but_site_has_impressions(self):
        self.arrange(response({"rows": []}), response({"rows": []}))
        results = tracker.track_rankings()
        self.assertTrue(all(r["status"] == "no_data" and r["impressions"] is None for r in results))

    def test_missing_credentials(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assert_failed_without_write()
        self.open.assert_not_called()

    def test_oauth_http_failure(self):
        self.open.side_effect = http_error(400)
        self.assert_failed_without_write()
        self.assertEqual(self.open.call_count, 1)

    def test_oauth_missing_token(self):
        self.open.side_effect = [response({"token_type": "Bearer"})]
        self.assert_failed_without_write()

    def test_property_forbidden(self):
        self.open.side_effect = [response({"access_token": "access-value"}), http_error(403)]
        self.assert_failed_without_write()
        self.assertEqual(self.open.call_count, 2)

    def test_property_without_rows(self):
        self.open.side_effect = [response({"access_token": "access-value"}), response({"rows": []})]
        self.assert_failed_without_write()

    def test_partial_success_then_401_no_write(self):
        self.arrange(response({"rows": [row(keys=["division 2 dlc"])]}), http_error(401))
        self.assert_failed_without_write()

    def test_transient_retry_then_success(self):
        self.arrange(http_error(429), http_error(503), response({"rows": [row(keys=["division 2 dlc"])]}),
                     response({"rows": []}))
        tracker.track_rankings()
        self.assertEqual(self.open.call_count, 6)
        self.assertEqual(tracker.time.sleep.call_count, 2)

    def test_network_retry_exhaustion(self):
        self.arrange(URLError("secret-value"), TimeoutError(), http_error(503))
        self.assert_failed_without_write()
        self.assertEqual(tracker.time.sleep.call_count, 2)

    def test_malformed_json(self):
        self.arrange(io.BytesIO(b"not-json"))
        self.assert_failed_without_write()

    def test_malformed_metrics(self):
        self.arrange(response({"rows": [{"keys": ["division 2 dlc"], "clicks": 3}]}))
        self.assert_failed_without_write()

    def test_wrong_query_key(self):
        self.arrange(response({"rows": [row(keys=["some other query"])]}))
        self.assert_failed_without_write()

    def test_unexpected_payload(self):
        self.arrange(response({"unexpected": True}))
        self.assert_failed_without_write()

    def test_atomic_replace_failure(self):
        with patch.object(tracker.os, "replace", side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                tracker.save_rankings_history({"snapshots": []})
        self.assertEqual(self.history.read_bytes(), self.original)
        self.assertEqual(set(self.root.iterdir()), {self.history, self.keywords})

    def test_report_rejects_legacy_only(self):
        with self.assertRaises(tracker.CollectionError):
            tracker.generate_report()
        self.assertFalse(self.reports.exists())

    def test_report_handles_no_data_and_legacy(self):
        self.success()
        report = tracker.generate_report()
        self.assertIn("Unverified legacy snapshots excluded: 1", report)
        self.assertIn("division 2 build | no_data | N/A | N/A | N/A | N/A | N/A", report)
        self.assertIn("division 2 DLC | ok | 8.0 | 2 | 20 | 10.0% | N/A", report)

    def test_duplicate_window_replaces_only_verified(self):
        self.success()
        self.success()
        snapshots = json.loads(self.history.read_text())["snapshots"]
        self.assertEqual(len(snapshots), 2)
        self.assertEqual(snapshots[0], LEGACY)

    def test_comparison_no_false_change_from_missing_rows(self):
        self.success()
        tracker.query_window.return_value = ("2026-12-19", "2026-12-25")
        self.arrange(response({"rows": []}), response({"rows": [row(keys=["division 2 build"])]}))
        tracker.track_rankings()
        report = tracker.compare_weeks()
        self.assertIn("division 2 DLC | 8.0 | N/A | N/A", report)
        self.assertIn("division 2 build | N/A | 8.0 | N/A", report)

    def test_cli_failure_nonzero_and_no_secret_output(self):
        self.open.side_effect = http_error(400)
        with patch.object(tracker.sys, "argv", ["keyword_tracker.py", "track"]), \
                patch.object(tracker.sys, "stderr", new_callable=io.StringIO) as err:
            self.assertEqual(tracker.main(), 1)
            self.assertIn("HTTP 400", err.getvalue())
            self.assertNotIn("secret-value", err.getvalue())
        self.assertEqual(self.history.read_bytes(), self.original)


class WindowTests(unittest.TestCase):
    def test_exact_inclusive_window_and_pacific_date(self):
        now = datetime(2026, 12, 21, 1, 0, tzinfo=timezone.utc)
        self.assertEqual(tracker.query_window(7, now), ("2026-12-11", "2026-12-17"))
        self.assertEqual(tracker.query_window(1, now), ("2026-12-17", "2026-12-17"))

    def test_invalid_window(self):
        for days in (0, -1, 91):
            with self.subTest(days=days), self.assertRaises(tracker.CollectionError):
                tracker.query_window(days)


if __name__ == "__main__":
    unittest.main()

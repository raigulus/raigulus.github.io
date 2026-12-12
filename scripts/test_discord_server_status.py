import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, MagicMock
import discord_server_status as bot


class StatusTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "state.json"
        self.initial = dict(message_id=bot.MESSAGE, last_status="operational",
                            last_checked="2026-12-12 01:05 UTC")
        self.path.write_text(json.dumps(self.initial))
        self.data = dict(status="maintenance", last_checked="2026-12-12 02:05 UTC")
        self.http = self.enterContext(patch.object(bot.urllib.request, "urlopen"))
        self.enterContext(patch.dict(bot.os.environ, DISCORD_TOKEN="test"))

    def run_sync(self, reply=None):
        def response(data):
            result = MagicMock()
            result.__enter__.return_value.read.return_value = json.dumps(data).encode()
            return result
        self.http.side_effect = [response(self.data), response(reply)]
        bot.sync(self.path)

    def test_edit_and_skip_repeat(self):
        self.run_sync(dict(id=bot.MESSAGE, channel_id=bot.CHANNEL,
                           embeds=bot.embed(self.data, "maintenance", self.data["last_checked"])["embeds"]))
        req = self.http.call_args.args[0]
        self.assertEqual(req.get_method(), "PATCH")
        self.assertTrue(req.full_url.endswith("/messages/" + bot.MESSAGE))
        self.assertEqual(json.loads(self.path.read_text())["last_status"], "maintenance")
        self.http.reset_mock()
        self.run_sync()
        self.assertEqual(self.http.call_count, 1)

    def test_stale(self):
        self.data["last_checked"] = "2026-12-11 23:05 UTC"
        with self.assertRaises(ValueError):
            self.run_sync()
        self.assertEqual(self.http.call_count, 1)

    def test_wrong_message(self):
        with self.assertRaises(ValueError):
            self.run_sync({"id": "other"})
        self.assertEqual(json.loads(self.path.read_text()), self.initial)

    def test_missing_state(self):
        self.path.unlink()
        with self.assertRaises(FileNotFoundError):
            self.run_sync()
        self.http.assert_not_called()

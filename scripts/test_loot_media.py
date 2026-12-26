"""Check the deployed loot board against the channel archive."""
import json
import re
import runpy
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = runpy.run_path(str(ROOT / "scripts/update-escalation-data.py"))


class LootMedia(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.media = MODULE["loot_mission_media"](ROOT)

    def test_selection(self):
        for name, video in {
            "Camp White Oak": "a3GPprVwoqQ",
            "Grand Washington Hotel": "D2EGVGueNU0",
            "Roosevelt Island": "T-Vo7tP92-s",
            "DCD Headquarters": "o6EkKZIKrTc",
            "Air & Space Museum": "YmgA61X9ZO0",
            "Manning National Zoo": "hLUmHpLyYhg",
            "The Pentagon": "dtNy18blIRE",
            "DARPA Research Labs": "ekHjwNG_Nek",
        }.items():
            self.assertEqual(self.media[MODULE["mission_key"](name)]["video"], "https://youtu.be/" + video)
        self.assertIn("build_url", self.media["dcd headquarters"])
        self.assertNotIn("sarru backpack deep dive", self.media)

    def test_chapters(self):
        for name, start in {"pathway park": 2560, "the tombs": 5993,
                            "wall street": 19451, "liberty island": 29538}.items():
            entry = self.media[name]
            self.assertEqual(entry["url"], entry["video"])
            self.assertEqual(entry["video"], f"https://youtu.be/Xg-NuR9l9F8?t={start}")

    def test_rendered_media(self):
        html = (ROOT / "division-2/loot/index.html").read_text("utf8")
        config = json.loads(re.search(r"data-loot-board-config>(.*?)</script>", html, re.S)[1])
        self.assertEqual(config["missions"], self.media)
        for entry in self.media.values():
            video = entry["video"].split("/")[-1].split("?")[0]
            self.assertIn(video, entry["image"])
            self.assertTrue((ROOT / entry["image"].lstrip("/")).is_file())
            if entry["url"].startswith("/"):
                page = ROOT / entry["url"].strip("/") / "index.html"
                self.assertIn(video, page.read_text("utf8"))

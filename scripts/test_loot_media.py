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
        catalog = json.loads((ROOT / "assets/data/videos.json").read_text("utf8"))
        cls.catalog = [v for v in catalog if v.get("published_date", "") <= "2026-12-26"]
        cls.media = MODULE["loot_mission_media"](ROOT, cls.catalog)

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
        self.assertEqual(config["missions"], MODULE["loot_mission_media"](ROOT))
        self.assertEqual(config["missions"], json.loads((ROOT / "assets/data/loot-videos.json").read_text())["missions"])
        for entry in config["missions"].values():
            video = entry["video"].split("/")[-1].split("?")[0]
            self.assertIn(video, entry["image"])
            self.assertTrue((ROOT / entry["image"].lstrip("/")).is_file())
            if entry["url"].startswith("/"):
                page = ROOT / entry["url"].strip("/") / "index.html"
                self.assertIn(video, page.read_text("utf8"))

    def test_new_run(self):
        source = next(r for r in self.catalog if "NJKAdqm1i2I" in r["youtube_url"])
        new = dict(source, published_date="2027-01-01", title="Escalation T4",
                   summary="Solo at The Art Museum", cluster="escalation run", duration="900")
        for mission in ("The Art Museum", "Wall Street", "DCD Headquarters", "The Pentagon", "Manning National Zoo"):
            result = MODULE["loot_mission_media"](ROOT, [dict(new, summary=mission)] + self.catalog)
            self.assertIn("NJKAdqm1i2I", result[mission.lower()]["video"])
        lower = dict(new, title="Tier 10 DCD Headquarters", summary="")
        self.assertIn("o6EkKZIKrTc", MODULE["loot_mission_media"](ROOT, [lower] + self.catalog)["dcd headquarters"]["video"])

    def test_ambiguous_and_short(self):
        record = dict(title="Tier 4 Air & Space Museum", cluster="escalation run", duration="900")
        self.assertEqual(MODULE["detect_loot_run"](record), ("air and space museum", 4))
        for change in (dict(summary="and The Tombs"), dict(duration="59"), dict(cluster="live stream"),
                       dict(title="Tier 4"), dict(summary="Tier 10"), dict(game="gta")):
            self.assertIsNone(MODULE["detect_loot_run"]({**record, **change}))

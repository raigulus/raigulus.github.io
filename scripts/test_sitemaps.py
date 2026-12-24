"""Guard the generated sitemap files and the independent GSC sample."""
import unittest
from pathlib import Path
from collections import Counter
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
HOST = "https://raigulus.github.io/"


def locations(name):
    return [e.text for e in ET.parse(ROOT / name).iterfind(".//{*}loc")]


class SitemapTests(unittest.TestCase):
    def test_partition(self):
        children = locations("sitemap.xml")
        self.assertEqual(len(children), 3)
        pages = []
        for child in children:
            self.assertTrue(child.startswith(HOST + "sitemap-"))
            part = locations(child[len(HOST):])
            self.assertTrue(part)
            pages.extend(part)
        self.assertEqual(Counter(pages), Counter(locations("scripts/url-inventory.xml")))
        self.assertEqual(len(pages), len(set(pages)))
        for page in pages:
            self.assertTrue(page.startswith(HOST))
            path = ROOT / page[len(HOST):]
            self.assertTrue((path / "index.html" if page.endswith("/") else path).is_file(), page)

    def test_priority_pages(self):
        sample = locations("sitemap-guides.xml")
        self.assertTrue(set(sample) <= set(locations("scripts/url-inventory.xml")))
        for path in ("division-2/loot/", "division-2/reset/", "division-2/build-maker/", "destiny-2/lost-sector-tracker/"):
            self.assertIn(HOST + path, locations("sitemap-all.xml"))
            self.assertIn(HOST + path, sample)

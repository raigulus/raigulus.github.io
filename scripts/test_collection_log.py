from pathlib import Path
import re,unittest
root=Path(__file__).resolve().parents[1]

class TrackerTests(unittest.TestCase):
    def test_unique_record_keys(self):
        page=(root/'lore/collectibles/index.html').read_text(encoding='utf8')
        keys=re.findall(r'data-record="([^"]+)"',page)
        self.assertGreaterEqual(len(keys),701)
        self.assertEqual(len(keys),len(set(keys)))
        self.assertNotRegex(page,r'xxxxxx|noiconnoicon|Template:Comms|[A-Z]{4,} [A-Z]{4,}: ')

    def test_each_record_links_to_a_collection(self):
        page=(root/'lore/collectibles/index.html').read_text(encoding='utf8')
        for slug in re.findall(r'<a href="/lore/collectibles/([^/]+)/">Open collection notes',page):
            self.assertTrue((root/'lore/collectibles'/slug/'index.html').exists(),slug)

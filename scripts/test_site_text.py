import runpy,unittest
from pathlib import Path
from scripts.build_search_index import body_text
from scripts.humanize_copy import humanize


class SiteTextTest(unittest.TestCase):
    def test_backlink(self):
        parser = runpy.run_path(str(Path(__file__).parent / "seo/backlink_monitor.py"))["SiteLinks"]
        links = parser("https://example.org")
        links.feed("<p>raigulus.github.io</p>")
        self.assertFalse(links.found)
        links.feed('<a href="https://raigulus.github.io/division-2/">Guide</a>')
        self.assertTrue(links.found)

    def test_hidden_blocks(self):
        doc = "<main><script>hidden</script  ><style>styles</style ><p>Agent</p></main>"
        self.assertEqual(body_text(doc), "Agent")
        self.assertEqual(humanize(doc,"sample")[0],doc)

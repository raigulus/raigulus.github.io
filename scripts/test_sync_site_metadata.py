"""Regression tests for website icon repair and strict verification."""
import unittest

from scripts.sync_site_metadata import ICON_LINKS, missing_icon_links, sync_icons

STYLE = '<link rel="stylesheet" href="/assets/styles-critical.css">'


def page(head='', body=''):
    return '<html><head>' + STYLE + head + '</head><body>' + body + '</body></html>'


class SiteIconTests(unittest.TestCase):
    def test_new_noindex_follow_page(self):
        original = page('<meta name="robots" content="noindex,follow">')
        fixed, count = sync_icons(original)
        self.assertEqual(count, 2)
        self.assertIn('content="noindex,follow"', fixed)
        self.assertEqual(missing_icon_links(fixed), [])
        self.assertEqual(sync_icons(fixed), (fixed, 0))

    def test_custom_existing_icon_preserved(self):
        custom = "<LINK HREF='/custom.ico' REL='shortcut icon'>"
        fixed, count = sync_icons(page(custom))
        self.assertEqual(count, 1)
        self.assertIn(custom, fixed)
        self.assertNotIn(ICON_LINKS['icon'], fixed)
        self.assertIn(ICON_LINKS['apple-touch-icon'], fixed)

    def test_comments_and_body_are_not_head_links(self):
        original = page('<!-- ' + ICON_LINKS['icon'] + ' -->', ICON_LINKS['apple-touch-icon'])
        self.assertEqual(missing_icon_links(original), ['icon', 'apple-touch-icon'])
        self.assertEqual(sync_icons(original)[1], 2)

    def test_protect_redirects_and_unbranded_pages(self):
        for original in (page('<meta name="robots" content="noindex">'), '<html><head></head></html>'):
            self.assertEqual(sync_icons(original), (original, 0))

    def test_invalid_head_not_silently_accepted(self):
        original = '<html>' + STYLE + '</html>'
        self.assertEqual(sync_icons(original), (original, 0))
        self.assertEqual(missing_icon_links(original), ['icon', 'apple-touch-icon'])

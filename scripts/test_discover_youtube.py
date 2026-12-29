import unittest

from add_videos import update_video_details
from discover_youtube import channel_durations, description_chapters


class VideoMetadataTest(unittest.TestCase):
    def test_replays_stay_with_the_game(self):
        from add_videos import related_cards, resolve_summary
        current = dict(game="path-of-exile-2", cluster="live stream", mission="Day 6", url="/6/")
        pool = [current, dict(current, url="/5/", title="Day 5"),
                dict(current, game="division-2", url="/other/", title="Conflict"),
                dict(current, cluster="side activity", url="/clip/", title="Short clip")]
        cards = related_cards(current, pool)
        self.assertEqual(cards.count("<article"), 1)
        self.assertIn("Day 5", cards)
        self.assertIn("Path of Exile 2", resolve_summary(current))

    def test_short_url_and_intro(self):
        from check_video_seo import youtube_id
        from discover_youtube import clean_summary
        for path in ("shorts/KVlvh-RCkms?feature=share", "watch?v=KVlvh-RCkms&t=20", "live/KVlvh-RCkms"):
            self.assertEqual(youtube_id("https://www.youtube.com/" + path), "KVlvh-RCkms")
        for intro in ("Welcome back, Agents! 🧡", "Today's Loot: https://example.org/", "PvP [build / loadout]"):
            self.assertEqual(clean_summary(intro + "\n\nFull run here."), "Full run here.")

    def test_complete_title_sections_and_verified_mission(self):
        from discover_youtube import site_title, clean_mission
        cases = {
            "The Division 2 | Eagle Bearer + Exodus, No Proto Negotiator Build":
                "Eagle Bearer + Exodus, No Proto Negotiator Build",
            "GTA 3 Cipriani's Chauffeur Walkthrough | 4K PC, No Commentary":
                "GTA 3 Cipriani's Chauffeur Walkthrough",
            "DCD Headquarters Tier 4 Escalation with Bluescreen | The Division 2":
                "DCD Headquarters Tier 4 Escalation with Bluescreen",
            "Is This The Best Way To Use Chameleon? (Division 2 Tier 10 Duo Gameplay)":
                "Is This The Best Way To Use Chameleon?…",
            "Roosevelt Island Tier 4: 123 Kills, 0 Prototype Drops":
                "Roosevelt Island Tier 4: 123 Kills, 0 Prototype Drops",
        }
        for source, expected in cases.items():
            with self.subTest(source=source):
                self.assertEqual(site_title(source), expected)
                self.assertLessEqual(len(expected), 60)
        self.assertEqual(clean_mission("The Division 2 | Eagle Bearer + Exodus, No Proto Negotiator Build", "XBlqievcyCU"),
                         "American History Museum")

    def test_poe_replay_identity(self):
        from discover_youtube import site_title, detect_game, is_live_stream
        title = "Path of Exile 2 LIVE | Can My Deadeye Hit 50 Without Dying? (Day 6)"
        self.assertTrue(is_live_stream(title))
        self.assertFalse(is_live_stream(title, metadata={"live_status": "not_live"}))
        self.assertEqual(detect_game(title), "path-of-exile-2")
        self.assertIn("Day 6 | Can My Deadeye", site_title(title))
        self.assertLessEqual(len(site_title(title)), 60)
        self.assertFalse(is_live_stream("PoE 2 Live Events Explained"))

    def test_channel_duration_fallback_reads_only_duration_badges(self):
        def listing(video_id, badge):
            return {"lockupViewModel": {
                "contentId": video_id,
                "contentImage": {"thumbnailViewModel": {"overlays": [
                    {"thumbnailBottomOverlayViewModel": {"badges": [
                        {"thumbnailBadgeViewModel": {"text": badge}}
                    ]}}
                ]}},
            }}

        data = {"contents": [
            listing("5Dy4V069qD4", "1:59"),
            listing("qRfkeC8TTuI", "LIVE"),
            {"videoRenderer": {"videoId": "L8LPDSvY3kY", "lengthText": {"simpleText": "1:02:03"}}},
        ]}
        self.assertEqual(channel_durations(data), {"5Dy4V069qD4": 119, "L8LPDSvY3kY": 3723})

    def test_extracts_ordered_chapters(self):
        description = "Guide\n\n00:00 Intro\n00:21 First & Second\n1:02:03 - Finish\n\nhttps://example.com/"
        chapters = description_chapters(description, 3740)
        self.assertEqual(chapters, [
            {"start_time": 0, "title": "Intro"},
            {"start_time": 21, "title": "First & Second"},
            {"start_time": 3723, "title": "Finish"},
        ])

    def test_rejects_invalid_chapter_blocks(self):
        for description in (
            "00:20 Intro\n00:30 Middle\n00:40 Finish",
            "00:00 Intro\n00:25 Middle\n01:30 Finish",
            "00:00 Intro\n00:25 Middle\n00:25 Duplicate",
            "00:00 Intro\n00:04 Middle\n00:31 Finish",
        ):
            with self.subTest(description=description):
                self.assertEqual(description_chapters(description, 60), [])

    def test_refresh_is_idempotent_and_keeps_editorial_content(self):
        page = (
            '<script>{"@type":"VideoObject","uploadDate":"2026-12-08","embedUrl":"example"}</script>\n'
            '<nav>Previous mission</nav>\n'
            '        <h2>Video details</h2>\n'
            '        <tr><th>Duration</th><td>Not listed</td></tr>\n'
        )
        record = {"youtube_url": "https://www.youtube.com/watch?v=example"}
        chapters = [{"start_time": 0, "title": "Start & stop"}]
        updated = update_video_details(page, record, 74, chapters)
        self.assertIn('<nav>Previous mission</nav>', updated)
        self.assertIn('>1:14</td>', updated)
        self.assertIn('"duration":"PT74S"', updated)
        self.assertIn('t=0s">0:00 · Start &amp; stop', updated)
        self.assertEqual(record["duration"], "74")
        self.assertTrue(record["has_exact_chapters"])
        self.assertEqual(update_video_details(updated, record, 74, chapters), updated)
        self.assertEqual(update_video_details(updated, record, 0, None), updated)
        self.assertNotIn("Start &amp; stop", update_video_details(updated, record, 74, []))
        self.assertFalse(record["has_exact_chapters"])

    def test_refresh_keeps_editorial_chapters(self):
        page = (
            '        <h2>Chapters</h2>\n        <p>Editorial timestamps</p>\n'
            '        <h2>Video details</h2>\n'
            '        <tr><th>Duration</th><td>Not listed</td></tr>\n'
        )
        record = {"youtube_url": "https://www.youtube.com/watch?v=example", "has_exact_chapters": True}
        updated = update_video_details(page, record, 74, [{"start_time": 0, "title": "YouTube"}])
        self.assertIn("Editorial timestamps", updated)
        self.assertEqual(updated.count("<h2>Chapters</h2>"), 1)

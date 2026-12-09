#!/usr/bin/env python3
"""Regression tests for lore validation guardrails."""

from __future__ import annotations

import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import validate_lore as vl
from scripts.validate_lore import (
    ROOT,
    is_redirect_page,
    load_json,
    run_validation,
    site_inventory_warnings,
    validate_reading_order,
    validate_inventories,
    validate_records,
)


VOCABULARIES = load_json(ROOT / "content" / "lore" / "vocabularies.json")


def source():
    return {
        "id": "official-test-source",
        "title": "Official test source",
        "publisher": "Test Publisher",
        "source_type": "official-publisher",
        "scope": "franchise-lore",
        "accessed_date": "2026-07-18",
        "url": "https://example.com/source",
    }


def entry(entry_id="test-entry", slug="test-entry"):
    return {
        "schema_version": 2,
        "id": entry_id,
        "franchise": "tom-clancys-the-division",
        "continuity": "division-game-universe",
        "type": "person",
        "title": "Test Entry",
        "slug": slug,
        "section": "people",
        "summary": "A fixture used to test validation.",
        "canon_status": "game-canon",
        "connection_status": "not-applicable",
        "spoiler_level": "none",
        "claims": [
            {
                "id": "test-claim",
                "text": "A directly supported fixture claim.",
                "assessment": "confirmed",
                "source_ids": ["official-test-source"],
            }
        ],
        "sections": [
            {
                "heading": "Test section",
                "paragraphs": [
                    {"text": "Fixture prose.", "claim_ids": ["test-claim"]}
                ],
            }
        ],
        "relations": [],
        "verification": {
            "status": "source-reviewed",
            "last_reviewed": "2026-07-18",
            "human_reviewed": False,
            "notes": "Fixture only.",
        },
    }


class LoreRecordValidationTests(unittest.TestCase):
    def validate(self, entries):
        return validate_records([source()], entries, VOCABULARIES)[0]

    def test_valid_entry(self):
        self.assertEqual(self.validate([entry()]), [])

    def test_missing_source(self):
        record = entry()
        record["claims"][0]["source_ids"] = ["missing-source"]
        self.assertTrue(any("unknown source id" in item for item in self.validate([record])))

    def test_missing_claim_mapping(self):
        record = entry()
        record["sections"][0]["paragraphs"][0]["claim_ids"] = ["missing-claim"]
        self.assertTrue(any("unknown claim id" in item for item in self.validate([record])))

    def test_dangling_relation(self):
        record = entry()
        record["relations"] = [
            {"target_id": "missing-entry", "relationship": "appears-in"}
        ]
        self.assertTrue(any("unknown entry" in item for item in self.validate([record])))

    def test_duplicate_output_path(self):
        first = entry("first-entry", "same-slug")
        second = entry("second-entry", "same-slug")
        self.assertTrue(any("duplicate output path" in item for item in self.validate([first, second])))

    def test_invalid_publication_state(self):
        record = entry()
        record["verification"]["status"] = "published"
        self.assertTrue(any("requires human_reviewed=true" in item for item in self.validate([record])))

    def test_disputed_claim_is_explicitly_supported(self):
        record = entry()
        record["claims"][0]["assessment"] = "disputed"
        self.assertEqual(self.validate([record]), [])

    def test_forbidden_public_transcript_field(self):
        record = entry()
        record["full_transcript"] = "This must never enter the public record."
        self.assertTrue(any("forbidden public field" in item for item in self.validate([record])))

    def test_forbidden_public_download_field_is_rejected(self):
        record = entry()
        record["downloadUrl"] = "https://example.com/private-copy.epub"
        self.assertTrue(any("forbidden public field" in item for item in self.validate([record])))

    def test_public_claim_length_has_a_publication_limit(self):
        record = entry()
        record["claims"][0]["text"] = "A" * 601
        self.assertTrue(any("public publication limit" in item for item in self.validate([record])))

    def test_unofficial_copy_host_is_rejected(self):
        unsafe_source = source()
        unsafe_source["url"] = "https://mega.nz/file/example"
        errors, _ = validate_records([unsafe_source], [entry()], VOCABULARIES)
        self.assertTrue(any("prohibited file-sharing" in item for item in errors))

    def test_credential_like_query_parameter_is_rejected(self):
        unsafe_source = source()
        unsafe_source["url"] = "https://example.com/source?token=not-public"
        errors, _ = validate_records([unsafe_source], [entry()], VOCABULARIES)
        self.assertTrue(any("credential-like query" in item for item in errors))

    def test_relative_timeline_is_supported(self):
        record = entry()
        record["timeline"] = {
            "sequence": 10,
            "label": "After the outbreak",
            "precision": "relative",
            "source_ids": ["official-test-source"],
        }
        self.assertEqual(self.validate([record]), [])

    def test_timeline_requires_a_known_source(self):
        record = entry()
        record["timeline"] = {
            "sequence": 10,
            "label": "After the outbreak",
            "precision": "relative",
            "source_ids": ["missing-source"],
        }
        self.assertTrue(any("timeline: unknown source id" in item for item in self.validate([record])))


class ReadingOrderValidationTests(unittest.TestCase):
    def reading_order(self):
        return {
            "schema_version": 1,
            "title": "Test reading order",
            "description": "A source-led test reading order.",
            "eyebrow": "Test",
            "intro": "Test configuration only.",
            "groups": [
                {
                    "id": "test-stage",
                    "title": "Test stage",
                    "summary": "A validated test stage.",
                    "items": [
                        {
                            "id": "test-item",
                            "format": "Read",
                            "title": "Test work",
                            "spoiler_note": "No spoilers.",
                            "description": "A validated test item.",
                            "entry_ids": ["test-entry"],
                            "source_ids": ["official-test-source"],
                        }
                    ],
                }
            ],
        }

    def test_valid_reading_order(self):
        self.assertEqual(
            validate_reading_order(self.reading_order(), [source()], [entry()]), []
        )

    def test_reading_order_rejects_unknown_entry(self):
        reading_order = self.reading_order()
        reading_order["groups"][0]["items"][0]["entry_ids"] = ["missing-entry"]
        self.assertTrue(
            any(
                "unknown entry id" in item
                for item in validate_reading_order(reading_order, [source()], [entry()])
            )
        )


class LoreInventoryValidationTests(unittest.TestCase):
    def test_reconciled_inventory_requires_known_matching_total(self):
        inventory = {
            "schema_version": 1,
            "id": "test-inventory",
            "title": "Test Inventory",
            "game": "the-division-2",
            "inventory_status": "in-progress",
            "last_audited": "2026-07-18",
            "categories": [
                {
                    "id": "test-category",
                    "label": "Test category",
                    "expected_count": None,
                    "captured_count": 0,
                    "source_reviewed_count": 0,
                    "human_reviewed_count": 0,
                    "published_count": 0,
                    "status": "reconciled",
                    "notes": "Fixture only.",
                }
            ],
        }
        errors, _ = validate_inventories([inventory], VOCABULARIES)
        self.assertTrue(any("reconciled requires" in item for item in errors))

    def test_review_counts_cannot_exceed_capture_counts(self):
        inventory = {
            "schema_version": 1,
            "id": "test-inventory",
            "title": "Test Inventory",
            "game": "the-division-2",
            "inventory_status": "in-progress",
            "last_audited": "2026-07-18",
            "categories": [
                {
                    "id": "test-category",
                    "label": "Test category",
                    "expected_count": 1,
                    "captured_count": 0,
                    "source_reviewed_count": 1,
                    "human_reviewed_count": 0,
                    "published_count": 0,
                    "status": "in-progress",
                    "notes": "Fixture only.",
                }
            ],
        }
        errors, _ = validate_inventories([inventory], VOCABULARIES)
        self.assertTrue(any("counts must satisfy" in item for item in errors))


class SiteInventoryTests(unittest.TestCase):
    def test_meta_refresh_alias_is_not_a_canonical_video_page(self):
        markup = '<meta http-equiv="refresh" content="0; url=/replacement/">'
        self.assertTrue(is_redirect_page(markup))

    def test_current_meta_redirect_stub_is_recognized(self):
        markup = (
            '<meta name="redirect" '
            'content="https://raigulus.github.io/division-2/videos/target/">'
        )
        self.assertTrue(is_redirect_page(markup))

    def test_redirect_marker_with_reordered_attributes(self):
        markup = (
            '<meta content="https://raigulus.github.io/division-2/videos/target/" '
            'name="redirect">'
        )
        self.assertTrue(is_redirect_page(markup))

    def test_redirect_marker_with_single_quotes(self):
        markup = "<meta name='redirect' content='/division-2/videos/target/'>"
        self.assertTrue(is_redirect_page(markup))

    def test_redirect_marker_case_and_whitespace_variations(self):
        markup = '<META  NAME = "redirect"\n CONTENT = "/target/">'
        self.assertTrue(is_redirect_page(markup))

    def test_unquoted_redirect_value_is_recognized(self):
        self.assertTrue(is_redirect_page("<meta name=redirect content=/target/>"))

    def test_normal_page_is_not_treated_as_redirect(self):
        self.assertFalse(is_redirect_page("<html><head><title>Guide</title></head></html>"))

    def test_normal_shorts_page_is_not_treated_as_redirect(self):
        markup = (
            '<meta property="og:title" content="Division 2 #shorts">'
            '<script src="/assets/site.js" defer></script>'
        )
        self.assertFalse(is_redirect_page(markup))

    def test_unrelated_meta_tag_does_not_trigger_redirect(self):
        markup = (
            '<meta name="description" content="A guide about redirect mechanics">'
            '<meta property="og:type" content="video.other">'
        )
        self.assertFalse(is_redirect_page(markup))

    def test_similarly_named_meta_value_is_not_a_redirect(self):
        self.assertFalse(is_redirect_page('<meta name="redirector" content="/x/">'))


class StrictInventoryTests(unittest.TestCase):
    def test_genuine_missing_page_warning_and_redirect_stub_exclusion(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            videos = root / "division-2" / "videos"
            for slug, markup in (
                ("real-missing-page", "<html><title>Guide</title></html>"),
                (
                    "alias-stub",
                    '<meta name="redirect" '
                    'content="https://raigulus.github.io/division-2/videos/real-missing-page/">',
                ),
            ):
                page = videos / slug / "index.html"
                page.parent.mkdir(parents=True)
                page.write_text(markup, encoding="utf-8")
            data = root / "assets" / "data"
            data.mkdir(parents=True)
            (data / "videos.json").write_text("[]", encoding="utf-8")

            with patch.object(vl, "ROOT", root):
                warnings = site_inventory_warnings()

            joined = " ".join(warnings)
            self.assertIn("real-missing-page", joined)
            self.assertNotIn("alias-stub", joined)

    def test_video_routes_in_separate_archives(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for section in ("grand-theft-auto", "live-stream"):
                page = root / section / "videos" / "clip" / "index.html"
                page.parent.mkdir(parents=True)
                page.write_text("<html><title>Recording</title></html>", encoding="utf-8")
            data = root / "assets" / "data"
            data.mkdir(parents=True)
            (data / "videos.json").write_text(
                '[{"url":"https://raigulus.github.io/grand-theft-auto/videos/clip/"},'
                '{"url":"https://raigulus.github.io/division-2/videos/clip/"}]',
                encoding="utf-8",
            )
            with patch.object(vl, "ROOT", root):
                warnings = "\n".join(site_inventory_warnings())

            self.assertIn("absent from videos.json: /live-stream/videos/clip", warnings)
            self.assertIn("have no page: /division-2/videos/clip", warnings)
            self.assertNotIn("/grand-theft-auto/videos/clip", warnings)

    def test_strict_mode_promotes_inventory_warning_to_error(self):
        synthetic = "site inventory: synthetic drift"
        with patch.object(vl, "site_inventory_warnings", return_value=[synthetic]):
            _, _, strict_errors, strict_warnings = run_validation(strict_site_inventory=True)
        self.assertIn(synthetic, strict_errors)
        self.assertIn(synthetic, strict_warnings)

        with patch.object(vl, "site_inventory_warnings", return_value=[synthetic]):
            _, _, loose_errors, _ = run_validation(strict_site_inventory=False)
        self.assertNotIn(synthetic, loose_errors)


if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
"""Render and synchronize the navigation shared by Raigulus site pages."""

import argparse
import re
from html import escape
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
HEADER = re.compile(r'^[ \t]*<header class="site-header">.*?</header>[ \t]*', re.M | re.S)
EXCLUDED = {
    "diablo-4/world-boss-timer/embed/index.html",
    "googleedd4f0e0a030e72d.html",
}
NAVIGATION = (
    ("Home", "/", ()),
    ("Division 2", "/division-2/", (
        ("Division 2 Hub", "/division-2/"),
        ("Mission List", "/division-2/missions/"),
        ("Daily Loot", "/division-2/loot/"),
        ("Reset Times", "/division-2/reset/"),
        ("Build Maker", "/division-2/build-maker/"),
        ("Builds", "/division-2/builds/"),
        ("Patch Notes", "/division-2/patches/"),
        ("Server Status", "/division-2/server-status/"),
        ("Escalation", "/division-2/escalation/"),
        ("Legendary Missions", "/division-2/legendary/"),
        ("Manhunts", "/division-2/manhunts/"),
        ("Boss Guides", "/division-2/patches/#bosses"),
        ("Incursions & Raids", "/division-2/incursions-raids/"),
        ("Exotics", "/division-2/exotics/"),
        ("Dark Zone", "/division-2/dark-zone-surge/"),
        ("PvP", "/division-2/pvp/"),
    )),
    ("PoE 2", "/path-of-exile-2/", (
        ("Path of Exile 2 Hub", "/path-of-exile-2/"),
        ("Server Status", "/path-of-exile-2/server-status/"),
        ("League Countdown", "/path-of-exile-2/league/"),
        ("Patch Notes", "/path-of-exile-2/patch-notes/"),
        ("Twitch Drops", "/path-of-exile-2/twitch-drops/"),
        ("Boss Guides", "/path-of-exile-2/bosses/"),
        ("Builds", "/path-of-exile-2/builds/"),
        ("Currency", "/path-of-exile-2/currency/"),
        ("Playthrough", "/path-of-exile-2/journey/"),
    )),
    ("GTA III", "/grand-theft-auto/", ()),
    ("Diablo 4", "/diablo-4/", (
        ("Diablo 4 Hub", "/diablo-4/"),
        ("World Boss Timer", "/diablo-4/world-boss-timer/"),
        ("Helltide Schedule", "/diablo-4/helltide-schedule/"),
        ("Event Timer", "/diablo-4/event-timer/"),
    )),
    ("Destiny 2", "/destiny-2/", (
        ("Destiny 2 Hub", "/destiny-2/"),
        ("Lost Sector Tracker", "/destiny-2/lost-sector-tracker/"),
        ("Lost Sector Exotics", "/destiny-2/lost-sector-exotics/"),
    )),
    ("Lore", "/lore/", (
        ("Lore Hub", "/lore/"),
        ("Collectibles", "/lore/collectibles/"),
    )),
    ("About", "/about/", (
        ("About Raigulus", "/about/"),
        ("Discord", "/discord/"),
        ("YouTube", "https://www.youtube.com/@raigulus"),
    )),
)


def site_header():
    links = []
    for label, href, submenu in NAVIGATION:
        attributes = ""
        if submenu:
            panel = "site-submenu-" + href.strip("/")
            attributes = f' aria-controls="{panel}" aria-expanded="false"'
        links.append(f'      <a href="{href}"{attributes}>{label}</a>')
        if submenu:
            links.append(f'      <div class="submenu" id="{panel}" hidden>')
            links.extend(f'        <a href="{url}">{escape(text)}</a>' for text, url in submenu)
            links.append("      </div>")
    navigation = "\n".join(links)
    return f"""  <header class="site-header">
    <a class="brand" href="/">Raigulus</a>
    <nav aria-label="Main navigation">
{navigation}
    </nav>
    <button type="button" class="header-search-btn" data-search-open aria-label="Search the Raigulus archive" aria-haspopup="dialog">
      <svg viewBox="0 0 20 20" aria-hidden="true" focusable="false"><circle cx="9" cy="9" r="6"></circle><path d="M13.5 13.5 18 18"></path></svg>
      <span class="header-search-btn-text">Search</span>
    </button>
  </header>"""


def search_overlay():
    return '''<div class="site-search-overlay" id="site-search-overlay" role="dialog" aria-modal="true" aria-label="Search the Raigulus archive" hidden>
  <div class="site-search-panel">
    <div class="site-search-head">
      <input id="site-search-overlay-input" type="search" placeholder="Search guides, timers, lore, videos..." aria-label="Search query" autocomplete="off">
      <button type="button" class="site-search-close" data-search-close aria-label="Close search">&times;</button>
    </div>
    <p class="meta" id="site-search-overlay-status"></p>
    <div id="site-search-overlay-results" class="site-search-results"></div>
    <p class="meta site-search-footnote">Press <kbd>/</kbd> to open, <kbd>Esc</kbd> to close.</p>
  </div>
</div>'''


def synchronize(content):
    result, count = HEADER.subn(lambda _: site_header(), content, count=1)
    if not count:
        result, count = re.subn(r"(<body\b[^>]*>)(?=\s)", lambda match: match[0] + "\n" + site_header(), result, count=1)
        if not count:
            raise ValueError("Page has no body")
    if 'id="site-search-overlay"' not in result:
        result = result.replace("</body>", search_overlay() + "\n</body>", 1)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Report inconsistent pages without writing them.")
    args = parser.parse_args()
    changed = []
    total = 0
    for path in sorted(ROOT.rglob("*.html")):
        relative = path.relative_to(ROOT).as_posix()
        if relative in EXCLUDED or any(part.startswith(".") for part in path.relative_to(ROOT).parts):
            continue
        content = path.read_text(encoding="utf-8")
        if re.search(r'<meta\b[^>]*(?:http-equiv="refresh"|name="redirect")', content, re.I):
            continue
        total += 1
        updated = synchronize(content)
        if updated == content:
            continue
        changed.append(relative)
        if not args.check:
            path.write_text(updated, encoding="utf-8")
    print(f"Checked {total} page headers; {len(changed)} {'differ' if args.check else 'updated'}.")
    if args.check and changed:
        print("\n".join(changed))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Add new YouTube videos to the Raigulus site end-to-end.

Reads a spec file (JSON list) with editorial fields per video plus optional
yt-dlp metadata files, then updates:
  - assets/data/videos.json
  - division-2/videos/<slug>/index.html (new page per video)
  - division-2/index.html (card grid + both JSON-LD ItemLists + guide count)
  - index.html (ItemList JSON-LD + Latest Optimized Guides grid)
  - sitemap.txt, sitemap.xml, feed.xml

Usage:
    python3 scripts/add_videos.py new_videos.json
"""

from __future__ import annotations

import html
import json
import re
import sys
from urllib.parse import quote
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE_URL = "https://raigulus.github.io"
TODAY = datetime.now(timezone.utc).date().isoformat()

PLAYLISTS = {
    "escalation": (
        "PLG6L-oRdfdL-FWVfW-U3H6yARkbvk31B2",
        "The Division 2 Speedruns, Builds &amp; Experiments",
    ),
    "manhunt": (
        "PLG6L-oRdfdL9h6GIqo_I2F91J-gDIVujy",
        "The Division 2 Manhunts &amp; Boss Guides",
    ),
    "pvp": (
        "PLG6L-oRdfdL-qrkEEdqj8MeEtXSTgpdK2",
        "The Division 2 PvP &amp; Conflict Archive",
    ),
    "side": (
        "PLeivDSwrtKVI",
        "The Division 2 Side Activities &amp; Open World Runs",
    ),
    "gta": (
        "",
        "Grand Theft Auto",
    ),
    "live": (
        "",
        "Raigulus live streams",
    ),
}

HUB_LINKS = {
    "escalation run": [
        ("/division-2/escalation/", "Escalation loot and Tier 10 hub"),
        ("/division-2/loot/", "Loot today and farming hub"),
        ("/division-2/prototype-gear/", "Prototype gear and vendor hub"),
    ],
    "manhunt": [
        ("/division-2/manhunts/", "Manhunt weekly hub"),
        ("/division-2/patches/#bosses", "Boss guides hub"),
    ],
    "pvp/archive clip": [
        ("/division-2/pvp/", "Conflict PvP hub"),
    ],
    "side activity": [
        ("/division-2/loot/", "Loot today and farming hub"),
    ],
    "Grand Theft Auto": [
        ("/division-2/videos/", "All Raigulus gameplay videos"),
    ],
    "live stream": [
        ("/division-2/videos/", "All Raigulus gameplay videos"),
    ],
}

SECTION_TITLES = {
    "escalation run": "Escalation Run Walkthrough",
    "manhunt": "Manhunt Walkthrough",
    "pvp/archive clip": "Match Breakdown",
    "side activity": "Activity Walkthrough",
    "Grand Theft Auto": "Grand Theft Auto",
    "live stream": "Live Stream Archive",
}


def esc(value: str) -> str:
    return html.escape(str(value), quote=True)


MAX_TITLE_CHARS = 60  # Google truncates SERP titles around ~60 chars
LEGACY_SUMMARY_MARKERS = ("nostalgia reference",)


def check_title(title: str, slug: str) -> None:
    if len(title) > MAX_TITLE_CHARS:
        raise SystemExit(
            f"Title too long ({len(title)} chars, max {MAX_TITLE_CHARS}) for '{slug}':\n"
            f"  {title}\n"
            f"Shorten the title in the spec before adding this video."
        )


def default_summary(spec: dict) -> str:
    """Editorial fallback when a spec has no usable summary."""
    core = spec["mission"]
    cluster = spec["cluster"]
    if cluster == "pvp/archive clip":
        return f"{core} - archived The Division 2 Conflict PvP clip from Raigulus."
    if cluster == "escalation run":
        return f"{core} - Division 2 Escalation run with route notes and loot checks from Raigulus."
    if cluster == "manhunt":
        return f"{core} - Division 2 manhunt walkthrough covering objectives and route flow from Raigulus."
    if cluster == "raid/incursion":
        return f"{core} - Division 2 raid and incursion clear archive from Raigulus."
    if cluster == "side activity":
        return f"{core} - Division 2 open world activity run from Raigulus."
    if cluster == "Grand Theft Auto":
        return f"{core} - Grand Theft Auto gameplay from Raigulus."[:160]
    if cluster == "live stream":
        return f"{core} - Raigulus live stream archive from The Division 2."[:160]
    return f"{core} - The Division 2 gameplay archive from Raigulus."[:160]


def resolve_summary(spec: dict) -> str:
    summary = (spec.get("summary") or "").strip()
    if not summary or any(m in summary for m in LEGACY_SUMMARY_MARKERS):
        return default_summary(spec)
    return summary[:160]


def fmt_duration(seconds) -> str:
    if not seconds:
        return "Not listed"
    seconds = int(seconds)
    return f"{seconds // 60}:{seconds % 60:02d}"


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def dump_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Page rendering
# ---------------------------------------------------------------------------

def related_cards(record: dict, records: list[dict], exclude_self=True) -> str:
    cluster = record["cluster"]
    pool = [
        r for r in records
        if r.get("cluster") == cluster and (not exclude_self or r.get("url") != record.get("url"))
    ]
    if len(pool) < 3:
        extra = [r for r in records if r.get("url") not in {p.get("url") for p in pool}]
        pool += extra[: 3 - len(pool)]
    pool = sorted(pool, key=lambda r: r.get("published_date", ""), reverse=True)[:3]
    cards = []
    for rel in pool:
        vid = rel.get("youtube_url", "").split("v=")[-1]
        short = rel.get("mission", "?").split(" Y8S")[0].split(" Week")[0][:28]
        search_blob = " ".join([
            rel.get("title", ""), rel.get("summary", ""), rel.get("mission", ""), rel.get("cluster", ""),
            rel.get("difficulty", ""), rel.get("target", ""), *rel.get("tags", []),
        ])
        search_blob = esc(search_blob.replace("'", "&#x27;"))
        thumb_dir = ROOT / "assets" / "img" / "yt"
        hq = f"{vid}-hqdefault.jpg"
        mq = f"{vid}-mqdefault.jpg"
        if (thumb_dir / hq).exists():
            srcset = (f'\n         srcset="/assets/img/yt/{mq} 320w, /assets/img/yt/{hq} 480w"' if (thumb_dir / mq).exists() else "")
            thumb = (f'\n    <img src="/assets/img/yt/{hq}"{srcset}\n'
                     f'         sizes="(max-width:640px) 92vw, (max-width:1100px) 46vw, 300px"\n'
                     f'         alt="{esc(rel.get("title", ""))} thumbnail" loading="lazy" decoding="async">')
        else:
            thumb = ""
        cards.append(f'''<article class="video-card" data-c="special" data-search-card data-search="{search_blob}">
  <a class="thumb" href="{rel.get('url', '#')}">
    <span class="thumb-ph">{esc(short)}</span>{thumb}
  </a>
  <div class="card-body">
    <p class="eyebrow">{esc(rel.get('cluster', ''))}</p>
    <h2><a href="{rel.get('url', '#')}">{esc(rel.get('title', ''))}</a></h2>
    <p>{esc(rel.get('summary', ''))}</p>
    <p class="meta"><time datetime="{rel.get('published_date', '')}">{rel.get('published_date', '')}</time> <span>/</span> {esc(rel.get('mission', ''))}</p>
  </div>
</article>''')
    return "<div class=\"grid\">" + "\n".join(cards) + "</div>"


def other_versions(record: dict, records: list[dict]) -> str:
    same = [
        r for r in records
        if r.get("mission") == record.get("mission") and r.get("url") != record.get("url")
    ]
    if not same:
        return ""
    items = "\n".join(
        f'<li><a href="{r.get("url", "#")}">{esc(r.get("title", ""))}</a></li>' for r in same
    )
    return f'        <h2>Other Versions of This Mission</h2>\n        <ul class="link-list">{items}</ul>\n'


def faq_items(record: dict) -> list[tuple[str, str]]:
    diff = record.get("difficulty") or "the labeled difficulty"
    if record.get("cluster") in ("Grand Theft Auto", "live stream"):
        return []
    return [
        (
            f"What does this {record['mission']} video cover?",
            f"It covers the embedded Raigulus run for {record['mission']}, including route flow, objectives, combat pacing, and visible loot checks where possible.",
        ),
        (
            "What difficulty or variant is shown?",
            f"The page labels the run as {diff}. Check the embedded video for the exact pacing and encounter flow.",
        ),
        (
            "Is this a no commentary guide?",
            "The upload is labeled as gameplay. If commentary or archive context is present, the page describes it instead of forcing it into a no-commentary format.",
        ),
        (
            "Does this video guarantee loot drops or collectibles?",
            "No. The page only mentions loot checks or drops when they are visible in the video, and it does not claim all caches, all collectibles, or guaranteed rewards.",
        ),
        (
            "Can I use this route solo?",
            "Yes, it can be used as a solo route reference, but your build and difficulty setting still matter.",
        ),
    ]


def render_page(record: dict, records: list[dict]) -> str:
    vid = record["youtube_url"].split("v=")[-1]
    slug_url = record["url"]
    canonical = slug_url
    keywords = record["tags"]
    pl_id, pl_name = PLAYLISTS[record["_playlist"]]
    playlist_url = f"https://www.youtube.com/playlist?list={pl_id}" if pl_id else "https://www.youtube.com/@raigulus/videos"
    if record.get("cluster") in ("Grand Theft Auto", "live stream"):
        about_title = "About this stream" if record.get("cluster") == "live stream" else "About this video"
        about_kind = "live stream archive" if record.get("cluster") == "live stream" else "video recording"
        game_notes = f"""        <h2>{about_title}</h2>
        <p>{esc(record['_summary'])}</p>
        <p>Published {esc(record['published_date'])}. This is a {about_kind}, not a written guide; watch the full video on YouTube below.</p>
"""
    else:
        game_notes = f"""        <h2>Overview</h2>
        <p>This Raigulus gameplay recording follows {esc(record['mission'])} through the opening route, objective order, encounter context, and loot checks visible in the run.</p>
        <p>The embedded Raigulus video is the primary reference for the route, timing, build context, and results shown on this page.</p>
        <h2>Walkthrough Notes</h2>
        <ol>
          <li>Use the embedded run for the opening route and first objective timing.</li>
          <li>Follow the encounter sequence shown before committing to exposed objectives or interaction prompts.</li>
          <li>Use the visible cover positions and line-of-sight breaks as reference when enemy waves stack around doors, balconies, or objective props.</li>
          <li>Use the YouTube timeline to jump between the main objective, boss section, or final encounter.</li>
        </ol>
        <h2>Boss and Objective Notes</h2>
        <p>Use the boss section of the embedded video for exact positioning and timing. The written page avoids naming boss mechanics that are not verified from the current run.</p>
        <h2>Collectibles &amp; Secrets</h2>
        <p>Loot checks are included where possible in the run. This page does not claim all SHD caches, collectibles, hidden rooms, or named drops unless the video title or description explicitly says so.</p>
"""
    hub_links = HUB_LINKS[record["cluster"]]
    section_title = SECTION_TITLES[record["cluster"]]
    faq = faq_items(record)

    faq_json = ",".join(
        '{"@type":"Question","name":"%s","acceptedAnswer":{"@type":"Answer","text":"%s"}}'
        % (esc(q).replace("'", "\\u0027"), esc(a).replace("'", "\\u0027"))
        for q, a in faq
    )
    duration_seconds = int(record.get("_duration_seconds") or 0)
    duration_ld = f'"duration":"PT{duration_seconds}S",' if duration_seconds > 0 else ""
    video_ld = (
        '{"@context":"https://schema.org","@type":"VideoObject","name":"%s","description":"%s",'
        '"thumbnailUrl":["https://i.ytimg.com/vi/%s/hqdefault.jpg"],"uploadDate":"%s",%s'
        '"embedUrl":"https://www.youtube.com/embed/%s",'
        '"keywords":[%s],"author":{"@type":"Person","name":"Raigulus","url":"https://raigulus.github.io",'
        '"sameAs":["https://www.youtube.com/@raigulus","https://www.instagram.com/raigulus/","https://www.facebook.com/raigulus/"]},'
        '"creator":{"@type":"Organization","name":"Raigulus","url":"https://raigulus.github.io/"},'
        '"publisher":{"@type":"Organization","name":"Raigulus","url":"https://raigulus.github.io",'
        '"sameAs":["https://www.youtube.com/@raigulus","https://www.instagram.com/raigulus/","https://www.facebook.com/raigulus/"]}}'
    ) % (
        esc(record["title"]).replace("'", "\\u0027"), esc(record["_summary"]).replace("'", "\\u0027"),
        vid, record["published_date"] + "T00:00:00+00:00", duration_ld, vid,
        ",".join('"%s"' % esc(k).replace("'", "\\u0027") for k in keywords),
    )
    breadcrumb_ld = (
        '{"@context":"https://schema.org","@type":"BreadcrumbList","itemListElement":'
        '[{"@type":"ListItem","position":1,"name":"Home","item":"https://raigulus.github.io/"},'
        '{"@type":"ListItem","position":2,"name":"The Division 2","item":"https://raigulus.github.io/division-2/"},'
        '{"@type":"ListItem","position":3,"name":"%s","item":"%s"}]}'
    ) % (esc(record["title"]).replace("'", "\\u0027"), canonical)

    alt_text = esc(f"Video thumbnail: {record['title']}. {record['_summary']}"[:200])
    hub_html = " ".join(f'<a href="{h}">{label}</a>' for h, label in hub_links)
    pills = "\n".join(
        '<li><a class="tag-chip" href="/division-2/?tag=%s" rel="nofollow">%s</a></li>'
        % (esc(t).replace(" ", "%20"), esc(t))
        for t in keywords
    )
    faq_dl = "\n".join(f"<dt>{esc(q)}</dt><dd>{esc(a)}</dd>" for q, a in faq)
    faq_ld = (
        '{"@context":"https://schema.org","@type":"FAQPage","url":"%s","mainEntity":[%s]}'
        % (canonical, faq_json)
    )
    is_gameplay = record.get("cluster") in ("Grand Theft Auto", "live stream")
    is_live = record.get("cluster") == "live stream"
    summary_title = "Stream notes" if is_live else ("Video description" if is_gameplay else "Guide Summary")
    facts_title = "Stream details" if is_live else ("Video details" if is_gameplay else "Guide Facts")
    related_title = "More live streams" if is_live else ("More Grand Theft Auto videos" if is_gameplay else "Related Guides")
    heading_suffix = "" if is_gameplay else f" - {section_title}"
    faq_html = "" if is_gameplay else f'        <h2>FAQ</h2>\n        <dl class="faq-list">{faq_dl}</dl>\n'
    faq_script = "" if is_gameplay else f'    <script type="application/ld+json">{faq_ld}</script>\n'

    return f'''<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="referrer" content="strict-origin-when-cross-origin">
  <meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self' https://www.googletagmanager.com https://www.google-analytics.com https://web3forms.com https://js.hcaptcha.com https://giscus.app; style-src 'self' 'unsafe-inline' https://giscus.app; img-src 'self' https: data:; connect-src 'self' https://www.google-analytics.com https://region1.google-analytics.com https://www.googletagmanager.com https://api.web3forms.com https://giscus.app; frame-src 'self' https://www.youtube-nocookie.com https://www.youtube.com https://giscus.app https://discord.com https://hcaptcha.com https://*.hcaptcha.com; font-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self' https://api.web3forms.com; upgrade-insecure-requests">
  <meta name="theme-color" content="#0b0d11">
  <title>{esc(record['title'])}</title>
  <meta name="description" content="{esc(record['_summary'])}">
  <meta name="blogarama-site-verification" content="blogarama-e6104966-f8b0-49ea-803a-101ddc0264b6">
  <link rel="canonical" href="{canonical}">
  <link rel="alternate" type="application/rss+xml" title="Raigulus Division 2 video feed" href="https://raigulus.github.io/feed.xml">
  <meta property="og:title" content="{esc(record['title'])}">
  <meta property="og:description" content="{esc(record['_summary'])}">
  <meta property="og:type" content="video.other">
  <meta property="og:url" content="{slug_url}">
  <meta name="twitter:card" content="summary_large_image">
  <meta property="og:image" content="https://raigulus.github.io/assets/img/yt/{vid}-hqdefault.jpg">
  <meta property="og:video" content="https://www.youtube.com/embed/{vid}">
  <meta property="og:video:secure_url" content="https://www.youtube.com/embed/{vid}">
  <meta property="og:video:type" content="text/html">
  <meta property="og:video:width" content="1280">
  <meta property="og:video:height" content="720">
  <meta name="twitter:image" content="https://raigulus.github.io/assets/img/yt/{vid}-hqdefault.jpg">
  <link rel="preload" as="font" type="font/woff2" crossorigin href="/assets/fonts/barlow-condensed-700-latin.woff2">
  <link rel="preload" as="font" type="font/woff2" crossorigin href="/assets/fonts/barlow-condensed-500-latin.woff2">
    <link rel="preload" as="font" type="font/woff2" crossorigin href="/assets/fonts/inter-400-latin.woff2">
  <link rel="icon" href="/favicon.ico" sizes="any">
  <link rel="apple-touch-icon" href="/apple-touch-icon.png">
  <script src="/assets/theme.js"></script>
  <link rel="stylesheet" href="/assets/styles-critical.css">
  <link rel="stylesheet" href="/assets/styles-deferred.css" media="print" data-defer-css>
  <noscript><link rel="stylesheet" href="/assets/styles-deferred.css"></noscript>
  <script src="/assets/search.js" defer></script>
  <script src="/assets/site.js" defer></script>
  <script src="/assets/video-player.js" defer></script>
  <script src="/assets/live-loot.js" defer></script>
  <script src="/assets/analytics-consent.js" defer></script>
  <script src="/assets/click-tracker.js" defer></script>
  <script type="application/ld+json">{video_ld}</script>
<script type="application/ld+json">{breadcrumb_ld}</script>
{faq_script}</head>
<body>
  <header class="site-header">
    <a class="brand" href="/">Raigulus</a>
    <nav>
      <a href="/division-2/">Division 2</a>
      <a href="/division-2/builds/">Builds</a>
      <a href="/division-2/build-maker/">Build Maker</a>
      <a href="/division-2/loot/">Loot</a>
      <a href="/division-2/server-status/">Server Status</a>
      <a href="/division-2/patches/">Patches</a>
      <a href="/division-2/missions/">Missions</a>
      <a href="/division-2/escalation/">Escalation</a>
      <a href="/division-2/dark-zone-surge/">Dark Zone</a>
      <a href="/division-2/manhunts/">Manhunts</a>
      <a href="/division-2/patches/#bosses">Bosses</a>
      <a href="/division-2/incursions-raids/">Incursions &amp; Raids</a>
      <a href="/division-2/pvp/">PvP</a>
      <a href="/lore/">Lore</a>
      <a href="/about/">About</a>
      <a href="/discord/">Discord</a>
      <a href="https://www.youtube.com/@raigulus">YouTube</a>
    </nav>
    <button type="button" class="header-search-btn" data-search-open aria-label="Search the Raigulus archive" aria-haspopup="dialog"><svg viewBox="0 0 20 20" aria-hidden="true" focusable="false"><circle cx="9" cy="9" r="6"></circle><path d="M13.5 13.5 18 18"></path></svg><span class="header-search-btn-text">Search</span></button>
  </header>
  <main>
    <section class="section">
      <div class="content">
        <nav class="breadcrumbs" aria-label="Breadcrumb"><a href="/">Home</a> / <a href="/division-2/">The Division 2</a> / <a href="/division-2/?q={esc(quote(record['mission'], safe=''))}">{esc(record['mission'])}</a> / <span>{esc(record['title'])}</span></nav>
        <p class="eyebrow">{esc(record['cluster'])}</p>
        <h1>{esc(record['title'])}</h1>
        <p>{esc(record['_summary'])}</p>
        <div class="watch video-facade" data-video-id="{vid}" data-video-title="{esc(record['title'])}">
          <button class="video-facade-button" type="button" aria-label="Play video: {esc(record['title'])}">
            <img src="/assets/img/yt/{vid}-hqdefault.jpg" alt="{alt_text}" width="480" height="360" decoding="async" fetchpriority="high">
            <span class="video-facade-play" aria-hidden="true"></span>
            <span class="video-facade-label">Play video</span>
          </button>
          <noscript><a class="video-facade-fallback" href="https://www.youtube.com/watch?v={vid}">Watch {esc(record['title'])} on YouTube</a></noscript>
        </div>
        <h2>{summary_title}</h2>
        <p>{esc(record['_guide_summary'])}</p>
        <p>{hub_html}</p>
        <h2>{facts_title}</h2>
        <table class="facts">
          <tr><th>Mission</th><td>{esc(record['mission'])}</td></tr>
          <tr><th>Content type</th><td>{esc(record['cluster'])}</td></tr>
          <tr><th>Difficulty/variant</th><td>{esc(record.get('difficulty') or 'Gameplay')}</td></tr>
          <tr><th>Duration</th><td>{fmt_duration(record.get('_duration_seconds'))}</td></tr>
          <tr><th>Published</th><td>{record['published_date']}</td></tr>
          <tr><th>Page last checked</th><td>{record.get('page_last_checked') or TODAY}</td></tr>
          <tr><th>Playlist</th><td><a href="{playlist_url}">{pl_name}</a></td></tr>
          <tr><th>YouTube</th><td><a href="https://www.youtube.com/watch?v={vid}">Watch on YouTube</a></td></tr>
        </table>

{other_versions(record, records)}
        <h2>{esc(record['mission'])}{heading_suffix}</h2>
{game_notes}
{faq_html}
        <h2>Search Tags</h2>
        <ul class="pill-list">{pills}</ul>
        <h2>{related_title}</h2>
        {related_cards(record, records)}
        <div class="feedback" data-feedback>
          <p><strong>Was this guide helpful?</strong> <button type="button" data-feedback-yes>👍 Yes</button> <button type="button" data-feedback-no>👎 No</button></p>
          <p class="meta">Discuss this guide with other players on <a href="https://discord.gg/xj8jnS3Gkh">Discord</a> or <a href="/feedback/">send feedback</a>.</p>
        </div>
        <script src="/assets/feedback-handler.js" defer></script>
      </div>
    </section>
    <section class="section">
      <div class="content">
        <h2>Comments</h2>
        <button type="button" class="giscus-facade-button" data-giscus-facade>Load comments</button>
      </div>
    </section>
  </main>
  <footer class="site-footer">
    <p>Raigulus archives The Division 2 no commentary walkthroughs, mission and build guides, plus Conflict PvP, Dark Zone, Regulus, and gameplay clips.</p>
    <p><a href="https://www.youtube.com/@raigulus">YouTube @raigulus</a> <span>/</span> <a href="https://www.instagram.com/raigulus/">Instagram @raigulus</a> <span>/</span> <a href="https://www.facebook.com/raigulus/">Facebook</a> <span>/</span> <a href="/discord/">Discord</a> <span>/</span> <a href="/feedback/">Feedback</a> <span>/</span> <a href="/privacy/">Privacy</a> <span>/</span> <a href="/cookies/">Cookies</a> <span>/</span> <a href="/terms/">Terms</a> <span>/</span> <a href="#" data-consent-open>Cookie settings</a></p>
  </footer>
<div class="site-search-overlay" id="site-search-overlay" role="dialog" aria-modal="true" aria-label="Search the Raigulus archive" hidden>
  <div class="site-search-panel">
    <div class="site-search-head">
      <input id="site-search-overlay-input" type="search" placeholder="Search guides, timers, lore, videos..." aria-label="Search query" autocomplete="off">
      <button type="button" class="site-search-close" data-search-close aria-label="Close search">&times;</button>
    </div>
    <p class="meta" id="site-search-overlay-status"></p>
    <div id="site-search-overlay-results" class="site-search-results"></div>
    <p class="meta site-search-footnote">Press <kbd>/</kbd> to open, <kbd>Esc</kbd> to close.</p>
  </div>
</div>
</body>
</html>
'''


# ---------------------------------------------------------------------------
# Site updates
# ---------------------------------------------------------------------------

LD_RE = re.compile(r'(<script type="application/ld\+json">)(.*?)(</script>)', re.DOTALL)


def is_gta(rec: dict) -> bool:
    """Grand Theft Auto uploads live in their own hub, not the Division 2 one."""
    return rec.get("cluster") == "Grand Theft Auto" or (rec.get("game") or "").lower() == "gta"


def update_itemlists(content: str, new_records: list[dict]) -> tuple[str, int]:
    """Insert new records at position 1 of every ItemList JSON-LD block."""
    if not new_records:
        return content, 0
    inserted = 0

    def repl(match):
        nonlocal inserted
        body = match.group(2)
        if '"itemListElement"' not in body:
            return match.group(0)
        data = json.loads(body)
        elements = data.get("itemListElement")
        if not elements or not isinstance(elements, list):
            return match.group(0)
        if elements and elements[0].get("url") == new_records[0]["url"]:
            return match.group(0)  # already applied
        new_items = [
            {"@type": "ListItem", "position": i + 1, "url": r["url"], "name": r["title"]}
            for i, r in enumerate(new_records)
        ]
        offset = len(new_items)
        for item in elements:
            item["position"] = item.get("position", 0) + offset
        data["itemListElement"] = new_items + elements
        inserted += 1
        return match.group(1) + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + match.group(3)

    return LD_RE.sub(repl, content), inserted


def hub_card(rec: dict) -> str:
    """Render one hub video card. Accepts internal records (with _summary) and public videos.json rows.

    Public rows in videos.json may lack optional fields (mission, tags), so every
    non-essential field falls back to a safe default instead of raising KeyError.
    """
    summary = rec.get("_summary") or rec.get("summary") or ""
    mission = rec.get("mission") or ""
    cluster = rec.get("cluster") or ""
    title = rec.get("title") or ""
    url = rec["url"].replace(BASE_URL, "")
    vid = rec["youtube_url"].split("v=")[-1]
    short = mission.split(" Y8S")[0].split(" Week")[0][:28]
    tags = rec.get("tags") or []
    search_blob = esc(" ".join([
        title, summary, mission, cluster,
        rec.get("difficulty") or "", rec.get("target") or "", *tags,
    ])).replace("'", "&#x27;")
    meta = rec.get("published_date") or ""
    meta_bits = f'<time datetime="{meta}">{meta}</time>'
    if mission:
        meta_bits += f" <span>/</span> {esc(mission)}"
    return f'''<article class="video-card" data-c="special" data-search-card data-search="{search_blob}">
  <a class="thumb" href="{url}">
    <span class="thumb-ph">{esc(short)}</span>
    <img src="/assets/img/yt/{vid}-hqdefault.jpg" alt="{esc(title)} thumbnail" loading="lazy">
  </a>
  <div class="card-body">
    <p class="eyebrow">{esc(cluster)}</p>
    <h2><a href="{url}">{esc(title)}</a></h2>
    <p>{esc(summary)}</p>
    <p class="meta">{meta_bits}</p>
  </div>
</article>
'''


def update_hub_page(records_new: list[dict], all_records: list[dict]) -> None:
    path = ROOT / "division-2" / "index.html"
    content = path.read_text(encoding="utf-8")

    # 1. Cards: insert before the first search card in the main grid.
    anchor = '<div class="grid"><article class="video-card" data-c="special" data-search-card'
    idx = content.find(anchor)
    if idx == -1:
        raise SystemExit("hub card anchor not found")

    linked = {
        raw.replace(BASE_URL, "").rstrip("/") + "/"
        for raw in re.findall(r'href="([^"]*?/division-2/videos/[^"#]*)"', content)
    }
    missing = []
    for rec in all_records:
        if is_gta(rec):
            continue
        url = rec["url"].replace(BASE_URL, "")
        if url in linked:
            continue
        page = ROOT / "division-2" / "videos" / url.rstrip("/").split("/")[-1] / "index.html"
        if not page.exists() or "This page has moved" in page.read_text(encoding="utf-8"):
            continue
        missing.append(rec)
    missing.sort(key=lambda r: r["published_date"], reverse=True)

    cards = [hub_card(rec) for rec in reversed(records_new) if not is_gta(rec)]
    cards += [hub_card(rec) for rec in missing if not is_gta(rec)]
    if missing:
        print(f"HUB backfill: {len(missing)} video card(s) added")
    content = content[:idx] + "<div class=\"grid\">" + "".join(cards) + content[idx + len("<div class=\"grid\">"):]

    # 2. JSON-LD ItemLists.
    content, _ = update_itemlists(content, records_new)

    # 3. Guide count.
    total = sum(1 for r in all_records if r.get("game", "division-2") == "division-2")
    content = re.sub(r">\d+ guides<", f">{total} guides<", content)

    path.write_text(content, encoding="utf-8")


def update_gta_hub_page(records_new: list[dict], all_records: list[dict]) -> None:
    """Keep the standalone Grand Theft Auto hub in sync with new GTA uploads."""
    path = ROOT / "grand-theft-auto" / "index.html"
    if not path.exists():
        return
    content = path.read_text(encoding="utf-8")

    anchor = '<div class="grid"><article class="video-card"'
    idx = content.find(anchor)
    if idx == -1:
        raise SystemExit("GTA hub card anchor not found")

    linked = {
        raw.replace(BASE_URL, "").rstrip("/") + "/"
        for raw in re.findall(r'href="([^"]*?/division-2/videos/[^"#]*)"', content)
    }
    missing = []
    for rec in all_records:
        if not is_gta(rec):
            continue
        url = rec["url"].replace(BASE_URL, "")
        if url in linked:
            continue
        page = ROOT / "division-2" / "videos" / url.rstrip("/").split("/")[-1] / "index.html"
        if page.exists():
            missing.append(rec)
    missing.sort(key=lambda r: r["published_date"], reverse=True)

    cards = [hub_card(rec) for rec in reversed(records_new)]
    cards += [hub_card(rec) for rec in missing]
    if cards:
        content = content[:idx] + '<div class="grid">' + "".join(cards) + content[idx + len('<div class="grid">'):]
        content, _ = update_itemlists(content, list(reversed(records_new)))

    content = re.sub(
        r">\d+ guides<",
        f">{len(re.findall('data-search-card', content))} guides<",
        content,
        count=1,
    )
    path.write_text(content, encoding="utf-8")


def update_root_page(records_new: list[dict]) -> None:
    path = ROOT / "index.html"
    content = path.read_text(encoding="utf-8")
    content, _ = update_itemlists(content, records_new)

    # Latest Optimized Guides grid: insert before first existing card there.
    marker = '<h2>Latest Optimized Guides</h2>'
    m_idx = content.find(marker)
    if m_idx != -1:
        grid_idx = content.find('<div class="grid">', m_idx)
        if grid_idx != -1:
            rec = records_new[0]
            vid = rec["youtube_url"].split("v=")[-1]
            card = f'''<div class="grid"><article class="video-card" data-c="special">
  <a class="thumb" href="{rec['url']}">
    <span class="thumb-ph">{esc(rec['mission'][:28])}</span>
    <img src="/assets/img/yt/{vid}-hqdefault.jpg" alt="{esc(rec['title'])} thumbnail" loading="lazy">
  </a>
  <div class="card-body">
    <p class="eyebrow">{esc(rec['cluster'])}</p>
    <h2><a href="{rec['url']}">{esc(rec['title'])}</a></h2>
    <p>{esc(rec['_summary'])}</p>
    <p class="meta"><time datetime="{rec['published_date']}">{rec['published_date']}</time> <span>/</span> {esc(rec['mission'])}</p>
  </div>
</article>
'''
            content = content[:grid_idx] + card + content[grid_idx + len('<div class="grid">'):]
    path.write_text(content, encoding="utf-8")


def update_sitemaps(records_new: list[dict]) -> None:
    txt_path = ROOT / "sitemap.txt"
    lines = txt_path.read_text(encoding="utf-8").splitlines()
    # Skip URLs that are already listed. Re-running the pipeline used to append
    # the same entry twice, which is invalid in a sitemap.
    existing_txt = set(lines)
    urls = [r["url"] for r in records_new if r["url"] not in existing_txt]
    if urls:
        last_video = max(i for i, l in enumerate(lines) if "/division-2/videos/" in l)
        lines[last_video + 1:last_video + 1] = urls
        txt_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    xml_path = ROOT / "sitemap.xml"
    content = xml_path.read_text(encoding="utf-8")
    existing_xml = set(re.findall(r"<loc>(.*?)</loc>", content))
    entries = "".join(
        f'  <url><loc>{r["url"]}</loc><lastmod>{r["published_date"]}</lastmod></url>\n'
        for r in records_new
        if r["url"] not in existing_xml
    )
    m = re.search(r'  <url><loc>[^<]*/division-2/videos/[^<]*</loc>', content)
    if m:
        content = content[:m.start()] + entries + content[m.start():]
    xml_path.write_text(content, encoding="utf-8")


def update_feed(records_new: list[dict]) -> None:
    path = ROOT / "feed.xml"
    content = path.read_text(encoding="utf-8")
    items = []
    for r in records_new:
        dt = datetime.strptime(r["published_date"], "%Y-%m-%d")
        pub = dt.strftime("%a, %d %b %Y 00:00:00 GMT")
        items.append(f'''    <item>
      <title>{esc(r['title'])}</title>
      <link>{r['url']}</link>
      <guid isPermaLink="true">{r['url']}</guid>
      <pubDate>{pub}</pubDate>
      <description>{esc(r['_summary'])}</description>
      <category>{esc(r['cluster'])}</category>
    </item>
''')
    anchor = content.find("    <item>")
    content = content[:anchor] + "".join(items) + content[anchor:]
    build_date = f"<lastBuildDate>{datetime.now(timezone.utc).strftime('%a, %d %b %Y')} 00:00:00 GMT</lastBuildDate>"
    content = re.sub(r"<lastBuildDate>[^<]+</lastBuildDate>", build_date, content, count=1)
    path.write_text(content, encoding="utf-8")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 1
    spec_path = Path(sys.argv[1])
    specs = load_json(spec_path)

    # Merge yt-dlp metadata where provided.
    for spec in specs:
        meta_file = spec.get("metadata_file")
        if meta_file:
            meta = load_json(Path(meta_file))
            spec.setdefault("title", meta.get("title"))
            spec.setdefault("duration_seconds", int(meta.get("duration") or 0))
            spec.setdefault("chapters", meta.get("chapters") or [])
            spec.setdefault("yt_tags", meta.get("tags") or [])
            upload = meta.get("upload_date")
            if upload:
                spec.setdefault("published_date", f"{upload[:4]}-{upload[4:6]}-{upload[6:]}")

    json_path = ROOT / "assets" / "data" / "videos.json"
    records = load_json(json_path)
    existing_urls = {r["url"] for r in records}

    new_records = []
    for spec in specs:
        slug = spec["slug"].strip("/")
        url = f"{BASE_URL}/division-2/videos/{slug}/"
        if url in existing_urls:
            print(f"SKIP (already present): {slug}")
            continue
        tags = list(dict.fromkeys([t.strip().lower() for t in spec["tags"]] + ["raigulus"]))
        check_title(spec["title"], slug)
        record = {
            "title": spec["title"],
            "url": url,
            "youtube_url": spec["youtube_url"],
            "mission": spec["mission"],
            "cluster": spec["cluster"],
            "difficulty": spec.get("difficulty", ""),
            "target": spec.get("target", ""),
            "published_date": spec["published_date"],
            "duration": str(spec.get("duration_seconds") or ""),
            "has_exact_chapters": bool(spec.get("chapters")),
            "page_last_checked": TODAY,
            "game": spec.get("game") or "division-2",
            "tags": tags,
            # internal-only helpers (stripped before writing videos.json)
            "_slug": slug,
            "_summary": resolve_summary(spec),
            "_guide_summary": spec["guide_summary"],
            "_playlist": spec["playlist"],
            "_duration_seconds": spec.get("duration_seconds") or 0,
        }
        new_records.append(record)

    if not new_records:
        print("Nothing to add.")
        return 0

    new_records.sort(key=lambda r: r["published_date"])  # oldest first for prepends

    # 1. Pages.
    for rec in new_records:
        page_dir = ROOT / "division-2" / "videos" / rec["_slug"]
        page_dir.mkdir(parents=True, exist_ok=True)
        page = render_page(rec, records + [r for r in new_records if r is not rec])
        (page_dir / "index.html").write_text(page, encoding="utf-8")
        print(f"PAGE  {rec['_slug']}")

    # 2. videos.json (public schema only).
    public_new = []
    for rec in reversed(new_records):  # newest first at top
        public = {k: v for k, v in rec.items() if not k.startswith("_")}
        public["summary"] = rec["_summary"]
        public_new.append(public)
    records[:0] = public_new
    dump_json(json_path, records)

    # 3. Hub, root, sitemaps, feed.
    update_hub_page(list(reversed(new_records)), records)
    update_gta_hub_page([r for r in new_records if is_gta(r)], records)
    update_root_page(list(reversed(new_records)))
    update_sitemaps(list(reversed(new_records)))
    update_feed(list(reversed(new_records)))
    print(f"DONE  {len(new_records)} video(s) added")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

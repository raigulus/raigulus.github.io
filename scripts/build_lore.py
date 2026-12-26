#!/usr/bin/env python3
"""Build static lore pages from validated JSON records."""

from __future__ import annotations

import html
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from sync_site_header import search_overlay, site_header

from validate_lore import (
    ROOT,
    load_editorial,
    load_inventories,
    load_reading_order,
    run_validation,
)


BASE_URL = "https://raigulus.github.io"
SECTION_LABELS = {
    "people": "People",
    "factions": "Factions",
    "organizations": "Organizations",
    "locations": "Locations",
    "events": "Events",
    "missions": "Missions",
    "diseases": "Diseases",
    "technology": "Technology",
    "concepts": "Concepts",
    "works": "Works",
    "collectibles": "Collectibles",
    "real-world-influences": "Real-world influences",
}


def esc(value):
    return html.escape(str(value), quote=True)


OG_IMAGE = BASE_URL + "/assets/og-default.png"
LOGO_IMAGE = BASE_URL + "/assets/raigulus-logo.jpg"
DEFAULT_MODIFIED = None


COLLECTIBLE_SUMMARY_RE = re.compile(
    r"^A collection of (\d+) (\w+) from The Division universe, including (.+?)\. "
    r"(\d+) entries include full audio transcripts; (\d+) have known map locations\.$"
)


def meta_description(description, title=""):
    """Keep lore descriptions short, contextual and keyword-bearing."""
    match = COLLECTIBLE_SUMMARY_RE.match(description)
    if match:
        count, noun, _items, _audio, maps = match.groups()
        first = _items.split(",")[0].strip()
        if title.startswith("TD2"):
            game = "The Division 2"
        elif title.startswith("TD1"):
            game = "The Division"
        else:
            game = "The Division universe"
        tail = "full transcripts and known map locations" if int(maps) else "full transcripts"
        return f"{count} {noun} from {game}: {first} and {int(count) - 1} more, with {tail}."
    description = brand_description(description)
    if len(description) <= 160:
        return description
    cut = description[:152].rsplit(" ", 1)[0].rstrip(",;:")
    return cut + "..."


def brand_description(description):
    """Add the franchise keyword when a lore summary never mentions it."""
    if "division" in description.lower():
        return description
    base = description.rstrip()
    if not base.endswith((".", "!", "?")):
        base += "."
    extra = " Part of the Raigulus Division lore archive."
    if len(base) + len(extra) <= 160:
        return base + extra
    return description


def lore_suffix(entry, title):
    """Pick the longest Division label that keeps the title within 60 characters."""
    if entry["section"] == "works":
        options = [" | Division Lore | Raigulus", " | Division Lore", " | D2 Lore"]
    elif entry["title"].startswith("TD1"):
        options = [" | The Division Lore | Raigulus", " | Division Lore", " | D2 Lore"]
    else:
        options = [" | Division 2 Lore | Raigulus", " | Division 2 Lore", " | D2 Lore"]
    for option in options:
        if len(title) + len(option) <= 60:
            return option
    return options[-1]


def page_url(entry):
    return f"/lore/{entry['section']}/{entry['slug']}/"


def section_label(section):
    return SECTION_LABELS.get(section, section.replace("-", " ").title())


def citation_links(source_ids, source_numbers):
    numbers = sorted({source_numbers[source_id] for source_id in source_ids})
    return "".join(
        f'<a class="citation" href="#source-{number}" aria-label="Source {number}">[{number}]</a>'
        for number in numbers
    )


def source_ids_for_claims(claim_ids, claim_map):
    source_ids = []
    for claim_id in claim_ids:
        for source_id in claim_map[claim_id]["source_ids"]:
            if source_id not in source_ids:
                source_ids.append(source_id)
    return source_ids


def head(title, description, canonical, schema_type="Article", published=None, modified=None, suffix=" | Raigulus Lore", item_list=None):
    description = meta_description(description, title)
    modified = modified or DEFAULT_MODIFIED
    structured_data = {
        "@context": "https://schema.org",
        "@type": schema_type,
        "name": title,
        "headline": title,
        "description": description,
        "url": canonical,
        "isPartOf": {"@type": "WebSite", "name": "Raigulus", "url": BASE_URL},
    }
    if modified:
        structured_data["dateModified"] = modified
        structured_data["author"] = {
            "@type": "Person",
            "name": "Raigulus",
            "url": BASE_URL + "/about/",
        }
    if schema_type == "Article":
        structured_data["image"] = OG_IMAGE
        if not published:
            published = modified
        elif modified and published > modified:
            published = modified
        if published:
            structured_data["datePublished"] = published
        structured_data["publisher"] = {
            "@type": "Organization",
            "name": "Raigulus",
            "logo": {"@type": "ImageObject", "url": LOGO_IMAGE},
        }
    if item_list is not None:
        # Only ItemList pages pass this; it is derived from the same records
        # that render the visible reading order (see reading_order_list_items).
        structured_data["itemListElement"] = item_list
    structured = json.dumps(
        structured_data,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return f'''<!doctype html>
<!-- Generated by scripts/build_lore.py. Edit content/lore records, not this file. -->
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="referrer" content="strict-origin-when-cross-origin">
  <meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self' https://www.googletagmanager.com https://www.google-analytics.com https://web3forms.com https://js.hcaptcha.com https://giscus.app; style-src 'self' 'unsafe-inline' https://giscus.app; img-src 'self' https: data:; connect-src 'self' https://www.google-analytics.com https://region1.google-analytics.com https://www.googletagmanager.com https://api.web3forms.com https://giscus.app; frame-src 'self' https://www.youtube-nocookie.com https://www.youtube.com https://giscus.app https://discord.com https://hcaptcha.com https://*.hcaptcha.com; font-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self' https://api.web3forms.com; upgrade-insecure-requests">
  <meta name="theme-color" content="#0b0d11">
  <meta name="author" content="Raigulus">
  <title>{esc(title)}{suffix}</title>
  <meta name="description" content="{esc(description)}">
  <link rel="canonical" href="{esc(canonical)}">
  <meta property="og:title" content="{esc(title)}{suffix}">
  <meta property="og:description" content="{esc(description)}">
  <meta property="og:type" content="article">
  <meta property="og:url" content="{esc(canonical)}">
  <meta property="og:image" content="{OG_IMAGE}">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:image" content="{OG_IMAGE}">
    <link rel="preload" as="font" type="font/woff2" crossorigin href="/assets/fonts/barlow-condensed-700-latin.woff2">
  <link rel="preload" as="font" type="font/woff2" crossorigin href="/assets/fonts/barlow-condensed-500-latin.woff2">
    <link rel="preload" as="font" type="font/woff2" crossorigin href="/assets/fonts/inter-400-latin.woff2">
  <link rel="icon" href="/favicon.ico" sizes="any">
  <link rel="apple-touch-icon" href="/apple-touch-icon.png">
  <script src="/assets/theme.js"></script>
  <link rel="stylesheet" href="/assets/styles-critical.css">
  <link rel="stylesheet" href="/assets/styles-deferred.css" media="print" data-defer-css>
  <noscript><link rel="stylesheet" href="/assets/styles-deferred.css"></noscript>
  <link rel="stylesheet" href="/assets/lore.css">
  <link rel="stylesheet" href="/assets/lore-timeline.css">
  <link rel="stylesheet" href="/assets/lore-directory.css">
  <script src="/assets/site.js" defer></script>
  <script type="application/ld+json">{structured}</script>
{analytics_block()}
</head>'''


def analytics_block():
    return """\
  <script src="/assets/analytics-consent.js" defer></script>
  <script src="/assets/click-tracker.js" defer></script>
"""


def footer():
    return '''<footer class="site-footer">
  <p>Unofficial, source-led research into The Division universe and its real-world influences.</p>
    <p><a href="/lore/">Lore Archive</a> <span>/</span> <a href="/lore/methodology/">Methodology</a> <span>/</span> <a href="/lore/corrections/">Corrections</a> <span>/</span> <a href="https://www.youtube.com/@raigulus">YouTube @raigulus</a> <span>/</span> <a href="/feedback/">Feedback</a> <span>/</span> <a href="/privacy/">Privacy</a> <span>/</span> <a href="/cookies/">Cookies</a> <span>/</span> <a href="/terms/">Terms</a> <span>/</span> <a href="#" data-consent-open>Cookie settings</a></p>
</footer>'''


def render_entry(entry, entries_by_id, sources_by_id):
    tracker = ""
    if entry.get("total_entries"):
        tracker = f'<p><a href="/lore/collectibles/#{esc(entry["slug"])}">Track these recordings</a></p>'
    claim_map = {claim["id"]: claim for claim in entry["claims"]}
    used_source_ids = []
    for claim in entry["claims"]:
        for source_id in claim["source_ids"]:
            if source_id not in used_source_ids:
                used_source_ids.append(source_id)
    for comparison in entry.get("comparisons", []):
        for source_id in comparison["source_ids"]:
            if source_id not in used_source_ids:
                used_source_ids.append(source_id)
    source_numbers = {source_id: index + 1 for index, source_id in enumerate(used_source_ids)}

    sections = []
    for section in entry["sections"]:
        paragraphs = []
        for paragraph in section["paragraphs"]:
            source_ids = source_ids_for_claims(paragraph["claim_ids"], claim_map)
            citations = citation_links(source_ids, source_numbers)
            paragraphs.append(f'<p>{esc(paragraph["text"])} <span class="citations">{citations}</span></p>')
        sections.append(
            f'<section class="lore-section"><h2>{esc(section["heading"])}</h2>{"".join(paragraphs)}</section>'
        )

    comparison_rows = []
    for comparison in entry.get("comparisons", []):
        citations = citation_links(comparison["source_ids"], source_numbers)
        comparison_rows.append(
            "<tr>"
            f'<th scope="row">{esc(comparison["topic"])}</th>'
            f'<td>{esc(comparison["real_world"])}</td>'
            f'<td>{esc(comparison["division"])}</td>'
            f'<td>{esc(comparison["assessment"])} <span class="citations">{citations}</span></td>'
            "</tr>"
        )
    comparison_block = ""
    if comparison_rows:
        comparison_block = f'''<section class="lore-section">
  <h2>Real world vs. The Division</h2>
  <div class="table-scroll"><table class="comparison-table">
    <thead><tr><th>Topic</th><th>Real world</th><th>The Division</th><th>Assessment</th></tr></thead>
    <tbody>{''.join(comparison_rows)}</tbody>
  </table></div>
</section>'''

    claims = []
    for claim in entry["claims"]:
        citations = citation_links(claim["source_ids"], source_numbers)
        claims.append(
            f'<li><span class="claim-status">{esc(claim["assessment"].replace("-", " "))}</span>'
            f'<p>{esc(claim["text"])} <span class="citations">{citations}</span></p></li>'
        )

    related = []
    for relation in entry.get("relations", []):
        target = entries_by_id[relation["target_id"]]
        related.append(
            f'<li><a href="{page_url(target)}">{esc(target["title"])}</a>'
            f'<span>{esc(relation["relationship"].replace("-", " "))}</span></li>'
        )
    related_block = ""
    if related:
        related_block = f'<section class="lore-section"><h2>Related records</h2><ul class="related-list">{"".join(related)}</ul></section>'

    sources = []
    for source_id in used_source_ids:
        source = sources_by_id[source_id]
        number = source_numbers[source_id]
        publication = f'. {esc(source["publisher"])}'
        date = f' ({esc(source.get("published_date", "undated"))})'
        sources.append(
            f'<li id="source-{number}"><span class="source-number">[{number}]</span> '
            f'<a href="{esc(source["url"])}">{esc(source["title"])}</a>{publication}{date}. '
            f'<span>Accessed {esc(source["accessed_date"])}.</span></li>'
        )

    title_matches = [
        candidate
        for candidate in entries_by_id.values()
        if candidate["title"] == entry["title"]
    ]
    page_title = entry["title"]
    heading = entry["title"]
    if len(title_matches) > 1:
        type_label = entry["type"].replace("-", " ").title()
        page_title = f"{entry['title']} {type_label}"
        heading = f"{entry['title']}: {type_label}"

    canonical_path = page_url(entry)
    canonical = BASE_URL + canonical_path
    verification = entry["verification"]
    aliases = ""
    if entry.get("aliases"):
        aliases = f'<p class="aliases"><strong>Also known as:</strong> {esc(", ".join(entry["aliases"]))}</p>'
    label = lore_suffix(entry, page_title)
    content = f'''{head(page_title, entry['summary'], canonical, modified=verification.get('last_reviewed'), suffix=label)}
<body>
{site_header()}
<main class="lore-shell">
  <nav class="breadcrumbs" aria-label="Breadcrumb"><a href="/">Home</a> / <a href="/lore/">Lore</a> / <a href="/lore/{esc(entry['section'])}/">{esc(section_label(entry['section']))}</a> / <span>{esc(heading)}</span></nav>
  <article class="lore-article">
    <header class="lore-hero">
      <p class="eyebrow">{esc(entry['type'].replace('-', ' '))}</p>
      <h1>{esc(heading)}</h1>
      <p class="lede">{esc(entry['summary'])}</p>
      {'<a href="/lore/corrections/">Submit a correction</a>' if entry.get("total_entries") == 0 else ''}{tracker}{aliases}
      <div class="evidence-strip">
        <span><strong>Connection</strong>{esc(entry['connection_status'].replace('-', ' '))}</span>
        <span><strong>Continuity</strong>{esc(entry['continuity'].replace('-', ' '))}</span>
        <span><strong>Canon scope</strong>{esc(entry['canon_status'].replace('-', ' '))}</span>
        <span><strong>Verification</strong>{esc(verification['status'].replace('-', ' '))}</span>
        <span><strong>Reviewed</strong>{esc(verification['last_reviewed'])}</span>
      </div>
    </header>
    {''.join(sections)}
    {comparison_block}
    <section class="lore-section">
      <h2>Claim ledger</h2>
      <p class="section-note">Every factual statement below must retain at least one traceable source.</p>
      <ol class="claim-ledger">{''.join(claims)}</ol>
    </section>
    {related_block}
    <section class="lore-section source-section">
      <h2>Sources</h2>
      <ol class="source-list">{''.join(sources)}</ol>
    </section>
    <aside class="review-note"><strong>Editorial status:</strong> {esc(verification.get('notes', ''))}</aside>
    <section class="section">
      <div class="content">
        <h2>Comments</h2>
        <button type="button" class="giscus-facade-button" data-giscus-facade>Load comments</button>
      </div>
    </section>
  </article>
</main>
{footer()}
{search_overlay()}
</body>
</html>
'''
    return "\n".join(line.rstrip() for line in content.splitlines()) + "\n"


def render_entry_card(entry):
    verification = entry["verification"]
    return f'''<article class="lore-card" data-search-card data-search="{esc(entry['title'] + ' ' + entry['summary'] + ' ' + ' '.join(entry.get('aliases', [])))}">
  <p class="eyebrow">{esc(entry['type'].replace('-', ' '))}</p>
  <h2><a href="{page_url(entry)}">{esc(entry['title'])}</a></h2>
  <p>{esc(entry['summary'])}</p>
  <div class="lore-card-meta"><span>{esc(entry['connection_status'].replace('-', ' '))}</span><span>{esc(verification['status'].replace('-', ' '))}</span></div>
</article>'''


SECTION_SEO = {
    "collectibles": "Division Collectible Tracker | TD1 and TD2",
    "diseases": "The Division 2 Diseases & Lore",
    "events": "The Division 2 Story Events & Timeline",
    "factions": "The Division 2 Factions & Lore",
    "locations": "The Division 2 Locations & Story Lore",
    "missions": "The Division 2 Missions & Story",
    "organizations": "The Division 2 Organizations & Lore",
    "people": "The Division 2 Characters & Lore",
    "real-world-influences": "The Division Real-World Influences",
    "works": "The Division 2 Books, Comics & Story Lore",
}


def render_index(entries):
    grouped = defaultdict(list)
    for entry in entries:
        grouped[entry["section"]].append(entry)
    group_blocks = []
    for section in sorted(grouped, key=lambda value: section_label(value)):
        record_word = "record" if len(grouped[section]) == 1 else "records"
        links = ''.join(f'<li><a href="{page_url(e)}">{esc(e["title"])}</a></li>' for e in sorted(grouped[section], key=lambda x:x["title"]))
        label = "Collectible tracker" if section == "collectibles" else section_label(section)
        group_blocks.append(f'<section class="lore-card" data-search-card data-search="{esc(label+" "+" ".join(e["title"] for e in grouped[section]))}"><h2><a href="/lore/{esc(section)}/">{esc(label)}</a></h2><details><summary>Browse {len(grouped[section])} {record_word}</summary><ul>{links}</ul></details></section>')
    title = "The Division 2 Lore & Story Archive"
    description = "Explore The Division 2 lore and story: characters, factions, missions, Warlords of New York, timeline and licensed transmedia, with sources."
    status_counts = Counter(entry["verification"]["status"] for entry in entries)
    status_summary = "".join(
        f'<span><strong>{count}</strong>{esc(status.replace("-", " "))}</span>'
        for status, count in sorted(status_counts.items())
    )
    return f'''{head(title, description, BASE_URL + '/lore/', 'CollectionPage')}
<body>
{site_header()}
<main>
  <section class="lore-index-hero">
    <p class="eyebrow">The Division 2 lore / Evidence-led archive</p>
    <h1>{esc(title)}</h1>
    <p>{esc(description)}</p>
    <p class="lore-intent-copy">Follow the <a href="/lore/timeline/">The Division 2 story timeline</a>, use the <a href="/lore/reading-order/">spoiler-aware reading and play order</a>, or explore source-linked characters, missions and factions across the wider Division universe.</p>
    <p>Try following one conversation across the archive. Start with a <a href="/lore/collectibles/td2-comms-aaron-keener/">Keener recording</a>, look up a speaker under People, then check the timeline before reading later missions for spoilers.</p>
    <div class="archive-principles"><span>No source, no claim</span><span>Canon and theory stay separate</span><span>Every page is versioned</span></div>
    <div class="archive-stats"><span><strong>{len(entries)}</strong>structured records</span>{status_summary}</div>
  </section>
  <section class="lore-index-section">
    <div class="lore-tools" aria-label="Lore archive controls">
      <a href="/lore/coverage/"><strong>Coverage</strong><span>Verified counts and acknowledged gaps</span></a>
      <a href="/lore/timeline/"><strong>The Division 2 story timeline</strong><span>Sourced sequence without invented dates</span></a>
      <a href="/lore/reading-order/"><strong>The Division 2 reading order</strong><span>Spoiler-aware books and game route</span></a>
      <a href="/lore/methodology/"><strong>Methodology</strong><span>Evidence, canon and review rules</span></a>
      <a href="/lore/review-queue/"><strong>Review queue</strong><span>Records awaiting human approval</span></a>
      <a href="/lore/copyright/"><strong>Copyright</strong><span>Transcript and quotation boundaries</span></a>
      <a href="/lore/evidence-intake/"><strong>Evidence intake</strong><span>Submit collectible and audio captures</span></a>
      <a href="/lore/corrections/"><strong>Corrections</strong><span>Report an error with evidence</span></a>
      <a href="/lore/sources/"><strong>Sources</strong><span>Shared provenance registry</span></a>
    </div>
    <div class="guide-search" data-guide-search><input type="search" data-guide-search-input placeholder="Search the lore archive" aria-label="Search the lore archive"><span data-guide-search-count></span></div>
    <div class="lore-grid">{''.join(group_blocks)}</div>
  </section>
<section class="section">
  <div class="content">
    <h2>Comments</h2>
    <button type="button" class="giscus-facade-button" data-giscus-facade>Load comments</button>
  </div>
</section>
</main>
<script src="/assets/search.js" defer></script>
{footer()}
{search_overlay()}
</body>
</html>
'''


SECTION_GUIDES = {
    "collectibles": "Track The Division phone recordings and The Division 2 comms. Search by name, mark what you found and filter your list to see what’s missing.",
    "people": "Two people can appear on the same radio call and be working for different sides. Check the speaker and the date of the recording before using their affiliation to place a scene.",
    "locations": "A place name can mean a district, a mission entrance or the setting of a recording. Match the location to the mission objective before using it to reconstruct where a character was last seen.",
    "factions": "Start with the group you fought. Then check who gave the order in the mission dialogue. The people holding a location and the organization behind an operation can be different.",
    "missions": "Playing a mission again on an invasion week can put a different faction in the same building. Check the objective and enemy names before placing the encounter in the campaign timeline.",
    "events": "The date you find a recording can be much later than the conversation it contains. Use the event sequence to check what the speakers could have known at that point in the story.",
    "works": "Following a character from a book into the game? Note the title and chapter where they first appear, then compare that scene with their in-game record. Later references may reveal the ending.",
    "organizations": "When a recording mentions an acronym, check the organization first. Look for its remit and the chain of command, then compare the faction record to see who actually carried out the operation.",
    "diseases": "Check whether a medical detail comes from a character, an in-game report or an outside reference. A character’s early explanation of the outbreak may change as the investigation progresses.",
    "real-world-influences": "A real place or historical event can explain a design choice without settling a plot question. Compare the original source with the exact detail in the game before drawing a connection."
}


def directory(section, entries, records):
    by_id = {e['id']: e for e in records}
    videos = json.loads((ROOT / 'assets/data/videos.json').read_text(encoding='utf8'))
    order = {}
    for group in load_reading_order()['groups']:
        for item in group['items']:
            for name in item['title'].split(' → '):
                order[name.split(': ')[-1]] = (len(order), item.get('spoiler_note', ''))
    cities = {
        'New York': ['Coney Island', 'Lower Manhattan', 'Manhattan Dark Zone', 'Midtown Manhattan'],
        'Washington and nearby sites': ['Washington, D.C.', 'The Pentagon', 'Capitol Hill', 'Tidal Basin', 'Camp White Oak', 'Manning National Zoo'],
    }

    def area(e):
        return next((k for k, names in cities.items() if e['title'] in names), 'Other settings')

    def reading(e):
        return order.get(e['title'].split(': ')[-1], (999, 'See the reading order for context.'))

    def key(e):
        if section == 'works':
            return reading(e)[0], e['title']
        if section == 'locations':
            return area(e), e['title']
        return e.get('timeline', {}).get('sequence', 999), e['title']

    blocks = []
    if section == 'collectibles':
        blocks.append('''<div class="log-controls">
<label>Game and type<select id="log-game"><option value="">Both games</option><option value="td1">TD1 · Phone recordings</option><option value="td2">TD2 · Comms</option></select></label>
<label>Show<select id="log-state"><option value="">All recordings</option><option value="missing">Missing</option><option value="done">Collected</option></select></label>
<label>Search<input type="search" id="log-query" placeholder="Collection or recording"></label>
<p id="log-count" aria-live="polite"></p><progress id="log-bar" aria-label="Archive progress" value="0" max="1"></progress>
<small id="log-status">Progress covers named archive entries only. Saved in this browser.</small>
<noscript>Enable JavaScript to filter and save progress.</noscript></div>
<script defer src="/assets/collection-log.js"></script>''')
    if section == 'works':
        blocks.append('<p><a href="/lore/reading-order/">Full reading and play order</a></p>')
    if section == 'events':
        blocks.append('<p><a href="/lore/timeline/">Open the complete timeline</a></p>')
    pending = []
    for e in sorted(entries, key=key):
        name = esc(e['title'])
        href = page_url(e)
        if section == 'collectibles':
            if e['total_entries'] and any(re.match(r'^(?:[A-Z ]+: |xxxxxx$|Comms$)', h['heading']) for h in e['sections']):
                raise ValueError(f"Invalid recording title in {name}")
            if not e['total_entries']:
                pending.append(f'<li><a href="{href}">{name}</a></li>')
                continue
            rows = []
            for h in e['sections']:
                cid = h['paragraphs'][0]['claim_ids'][0]
                rows.append(f'<label><input type="checkbox" disabled data-record="{esc(cid)}"> {esc(h["heading"])}</label>')
            blocks.append(f'<details class="log-set" id="{esc(e["slug"])}" data-game="{e["slug"][:3]}"><summary>{name} <small>({len(rows)})</small></summary><a href="{href}">Open collection notes</a> · <a href="#{esc(e["slug"])}">Link to this list</a>{"".join(rows)}</details>')
            continue
        related = {}
        for r in e['relations']:
            t = by_id.get(r['target_id'])
            if t and t['section'] != 'collectibles':
                related[t['id']] = r['relationship'].replace('-', ' ').capitalize()
        for t in records:
            if t['section'] not in ('people', 'missions', 'events', 'locations'):
                continue
            for r in t['relations']:
                if r['target_id'] == e['id']:
                    if r['relationship'] == 'leader-of':
                        related[t['id']] = 'Leadership'
                    else:
                        related.setdefault(t['id'], section_label(t['section']))
        links = []
        for target, role in related.items():
            t = by_id[target]
            links.append(f'<li>{esc(role)} · <a href="{page_url(t)}">{esc(t["title"])}</a></li>')
        extra = '<ul>'+''.join(links)+'</ul>' if links else ''
        if section == 'missions':
            for v in videos:
                if e['title'].lower() in v['title'].lower() and 'walkthrough' in v['url']:
                    extra += f'<p><a href="{esc(v["url"])}">{esc(v["title"])}</a></p>'
        label = e.get('timeline', {}).get('label', e['type'])
        if section == 'works':
            label = reading(e)[1]
        if section == 'locations':
            label = area(e)
        if section == 'people':
            label = ' · '.join(r['relationship'].replace('-', ' ') + ' ' + by_id[r['target_id']]['title'] for r in e['relations'] if r['target_id'] in by_id and r['relationship'] in ('member-of','former-member-of','leader-of')) or 'Person'
        card = f'<p class="eyebrow">{esc(label)}</p><h2><a href="{href}">{name}</a></h2><p>{esc(e["summary"])}</p><div>{extra}</div>'
        if section == 'events':
            card = f'<details><summary>{name} · {esc(label)}</summary><p>{esc(e["summary"])}</p><a href="{href}">Event sources</a><div>{extra}</div></details>'
        blocks.append(f'<article class="lore-card" data-search-card data-search="{esc(e["title"]+" "+label+" "+e["summary"]+" "+" ".join(e.get("aliases", []))+" "+" ".join(by_id[x]["title"] for x in related))}">{card}</article>')
    if pending:
        blocks.append('<h2>Awaiting recording lists</h2><p>Excluded from progress until the names are confirmed.</p><ul>'+''.join(pending)+'</ul>')
    return ''.join(blocks)


# Keep contextual navigation in the generator so archive rebuilds retain it.
EVIDENCE_NAV_LINKS = {
    "copyright": "Copyright and Quotation Policy",
    "evidence-intake": "Collectible Evidence Intake",
    "review-queue": "Lore Review Queue",
    "sources": "Lore Source Registry",
}


def render_context_navigation(slug):
    if slug == "collectibles":
        heading = "Navy Hill footage"
        links = [(
            "/division-2/videos/what-is-the-g-phillips-protocol-the-division-2/",
            "Watch the G. Phillips Protocol investigation",
        )]
    elif slug in EVIDENCE_NAV_LINKS:
        heading = "How the archive handles evidence"
        links = [(f"/lore/{target}/", label) for target, label in EVIDENCE_NAV_LINKS.items() if target != slug]
    else:
        return ""
    items = "".join(f'<li><a href="{esc(url)}">{esc(label)}</a></li>' for url, label in links)
    return f'<nav class="section" aria-label="{esc(heading)}"><div class="content"><h2>{esc(heading)}</h2><ul>{items}</ul></div></nav>\n'


def render_section_index(section, entries, records):
    label = section_label(section)
    title = SECTION_SEO.get(section, f"The Division 2 {label} Lore")
    cards = directory(section, entries, records)
    layout = 'record-log' if section in ('events','collectibles') else 'lore-grid'
    search = '' if section == 'collectibles' else f'<div class="guide-search" data-guide-search><input type="search" data-guide-search-input placeholder="Search {esc(label.lower())}" aria-label="Search {esc(label.lower())}"><span data-guide-search-count></span></div>'
    description = SECTION_GUIDES.get(section, f"Source-linked {label.lower()} for The Division 2 lore and story research, with wider Division-universe context where the record requires it.")
    record_word = "record" if len(entries) == 1 else "records"
    return f'''{head(title, description, BASE_URL + f'/lore/{section}/', 'CollectionPage')}
<body>
{site_header()}
<main class="lore-shell">
  <nav class="breadcrumbs" aria-label="Breadcrumb"><a href="/">Home</a> / <a href="/lore/">Lore</a> / <span>{esc(label)}</span></nav>
  <section class="lore-index-hero category-hero"><p class="eyebrow">Lore category</p><h1>{esc(title)}</h1><p>{esc(description)}</p><div class="archive-stats"><span><strong>{len(entries)}</strong>structured {record_word}</span></div></section>
  <section class="lore-index-section">{search}<div class="{layout}">{cards}</div></section>
  <section class="lore-section">
    <h2>See Also</h2>
    <ul><li><a href="/lore/">Lore Archive</a></li><li><a href="/lore/reading-order/">Reading Order</a></li><li><a href="/lore/coverage/">Source Coverage</a></li><li><a href="/lore/methodology/">Methodology</a></li></ul>
  </section>
{render_context_navigation(section)}<section class="section">
  <div class="content">
    <h2>Comments</h2>
    <button type="button" class="giscus-facade-button" data-giscus-facade>Load comments</button>
  </div>
</section>
</main>
<script src="/assets/search.js" defer></script>
{footer()}
{search_overlay()}
</body>
</html>
'''


def render_editorial_page(page):
    sections = []
    for section in page["sections"]:
        paragraphs = "".join(f'<p>{esc(paragraph)}</p>' for paragraph in section["paragraphs"])
        sections.append(
            f'<section class="lore-section"><h2>{esc(section["heading"])}</h2>{paragraphs}</section>'
        )
    action = ""
    if page.get("action_url"):
        action = (
            f'<p class="policy-action"><a href="{esc(page["action_url"])}">'
            f'{esc(page.get("action_label", "Open request"))}</a></p>'
        )
    canonical = BASE_URL + f'/lore/{page["slug"]}/'
    return f'''{head(page['title'], page['description'], canonical, suffix=" | Division Lore | Raigulus")}
<body>
{site_header()}
<main class="lore-shell">
  <nav class="breadcrumbs" aria-label="Breadcrumb"><a href="/">Home</a> / <a href="/lore/">Lore</a> / <span>{esc(page['title'])}</span></nav>
  <article class="lore-article">
    <header class="lore-hero"><p class="eyebrow">{esc(page['eyebrow'])}</p><h1>{esc(page['title'])}</h1><p class="lede">{esc(page['description'])}</p>{action}</header>
    {''.join(sections)}
  </article>
{render_context_navigation(page["slug"])}<section class="section">
  <div class="content">
    <h2>Comments</h2>
    <button type="button" class="giscus-facade-button" data-giscus-facade>Load comments</button>
  </div>
</section>
</main>
{footer()}
{search_overlay()}
</body>
</html>
'''


def count_label(value):
    return "Unknown" if value is None else str(value)


def render_coverage(entries, inventories):
    verification_counts = Counter(entry["verification"]["status"] for entry in entries)
    record_rows = "".join(
        f'<tr><th scope="row">{esc(status.replace("-", " "))}</th><td>{count}</td></tr>'
        for status, count in sorted(verification_counts.items())
    )
    inventory_blocks = []
    for inventory in inventories:
        rows = []
        for category in inventory["categories"]:
            rows.append(
                "<tr>"
                f'<th scope="row">{esc(category["label"])}</th>'
                f'<td>{esc(count_label(category["expected_count"]))}</td>'
                f'<td>{category["captured_count"]}</td>'
                f'<td>{category["source_reviewed_count"]}</td>'
                f'<td>{category["human_reviewed_count"]}</td>'
                f'<td>{category["published_count"]}</td>'
                f'<td><span class="coverage-status">{esc(category["status"].replace("-", " "))}</span><small>{esc(category["notes"])}</small></td>'
                "</tr>"
            )
        inventory_blocks.append(f'''<section class="lore-section">
  <h2>{esc(inventory['title'])}</h2>
  <p>{esc(inventory['notes'])}</p>
  <p class="section-note">Last audited {esc(inventory['last_audited'])}. Unknown totals are deliberately not estimated.</p>
  <div class="table-scroll"><table class="comparison-table coverage-table">
    <thead><tr><th>Category</th><th>Expected</th><th>Captured</th><th>Source reviewed</th><th>Human reviewed</th><th>Published</th><th>Status</th></tr></thead>
    <tbody>{''.join(rows)}</tbody>
  </table></div>
</section>''')
    description = "Transparent coverage counts and acknowledged evidence gaps for the Raigulus Division Lore Archive."
    return f'''{head('Lore Coverage', description, BASE_URL + '/lore/coverage/', 'CollectionPage', suffix=' | Division 2 Lore | Raigulus')}
<body>
{site_header()}
<main class="lore-shell">
  <nav class="breadcrumbs" aria-label="Breadcrumb"><a href="/">Home</a> / <a href="/lore/">Lore</a> / <span>Coverage</span></nav>
  <article class="lore-article">
    <header class="lore-hero"><p class="eyebrow">Audit dashboard</p><h1>Lore Coverage</h1><p class="lede">Counts are published only when they can be reconciled. Unknown totals remain unknown instead of being guessed.</p></header>
    <section class="lore-section"><h2>Structured record status</h2><div class="table-scroll"><table class="comparison-table compact-table"><thead><tr><th>Status</th><th>Records</th></tr></thead><tbody>{record_rows}</tbody></table></div></section>
    {''.join(inventory_blocks)}
  </article>
<section class="section">
  <div class="content">
    <h2>Comments</h2>
    <button type="button" class="giscus-facade-button" data-giscus-facade>Load comments</button>
  </div>
</section>
</main>
{footer()}
{search_overlay()}
</body>
</html>
'''


def render_review_queue(entries, inventories):
    pending = [
        entry
        for entry in entries
        if entry["verification"]["status"] not in {"human-reviewed", "published"}
    ]
    entry_items = "".join(
        f'<li><a href="{page_url(entry)}">{esc(entry["title"])}</a><span>{esc(entry["verification"]["status"].replace("-", " "))}</span><p>{esc(entry["verification"].get("notes", ""))}</p></li>'
        for entry in sorted(pending, key=lambda item: item["title"])
    )
    blocked_categories = []
    for inventory in inventories:
        for category in inventory["categories"]:
            if category["status"] != "reconciled":
                blocked_categories.append((inventory, category))
    inventory_items = "".join(
        f'<li><strong>{esc(category["label"])}</strong><span>{esc(category["status"].replace("-", " "))}</span><p>{esc(category["notes"])}</p></li>'
        for _, category in blocked_categories
    )
    description = "Records and coverage areas awaiting human review or stronger evidence."
    return f'''{head('Lore Review Queue', description, BASE_URL + '/lore/review-queue/', 'CollectionPage', suffix=' | Division 2 Lore | Raigulus')}
<body>
{site_header()}
<main class="lore-shell">
  <nav class="breadcrumbs" aria-label="Breadcrumb"><a href="/">Home</a> / <a href="/lore/">Lore</a> / <span>Review queue</span></nav>
  <article class="lore-article">
    <header class="lore-hero"><p class="eyebrow">Human control</p><h1>Lore Review Queue</h1><p class="lede">Source-reviewed work remains here until a designated human editor approves it. Missing evidence stays visible.</p></header>
    <section class="lore-section"><h2>Records awaiting approval</h2><ul class="review-queue">{entry_items or '<li>No records currently await review.</li>'}</ul></section>
    <section class="lore-section"><h2>Coverage still being inventoried</h2><ul class="review-queue">{inventory_items or '<li>All inventories are reconciled.</li>'}</ul></section>
  </article>
{render_context_navigation("review-queue")}<section class="section">
  <div class="content">
    <h2>Comments</h2>
    <button type="button" class="giscus-facade-button" data-giscus-facade>Load comments</button>
  </div>
</section>
</main>
{footer()}
{search_overlay()}
</body>
</html>
'''


def render_timeline(entries, sources_by_id):
    timeline_entries = sorted(
        (entry for entry in entries if entry.get("timeline")),
        key=lambda entry: (entry["timeline"]["sequence"], entry["title"]),
    )
    items = []
    for entry in timeline_entries:
        timeline = entry["timeline"]
        source_links = ", ".join(
            f'<a href="{esc(sources_by_id[source_id]["url"])}">{esc(sources_by_id[source_id]["title"])}</a>'
            for source_id in timeline["source_ids"]
        )
        items.append(f'''<li class="timeline-item">
  <div class="timeline-marker" aria-hidden="true"></div>
  <div class="timeline-copy">
    <p class="eyebrow">{esc(timeline['precision'].replace('-', ' '))}</p>
    <h2><a href="{page_url(entry)}">{esc(entry['title'])}</a></h2>
    <p class="timeline-label">{esc(timeline['label'])}</p>
    <p>{esc(entry['summary'])}</p>
    <p class="timeline-sources"><strong>Sources:</strong> {source_links}</p>
  </div>
</li>''')
    empty = '<li class="timeline-item"><div class="timeline-copy"><p>No sourced timeline events have been added yet.</p></div></li>'
    title = "The Division 2 Story Timeline & Chronology"
    description = "Follow The Division 2 story timeline through the Washington campaign, Year One Episodes and Warlords of New York, with source-linked wider Division context."
    return f'''{head(title, description, BASE_URL + '/lore/timeline/', 'CollectionPage')}
<body>
{site_header()}
<main class="lore-shell">
  <nav class="breadcrumbs" aria-label="Breadcrumb"><a href="/">Home</a> / <a href="/lore/">Lore</a> / <span>Timeline</span></nav>
  <article class="lore-article">
    <header class="lore-hero"><p class="eyebrow">The Division 2 story chronology</p><h1>{esc(title)}</h1><p class="lede">Use this source-led Division 2 lore timeline for the Washington campaign, Year One Episodes, Warlords of New York and connected official transmedia. Exact dates are shown only when a source establishes them. Relative sequence is labelled rather than converted into invented calendar dates; same-position, sequence-only records may overlap or be grouped without asserting a fixed internal order.</p></header>
    <section class="lore-section"><ol class="lore-timeline">{''.join(items) or empty}</ol></section>
  </article>
<section class="section">
  <div class="content">
    <h2>Comments</h2>
    <button type="button" class="giscus-facade-button" data-giscus-facade>Load comments</button>
  </div>
</section>
</main>
{footer()}
{search_overlay()}
</body>
</html>
'''


def reading_order_list_items(reading_order, entries_by_id):
    """Build Schema.org ListItems from the same records used for the visible list.

    Names come from the reading-order record titles (the visible <h3> text) and
    URLs from the first archive record of each item, resolved through the
    validated lore entries. This keeps the JSON-LD order identical to the
    rendered reading order without maintaining a second copy of the data.
    """
    items = []
    for group in reading_order["groups"]:
        for item in group["items"]:
            first_entry = entries_by_id[item["entry_ids"][0]]
            items.append({
                "@type": "ListItem",
                "position": len(items) + 1,
                "url": BASE_URL + page_url(first_entry),
                "name": item["title"],
            })
    return items


def render_reading_order(reading_order, entries_by_id, sources_by_id):
    groups = []
    for group in reading_order["groups"]:
        items = []
        for item in group["items"]:
            records = " · ".join(
                f'<a href="{page_url(entries_by_id[entry_id])}">{esc(entries_by_id[entry_id]["title"])}</a>'
                for entry_id in item["entry_ids"]
            )
            sources = ", ".join(
                f'<a href="{esc(sources_by_id[source_id]["url"])}">{esc(sources_by_id[source_id]["title"])}</a>'
                for source_id in item["source_ids"]
            )
            items.append(f'''<li class="reading-item">
  <p class="eyebrow">{esc(item['format'])}</p>
  <h3>{esc(item['title'])}</h3>
  <p class="reading-spoiler">{esc(item['spoiler_note'])}</p>
  <p>{esc(item['description'])}</p>
  <p class="reading-records"><strong>Archive records:</strong> {records}</p>
  <p class="timeline-sources"><strong>Sources:</strong> {sources}</p>
</li>''')
        groups.append(f'''<section class="lore-section reading-stage">
  <p class="eyebrow">{esc(group['id'].replace('-', ' '))}</p>
  <h2>{esc(group['title'])}</h2>
  <p>{esc(group['summary'])}</p>
  <ol class="reading-order-list">{''.join(items)}</ol>
</section>''')
    canonical = BASE_URL + "/lore/reading-order/"
    list_items = reading_order_list_items(reading_order, entries_by_id)
    return f'''{head(reading_order['title'], reading_order['description'], canonical, 'ItemList', item_list=list_items)}
<body>
{site_header()}
<main class="lore-shell">
  <nav class="breadcrumbs" aria-label="Breadcrumb"><a href="/">Home</a> / <a href="/lore/">Lore</a> / <span>Reading order</span></nav>
  <article class="lore-article">
    <header class="lore-hero"><p class="eyebrow">{esc(reading_order['eyebrow'])}</p><h1>{esc(reading_order['title'])}</h1><p class="lede">{esc(reading_order['description'])}</p></header>
    <section class="lore-section"><p>{esc(reading_order['intro'])}</p></section>
    {''.join(groups)}
  </article>
<section class="section">
  <div class="content">
    <h2>Comments</h2>
    <button type="button" class="giscus-facade-button" data-giscus-facade>Load comments</button>
  </div>
</section>
</main>
{footer()}
{search_overlay()}
</body>
</html>
'''


def render_sources(sources):
    rows = []
    for source in sorted(sources, key=lambda item: (item["publisher"], item["title"])):
        rows.append(
            "<tr>"
            f'<td><a href="{esc(source["url"])}">{esc(source["title"])}</a></td>'
            f'<td>{esc(source["publisher"])}</td>'
            f'<td>{esc(source["source_type"].replace("-", " "))}</td>'
            f'<td>{esc(source["scope"].replace("-", " "))}</td>'
            f'<td>{esc(source["accessed_date"])}</td>'
            "</tr>"
        )
    description = "Source registry for the Raigulus Division Lore Archive: every publisher, source type, scope and access date behind a published lore claim."
    return f'''{head('Lore Source Registry', description, BASE_URL + '/lore/sources/', 'CollectionPage', suffix=' | Division 2 Lore | Raigulus')}
<body>
{site_header()}
<main class="lore-shell">
  <nav class="breadcrumbs" aria-label="Breadcrumb"><a href="/">Home</a> / <a href="/lore/">Lore</a> / <span>Sources</span></nav>
  <article class="lore-article">
    <header class="lore-hero"><p class="eyebrow">Provenance</p><h1>Lore Source Registry</h1><p class="lede">Every source used by a published lore claim is registered here with its authority and scope.</p></header>
    <section class="lore-section"><div class="table-scroll"><table class="comparison-table"><thead><tr><th>Source</th><th>Publisher</th><th>Type</th><th>Scope</th><th>Accessed</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div></section>
  </article>
{render_context_navigation("sources")}<section class="section">
  <div class="content">
    <h2>Comments</h2>
    <button type="button" class="giscus-facade-button" data-giscus-facade>Load comments</button>
  </div>
</section>
</main>
{footer()}
{search_overlay()}
</body>
</html>
'''


def write_text(path: Path, content: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def update_sitemaps(entries, editorial_pages):
    urls = [("/lore/", max(item["verification"]["last_reviewed"] for item in entries))]
    urls.append(("/lore/sources/", max(item["verification"]["last_reviewed"] for item in entries)))
    urls.append(("/lore/coverage/", max(item["verification"]["last_reviewed"] for item in entries)))
    urls.append(("/lore/review-queue/", max(item["verification"]["last_reviewed"] for item in entries)))
    urls.append(("/lore/timeline/", max(item["verification"]["last_reviewed"] for item in entries)))
    urls.append(("/lore/reading-order/", max(item["verification"]["last_reviewed"] for item in entries)))
    urls.extend(
        (f'/lore/{page["slug"]}/', max(item["verification"]["last_reviewed"] for item in entries))
        for page in editorial_pages
    )
    urls.extend((page_url(entry), entry["verification"]["last_reviewed"]) for entry in entries)
    urls.extend(
        (f"/lore/{section}/", max(entry["verification"]["last_reviewed"] for entry in entries if entry["section"] == section))
        for section in sorted({entry["section"] for entry in entries})
    )

    desired = dict(urls)

    xml_path = ROOT / "scripts/url-inventory.xml"
    xml_lines = xml_path.read_text(encoding="utf-8").splitlines(keepends=True)
    node_pattern = re.compile(
        rf"^  <url><loc>{re.escape(BASE_URL)}(?P<path>/lore/[^<]*)</loc>"
        r"<lastmod>(?P<lastmod>\d{4}-\d{2}-\d{2})</lastmod></url>\n?$"
    )
    existing_order = []
    existing_lastmods = {}
    insertion_index = None
    retained_lines = []
    for line in xml_lines:
        match = node_pattern.match(line)
        if not match:
            retained_lines.append(line)
            continue
        if insertion_index is None:
            insertion_index = len(retained_lines)
        path = match.group("path")
        if path in desired:
            existing_order.append(path)
            existing_lastmods[path] = match.group("lastmod")

    if insertion_index is None:
        insertion_index = next(
            (
                index
                for index, line in enumerate(retained_lines)
                if f"<loc>{BASE_URL}/division-2/videos/" in line
            ),
            len(retained_lines) - 1,
        )

    new_paths = sorted(set(desired) - set(existing_order))
    ordered_paths = existing_order + new_paths
    nodes = []
    for path in ordered_paths:
        # Never move lastmod backwards after a wider site refresh. A later
        # record review still advances the date, while repeated lore builds
        # remain byte-for-byte stable.
        lastmod = max(existing_lastmods.get(path, "0000-00-00"), desired[path])
        nodes.append(
            f"  <url><loc>{BASE_URL + path}</loc><lastmod>{lastmod}</lastmod></url>\n"
        )
    xml_lines = retained_lines[:insertion_index] + nodes + retained_lines[insertion_index:]
    xml_path.write_text("".join(xml_lines), encoding="utf-8")

    text_path = ROOT / "sitemap.txt"
    text_lines = text_path.read_text(encoding="utf-8").splitlines()
    lore_prefix = f"{BASE_URL}/lore/"
    retained = []
    existing_paths = []
    insertion_index = None
    for line in text_lines:
        if not line.startswith(lore_prefix):
            retained.append(line)
            continue
        if insertion_index is None:
            insertion_index = len(retained)
        path = line.removeprefix(BASE_URL)
        if path in desired:
            existing_paths.append(path)

    if insertion_index is None:
        insertion_index = next(
            (
                index
                for index, line in enumerate(retained)
                if line.startswith(f"{BASE_URL}/division-2/videos/")
            ),
            len(retained),
        )
    ordered_paths = existing_paths + sorted(set(desired) - set(existing_paths))
    lore_lines = [BASE_URL + path for path in ordered_paths]
    text_lines = retained[:insertion_index] + lore_lines + retained[insertion_index:]
    text_path.write_text("\n".join(text_lines) + "\n", encoding="utf-8")


def main():
    sources, entries, errors, warnings = run_validation()
    for warning in warnings:
        print(f"WARNING: {warning}")
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    sources_by_id = {source["id"]: source for source in sources}
    entries_by_id = {entry["id"]: entry for entry in entries}
    global DEFAULT_MODIFIED
    reviewed = [
        entry["verification"]["last_reviewed"]
        for entry in entries
        if entry.get("verification", {}).get("last_reviewed")
    ]
    DEFAULT_MODIFIED = max(reviewed) if reviewed else None
    inventories = load_inventories()
    editorial_pages = load_editorial()["pages"]
    reading_order = load_reading_order()
    write_text(ROOT / "lore" / "index.html", render_index(entries))
    write_text(ROOT / "lore" / "sources" / "index.html", render_sources(sources))
    write_text(ROOT / "lore" / "coverage" / "index.html", render_coverage(entries, inventories))
    write_text(ROOT / "lore" / "review-queue" / "index.html", render_review_queue(entries, inventories))
    write_text(
        ROOT / "lore" / "timeline" / "index.html",
        render_timeline(entries, sources_by_id),
    )
    write_text(
        ROOT / "lore" / "reading-order" / "index.html",
        render_reading_order(reading_order, entries_by_id, sources_by_id),
    )
    grouped_entries = defaultdict(list)
    for entry in entries:
        grouped_entries[entry["section"]].append(entry)
    for section, section_entries in grouped_entries.items():
        write_text(
            ROOT / "lore" / section / "index.html",
            render_section_index(section, section_entries, entries),
        )
    for page in editorial_pages:
        write_text(ROOT / "lore" / page["slug"] / "index.html", render_editorial_page(page))
    for entry in entries:
        output = ROOT / "lore" / entry["section"] / entry["slug"] / "index.html"
        write_text(output, render_entry(entry, entries_by_id, sources_by_id))
    update_sitemaps(entries, editorial_pages)
    print(
        f"Built {len(entries)} lore entries, {len(editorial_pages)} editorial pages "
        "and 3 control/index dashboards"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

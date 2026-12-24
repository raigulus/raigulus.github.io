"""Generate one index and disjoint content, lore and recording maps."""
from pathlib import Path
from xml.etree import ElementTree as ET
from datetime import date
from html import escape

ROOT = Path(__file__).resolve().parents[1]
HOST = "https://raigulus.github.io/"
NS = 'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"'
HEADER = '<?xml version="1.0" encoding="UTF-8"?>'


def build(root=ROOT):
    groups = {"all": [], "lore": [], "videos": []}
    seen = set()
    for entry in ET.parse(root / "scripts/url-inventory.xml").getroot():
        url = entry.findtext("{*}loc")
        if not url or not url.startswith(HOST) or url in seen or any(x in url for x in ("?", "#", "../")):
            raise ValueError(f"Invalid or duplicate URL: {url}")
        seen.add(url)
        path = url[len(HOST):]
        group = "lore" if path.startswith("lore/") else "videos" if "/videos/" in path or path.startswith("live-stream/") else "all"
        stamp = entry.findtext("{*}lastmod")
        suffix = f"<lastmod>{date.fromisoformat(stamp)}</lastmod>" if stamp else ""
        groups[group].append(f"  <url><loc>{escape(url)}</loc>{suffix}</url>")
    if not all(groups.values()):
        raise ValueError("Empty sitemap group")
    # The submitted 15-page diagnostic sample stays independent of the index.
    sample = {e.text for e in ET.parse(root / "sitemap-guides.xml").iterfind(".//{*}loc")}
    if not sample <= seen:
        raise ValueError("Guide sample outside inventory")
    files = {}
    index = []
    for group, lines in groups.items():
        name = f"sitemap-{group}.xml"
        index.append(f"  <sitemap><loc>{HOST}{name}</loc></sitemap>")
        files[name] = [HEADER, f"<urlset {NS}>", *lines, "</urlset>"]
    files["sitemap.xml"] = [HEADER, f"<sitemapindex {NS}>", *index, "</sitemapindex>"]
    for name, lines in files.items():
        (root / name).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print({key: len(value) for key, value in groups.items()})


if __name__ == "__main__":
    build()

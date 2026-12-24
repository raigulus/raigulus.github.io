"""Check new and retitled video pages before the YouTube import workflow commits them."""
import argparse
import html
import json
import re
import subprocess
from collections import Counter
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
VIDEOS = "assets/data/videos.json"
CLIPS = "path-of-exile-2/videos.json"


def previous(path):
    return json.loads(subprocess.check_output(["git", "show", "HEAD:" + path], cwd=ROOT))


def youtube_id(url):
    parsed = urlsplit(url)
    if parsed.path == "/watch":
        return parse_qs(parsed.query).get("v", [""])[0]
    if parsed.path.startswith(("/shorts/", "/live/")) or parsed.hostname == "youtu.be":
        return parsed.path.rstrip("/").split("/")[-1]
    return ""


def check_page(record, page, sitemap):
    url, title = record["url"], record["title"].strip()
    video_id = youtube_id(record["youtube_url"])
    errors = []
    for tag in ("title", "h1"):
        values = re.findall(fr"<{tag}[^>]*>(.*?)</{tag}>", page, re.S | re.I)
        if [html.unescape(v).strip() for v in values] != [title]:
            errors.append(tag)
    if not title or len(title) > 60:
        errors.append("title length")
    if sitemap[url] != 1:
        errors.append("sitemap")
    if re.findall(r'<link rel="canonical" href="([^"]+)"', page) != [url]:
        errors.append("canonical")
    if re.search(r'<meta [^>]*noindex', page, re.I):
        errors.append("noindex")
    desc = re.findall(r'<meta name="description" content="([^"]*)"', page)
    if len(desc) != 1 or not html.unescape(desc[0]).strip():
        errors.append("description")
    if f'property="og:title" content="{html.escape(title)}"' not in page:
        errors.append("social title")
    schema = [json.loads(v) for v in re.findall(
        r'<script type="application/ld\+json">(.*?)</script>', page, re.S)]
    if not any(d.get("@type") == "VideoObject" and html.unescape(d.get("name", "")) == title
               and d.get("embedUrl") == "https://www.youtube.com/embed/" + video_id
               and d.get("thumbnailUrl") and d.get("uploadDate") for d in schema if isinstance(d, dict)):
        errors.append("VideoObject")
    if f'data-video-id="{video_id}"' not in page:
        errors.append("player")
    return errors


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check-id", action="append", default=[])
    args = parser.parse_args()
    records = json.loads((ROOT / VIDEOS).read_text(encoding="utf8"))
    old = {r["youtube_url"]: r for r in previous(VIDEOS)}
    titles = Counter(r["title"].strip().casefold() for r in records)
    summaries = Counter(r.get("summary", "").strip().casefold() for r in records)
    sitemap = Counter(e.text for name in ("all", "lore", "videos") for e in ElementTree.parse(ROOT / f"sitemap-{name}.xml").iterfind(".//{*}loc"))
    checked = set()
    failures = []
    for r in records:
        vid = youtube_id(r["youtube_url"])
        prior = old.get(r["youtube_url"])
        changed = not prior or any(prior.get(k) != r.get(k) for k in ("title", "url", "summary", "cluster", "tags"))
        if not changed and vid not in args.check_id:
            continue
        path = urlsplit(r["url"]).path.strip("/")
        page = (ROOT / path / "index.html").read_text(encoding="utf8")
        errors = check_page(r, page, sitemap)
        if titles[r["title"].strip().casefold()] > 1:
            print(f"::warning::{vid} shares a title with another video")
        if summaries[r.get("summary", "").strip().casefold()] > 1:
            print(f"::warning::{vid} shares a summary with another video")
        if errors:
            failures.append(vid + ": " + ", ".join(errors))
        checked.add(vid)
    # PoE clips appear in a shared hub and have no individual HTML page.
    known = {c["id"] for c in previous(CLIPS)}
    for clip in json.loads((ROOT / CLIPS).read_text(encoding="utf8")):
        vid = clip["id"]
        if vid not in known:
            if not re.fullmatch(r"[\w-]{11}", vid, re.ASCII) or not clip["title"].strip() or not clip["published"]:
                failures.append("Invalid PoE clip metadata: " + vid)
            known.add(vid)
    failures.extend("Unknown video: " + vid for vid in set(args.check_id) - checked)
    if failures:
        raise SystemExit("\n".join(failures))
    print(f"Video SEO checks passed for {len(checked)} watch pages")


if __name__ == "__main__":
    main()

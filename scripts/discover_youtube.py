#!/usr/bin/env python3
"""Discover new Raigulus YouTube uploads and add them to the site.

Pipeline: channel RSS -> diff vs videos.json -> yt-dlp metadata ->
new_videos.json spec -> scripts/add_videos.py -> site pages + sitemaps.

No secrets needed (public RSS + public video metadata).
"""

import argparse
import json
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

from add_videos import BASE_URL, dump_json, update_video_details

ROOT = Path(__file__).resolve().parents[1]
CHANNEL_ID = "UCaerb1JjASS-QwHO9E48fCA"
RSS_URL = f"https://www.youtube.com/feeds/videos.xml?channel_id={CHANNEL_ID}"
MAX_AGE_DAYS = 45

STOPWORDS = {
    "the", "a", "an", "and", "or", "in", "on", "of", "to", "for", "with",
    "vs", "is", "are", "it", "this", "that", "my", "you", "your", "how",
    "all", "no", "me", "we", "at", "by", "from", "up", "so",
}


PVP_KEYWORDS = ("conflict", "pvp", "skirmish", "dark zone", "rogue", "clan war", "1v1")
ESCALATION_KEYWORDS = ("escalation", "tier 10", "summit", "countdown", "legendary", "walkthrough", "solo cleared", "speedrun")
GTA_TITLE = re.compile(r"\b(?:gta\s*(?:iii|iv|v|vi|[3-6])|grand theft auto|liberty city)\b", re.I)
DIVISION_TITLE = re.compile(r"\b(?:the\s+)?division\s*2\b|\btd2\b", re.I)
VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}\Z")
RESTREAM_BOILERPLATE = re.compile(
    r"(?i)^\s*made with restream\.\s*livestream on 30\+ platforms at once via https?://restream\.io\s*"
)


def clean_summary(text):
    """Strip platform boilerplate that YouTube puts at the top of descriptions."""
    text = RESTREAM_BOILERPLATE.sub("", text or "").strip()
    for paragraph in re.split(r"\n\s*\n", text):
        lines = [
            line.strip() for line in paragraph.splitlines()
            if line.strip() and not line.lstrip().startswith(("#", "http://", "https://"))
        ]
        lines = [line for line in lines if not re.search(
            r"(?i)^(?:welcome back,?\s*agents!?\W*|(?:today['’]s loot|reset countdown|server status|full guide[^:]*)\s*:?\s*https?://.*)$|\[build / loadout\]",
            line,
        )]
        if lines:
            return re.sub(r"\*\*([^*]+)\*\*", r"\1", " ".join(lines))
    return ""


def is_live_stream(title, description="", metadata=None):
    """Detect recorded live streams; ignore videos that merely say a game event is live."""
    metadata = metadata or {}
    if metadata.get("is_live") or metadata.get("was_live") or metadata.get("live_status") in {"is_live", "was_live", "post_live", "is_upcoming"}:
        return True
    if metadata.get("live_status") == "not_live":
        return False
    t = (title or "").lower()
    d = (description or "").lower()
    if re.match(r"^(?:poe\s*2|path of exile 2)\s+live\s*[|–—:-]", t):
        return True
    return bool(re.match(r"^(?:🔴\s*)?live\b|^the division 2\s*(?:[:|–-]\s*)?(?:🔴\s*)?live\b", t)) or any(
        k in d for k in ("livestream on 30+", "live stream |", "live stream –", "🔴 live")
    )


def detect_game(title, description=""):
    """Identify the played game from the YouTube title and description.

    GTA uploads share words like 'mission' and 'walkthrough' with Division 2,
    so game detection must run before the activity keyword rules.
    """
    title = title or ""
    if re.search(r"\b(?:poe\s*2|path of exile 2)\b", title, re.I):
        return "path-of-exile-2"
    if GTA_TITLE.search(title):
        return "gta"
    if DIVISION_TITLE.search(title):
        return "division-2"
    return "gta" if GTA_TITLE.search(description or "") else "division-2"


def classify(title, description="", metadata=None):
    t = title.lower()
    if is_live_stream(title, description, metadata):
        return ("live stream", "live")
    if detect_game(title, description) == "gta":
        return ("Grand Theft Auto", "gta")
    if "scout" in t or "manhunt" in t:
        return ("manhunt", "manhunt")
    if any(k in t for k in PVP_KEYWORDS):
        return ("pvp/archive clip", "pvp")
    if any(k in t for k in ESCALATION_KEYWORDS) or re.search(r"\btier\s+[1-9]\d*\b", t):
        return ("escalation run", "escalation")
    # Fallback only: description must never override a title match above.
    d = (description or "").lower()
    if d:
        if "scout" in d or "manhunt" in d:
            return ("manhunt", "manhunt")
        if any(k in d for k in PVP_KEYWORDS):
            return ("pvp/archive clip", "pvp")
        if any(k in d for k in ESCALATION_KEYWORDS):
            return ("escalation run", "escalation")
    return ("side activity", "side")


def clean_mission(title, video_id=""):
    # An independently verified mission, not a guess from a loadout title.
    if video_id == "XBlqievcyCU":
        return "American History Museum"
    m = re.sub(r"(?i)^the division 2\s*", "", title).strip(" |–—:-")
    m = m.split("|")[0].strip()
    return shorten_title(m) if m else "Division 2 Gameplay"


def shorten_title(text):
    """Keep a complete clause when available; otherwise signal shortening."""
    if len(text) <= 60:
        return text
    # Do not keep a partial parenthetical qualifier.
    candidate = text[:59].rsplit(" ", 1)[0].rstrip(" |–—:,-")
    for left, right in (("(", ")"), ("[", "]")):
        if candidate.count(left) > candidate.count(right):
            candidate = candidate[:candidate.rfind(left)].rstrip(" |–—:,-")
    return candidate + "…" if candidate else text[:59] + "…"


def site_title(title):
    t = re.sub(r"\s+", " ", title).strip()
    live = re.match(r"^(?:poe\s*2|path of exile 2)\s+live\s*[|–—:-]\s*(.+)", t, re.I)
    if live:
        detail = live[1]
        day = re.search(r"\bDay\s+(\d+)\b", detail, re.I)
        prefix = "Path of Exile 2" + (f" Day {day[1]}" if day else " Live")
        if day:
            detail = (detail[:day.start()] + detail[day.end():]).strip(" ()|–—•:-")
        if detail:
            t = f"{prefix} | {detail}"
            return shorten_title(t)
    if len(t) <= 60:
        return t
    parts = re.split(r"\s+[|–—]\s+", t)
    # A franchise-only prefix is not a meaningful video title.
    generic = re.compile(r"(?:the\s+)?division\s*2|td2|gta\s*(?:3|iii)|path of exile 2|poe\s*2", re.I)
    if len(parts) > 1 and generic.fullmatch(parts[0]):
        parts = parts[1:]
    main = " | ".join(parts)
    if len(main) <= 60:
        return main
    if len(parts) > 1 and len(parts[0]) <= 60:
        return parts[0]
    return shorten_title(main)


def tags_for(title, cluster):
    words = re.findall(r"[a-z0-9]+", title.lower())
    tags = [w for w in words if w not in STOPWORDS and len(w) > 2]
    seen, out = set(), []
    for w in tags:
        if w not in seen:
            seen.add(w)
            out.append(w)
        if len(out) >= 8:
            break
    return out


def slugify(title, video_id):
    s = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:50].strip("-")
    return s or video_id


def fetch_rss(max_attempts=3):
    req = urllib.request.Request(RSS_URL, headers={"User-Agent": "RaigulusDiscover/1.0"})
    last_error = None
    for attempt in range(1, max_attempts + 1):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                xml_text = r.read().decode("utf-8")
            break
        except Exception as err:  # YouTube feeds 404 intermittently from datacenter IPs
            last_error = err
            print(f"RSS attempt {attempt}/{max_attempts} failed: {err}")
            time.sleep(10 * attempt)
    else:
        print(f"RSS unavailable after {max_attempts} attempts ({last_error}); skipping run.")
        return []
    # Strip namespaces (YouTube varies prefixes) for robust parsing.
    xml_text = re.sub(r'\sxmlns(:\w+)?="[^"]*"', "", xml_text)
    xml_text = re.sub(r"<(/?)(\w+):", r"<\1", xml_text)
    root = ET.fromstring(xml_text)
    ns = {"m": "http://search.yahoo.com/mrss/"}
    items = []
    for e in root.findall("entry"):
        vid = (e.findtext("id") or "").split(":")[-1]
        pub = e.findtext("published") or ""
        desc_el = e.find("group/description")
        items.append({
            "video_id": vid,
            "title": e.findtext("title") or "",
            "published": pub[:10],
            "description": (desc_el.text or "") if desc_el is not None else "",
        })
    return [i for i in items if i["video_id"]]


def fetch_public_video(video_id):
    """Read public watch metadata and verify ownership before a manual backfill."""
    if not VIDEO_ID.fullmatch(video_id):
        raise ValueError(f"Invalid YouTube video ID: {video_id!r}")
    request = urllib.request.Request(
        f"https://www.youtube.com/watch?v={video_id}",
        headers={"User-Agent": "Mozilla/5.0"},
    )
    with urllib.request.urlopen(request, timeout=15) as response:
        page = response.read().decode("utf-8")
    match = re.search(r"ytInitialPlayerResponse\s*=\s*", page)
    if not match:
        raise ValueError(f"YouTube player metadata unavailable for {video_id}")
    player, _ = json.JSONDecoder().raw_decode(page[match.end():])
    video = player.get("videoDetails", {})
    metadata = player.get("microformat", {}).get("playerMicroformatRenderer", {})
    broadcast = metadata.get("liveBroadcastDetails", {})
    if (video.get("videoId") != video_id or video.get("channelId") != CHANNEL_ID
            or video.get("isPrivate") is not False or metadata.get("isUnlisted") is not False
            or player.get("playabilityStatus", {}).get("status") != "OK"):
        raise ValueError(f"{video_id} is not a playable public Raigulus upload")
    published = metadata.get("publishDate", "")[:10]
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", published):
        raise ValueError(f"Publication date unavailable for {video_id}")
    live_status = (
        "is_live" if broadcast.get("isLiveNow")
        else "was_live" if broadcast.get("endTimestamp")
        else "is_upcoming" if broadcast and broadcast.get("startTimestamp")
        else "not_live"
    )
    description = video.get("shortDescription", "")
    return {
        "video_id": video_id, "title": video["title"], "published": published,
        "description": description,
        "metadata": {
            "title": video["title"], "duration": int(video.get("lengthSeconds") or 0),
            "description": description, "live_status": live_status,
        },
    }


def channel_durations(data):
    """Extract the visible duration badges from a public channel listing."""
    durations = {}
    stack = [data.get("contents", {})]
    while stack:
        node = stack.pop()
        if isinstance(node, list):
            stack.extend(node)
        if not isinstance(node, dict):
            continue
        stack.extend(node.values())
        listing = node.get("lockupViewModel", {})
        video = node.get("videoRenderer", {})
        video_id = listing.get("contentId") or video.get("videoId")
        if not video_id or not VIDEO_ID.fullmatch(video_id):
            continue
        overlays = listing.get("contentImage", {}).get("thumbnailViewModel", {}).get("overlays", [])
        badges = [
            badge.get("thumbnailBadgeViewModel", {}).get("text", "")
            for overlay in overlays
            for badge in overlay.get("thumbnailBottomOverlayViewModel", {}).get("badges", [])
        ]
        stamps = badges + [video.get("lengthText", {}).get("simpleText", "")]
        for stamp in stamps:
            if re.fullmatch(r"(?:\d+:)?\d{1,3}:[0-5]\d", stamp):
                durations[video_id] = sum(int(n) * 60**i for i, n in enumerate(reversed(stamp.split(":"))))
                break
    return durations


@lru_cache(maxsize=2)
def fetch_channel_durations(tab):
    request = urllib.request.Request(
        f"https://www.youtube.com/channel/{CHANNEL_ID}/{tab}",
        headers={"User-Agent": "Mozilla/5.0"},
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            page = response.read().decode("utf-8")
        match = re.search(r"ytInitialData\s*=\s*", page)
        if match:
            data, _ = json.JSONDecoder().raw_decode(page[match.end():])
            return channel_durations(data)
    except (OSError, ValueError) as err:
        print(f"YouTube channel {tab} unavailable: {err}")
    return {}


def description_chapters(description, duration):
    """Read creator-written chapter blocks from the YouTube description."""
    chapters = []
    for line in description.splitlines():
        line = line.strip()
        if not line:
            continue
        match = re.fullmatch(r"((?:\d+:)?\d{1,3}:[0-5]\d)\s+(?:[-–—]\s+)?(.+)", line)
        if match:
            timestamp, title = match.groups()
            parts = [int(part) for part in timestamp.split(":")]
            if len(parts) == 2 or parts[1] < 60:
                start = sum(part * 60**i for i, part in enumerate(reversed(parts)))
                if start == 0 and len(chapters) < 3:
                    chapters = []
                next_start = chapters[-1]["start_time"] + 10 if chapters else 0
                if (start >= next_start if chapters else start == 0) and (
                    not duration or start <= duration - 10
                ):
                    chapters.append({"start_time": start, "title": title})
                    continue
        if len(chapters) >= 3:
            return chapters
        chapters = []
    return chapters if len(chapters) >= 3 else []


def refresh_known_video(record, item):
    page_path = ROOT / record["url"].removeprefix(BASE_URL).strip("/") / "index.html"
    if not page_path.is_file():
        return
    page = page_path.read_text(encoding="utf-8")
    if "<tr><th>Duration</th><td>" not in page:
        return
    meta = item.get("metadata", {})
    if meta.get("live_status") in {"is_live", "is_upcoming", "post_live"}:
        return
    duration = int(meta.get("duration") or 0)
    stored = str(record.get("duration") or "")
    stored_seconds = int(stored) if stored.isdigit() else 0
    if not duration and (not stored or stored_seconds):
        tab = "streams" if record.get("cluster") == "live stream" else "videos"
        listed = fetch_channel_durations(tab).get(item["video_id"], 0)
        # The badge can round up by a second compared with the player response.
        if listed and (not stored_seconds or abs(listed - stored_seconds) > 1):
            duration = listed
    chapters = description_chapters(item["description"], duration or stored_seconds)
    # RSS can omit description data. Preserve existing chapters on fallback.
    updated = update_video_details(page, record, duration, chapters if meta or chapters else None)
    if updated != page:
        page_path.write_text(updated, encoding="utf-8")
        print(f"REFRESH: {record['title']}")


def public_metadata(video_id):
    try:
        return fetch_public_video(video_id)
    except (OSError, ValueError) as err:
        print(f"Public watch metadata unavailable for {video_id}: {err}")
        return None


def fetch_meta(video_id):
    url = f"https://www.youtube.com/watch?v={video_id}"
    commands = [
        ["yt-dlp", "--no-warnings", "--skip-download", "--dump-json", url],
        # Fallback for machines where the console script is blocked or missing
        # (e.g. Windows Smart App Control blocks the unsigned yt-dlp.exe,
        # while the signed python.exe may still run the module).
        [sys.executable, "-m", "yt_dlp", "--no-warnings", "--skip-download",
         "--dump-json", url],
    ]
    for cmd in commands:
        try:
            out = subprocess.run(
                cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        except (OSError, subprocess.SubprocessError) as err:
            print(f"yt-dlp launch failed for {video_id} ({cmd[0]}): {err}")
            continue
        if out.returncode != 0:
            print(f"yt-dlp failed for {video_id}: {out.stderr[:200]}")
            continue
        try:
            return json.loads(out.stdout)
        except json.JSONDecodeError:
            continue
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", action="append", default=[], metavar="VIDEO_ID",
                        help="Add or refresh a public upload owned by the channel. Repeat as needed.")
    options = parser.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    except (AttributeError, ValueError):
        pass
    videos_path = ROOT / "assets" / "data" / "videos.json"
    videos = json.loads(videos_path.read_text(encoding="utf-8"))
    known = {}
    for record in videos:
        url = record.get("youtube_url", "")
        match = re.search(r"(?:v=|/shorts/)([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])", url)
        if match:
            known[match[1]] = record

    original = json.dumps(videos)
    if options.video:
        incoming = []
        rss_items = None
        for video_id in dict.fromkeys(options.video):
            item = public_metadata(video_id)
            if item is None:
                if rss_items is None:
                    rss_items = {entry["video_id"]: entry for entry in fetch_rss(max_attempts=1)}
                item = rss_items.get(video_id)
                if item is None:
                    raise ValueError(f"Cannot verify {video_id} as a public Raigulus upload")
            incoming.append(item)
    else:
        cutoff = (date.today() - timedelta(days=MAX_AGE_DAYS)).isoformat()
        incoming = [item for item in fetch_rss() if item["published"] >= cutoff]

    fresh = []
    for item in incoming:
        video_id = item["video_id"]
        if video_id not in known:
            fresh.append(item)
            continue
        refresh_known_video(known[video_id], item)

    if json.dumps(videos) != original:
        dump_json(videos_path, videos)
    print(f"Checked {len(incoming)} uploads, {len(fresh)} new")
    if not fresh:
        return 0
    specs = []
    status_path = ROOT / "assets" / "data" / "live-stream-status.json"
    status = json.loads(status_path.read_text(encoding="utf-8")) if status_path.is_file() else {}
    known_broadcasts = set(status.get("known_broadcasts", []))
    for item in fresh:
        video_id = item["video_id"]
        if video_id == status.get("video_id"):
            print(f"{video_id} is currently live; waiting for the archived replay.")
            continue
        meta = item.get("metadata") or fetch_meta(video_id)
        if not meta:
            public = public_metadata(video_id)
            meta = public["metadata"] if public else None
        if meta and meta.get("live_status") in {"is_live", "is_upcoming", "post_live"}:
            print("Live or still processing; waiting for the archived replay.")
            continue
        if not meta:
            # yt-dlp is bot-gated from datacenter IPs; fall back to RSS fields
            # so discovery never silently drops uploads.
            print(f"yt-dlp unavailable for {item['video_id']}; falling back to RSS fields")
            meta = {"title": item["title"], "duration": 0, "chapters": [],
                    "tags": [], "description": item["description"], "upload_date": ""}
        title = meta.get("title") or item["title"]
        description = meta.get("description") or item["description"] or ""
        classification = {**meta, "was_live": True} if video_id in known_broadcasts else meta
        if re.search(r"\b(?:poe\s*2|path of exile 2)\b", title, re.I) and not is_live_stream(title, description, classification):
            target = ROOT / "path-of-exile-2" / "videos.json"
            clips = json.loads(target.read_text(encoding="utf8"))
            if not any(row["id"] == video_id for row in clips):
                clips.append(dict(id=video_id, title=title, published=item["published"][:10]))
                dump_json(target, sorted(clips, key=lambda c: c["published"], reverse=True))
            continue
        cluster, playlist = classify(title, description, classification)
        game = detect_game(title, description)
        upload = str(meta.get("upload_date") or "")
        published = f"{upload[:4]}-{upload[4:6]}-{upload[6:]}" if len(upload) == 8 else item["published"]
        desc = clean_summary(description)
        duration = int(meta.get("duration") or 0)
        if not duration:
            tab = "streams" if cluster == "live stream" else "videos"
            duration = fetch_channel_durations(tab).get(video_id, 0)
        chapters = description_chapters(description, duration)
        specs.append({
            "slug": slugify(title, item["video_id"]),
            "title": site_title(title),
            "youtube_url": f"https://www.youtube.com/watch?v={item['video_id']}",
            "mission": site_title(title) if game == "path-of-exile-2" else clean_mission(title, video_id),
            "cluster": cluster,
            "game": game,
            "difficulty": "PvP" if cluster == "pvp/archive clip" else "",
            "target": "",
            "published_date": published,
            "duration_seconds": duration,
            "tags": tags_for(title, cluster),
            "summary": desc,
            "guide_summary": desc if len(desc) <= 360 else "",
            "playlist": playlist,
            "chapters": chapters or meta.get("chapters") or [],
            "sync_chapters": bool(chapters),
        })
    if not specs:
        print("No addable videos.")
        return 0
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(specs, f, ensure_ascii=False)
        spec_path = f.name
    for s in specs:
        print(f"NEW: {s['title']} [{s['cluster']}]")
    try:
        return subprocess.run([sys.executable, str(ROOT / "scripts" / "add_videos.py"), spec_path]).returncode
    finally:
        Path(spec_path).unlink(missing_ok=True)


if __name__ == "__main__":
    raise SystemExit(main())

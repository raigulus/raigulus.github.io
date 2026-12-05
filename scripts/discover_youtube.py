#!/usr/bin/env python3
"""Discover new Raigulus YouTube uploads and add them to the site.

Pipeline: channel RSS -> diff vs videos.json -> yt-dlp metadata ->
new_videos.json spec -> scripts/add_videos.py -> site pages + sitemaps.

No secrets needed (public RSS + public video metadata).
"""

import json
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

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
GTA_KEYWORDS = ("gta 3", "gta iii", "gta 6", "grand theft auto", "liberty city", "gta v", "gta 5")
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
    return bool(re.match(r"^(?:🔴\s*)?live\b|^the division 2\s*(?:[:|–-]\s*)?(?:🔴\s*)?live\b", t)) or any(
        k in d for k in ("livestream on 30+", "live stream |", "live stream –", "🔴 live")
    )


def detect_game(title, description=""):
    """Identify the played game from the YouTube title and description.

    GTA uploads share words like 'mission' and 'walkthrough' with Division 2,
    so game detection must run before the activity keyword rules.
    """
    text = f"{title or ''} {description or ''}".lower()
    if any(k in text for k in GTA_KEYWORDS):
        return "gta"
    return "division-2"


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
    if any(k in t for k in ESCALATION_KEYWORDS):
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


def clean_mission(title):
    m = re.sub(r"(?i)^the division 2\s*", "", title).strip()
    m = m.split("|")[0].strip()
    return m[:60] or "Division 2 Gameplay"


def site_title(title):
    t = re.sub(r"\s+", " ", title).strip()
    if len(t) <= 60:
        return t
    cut = t[:57].rsplit(" ", 1)[0]
    return cut[:57]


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
                cmd, capture_output=True, text=True, timeout=120)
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
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    except (AttributeError, ValueError):
        pass
    videos = json.loads((ROOT / "assets" / "data" / "videos.json").read_text(encoding="utf-8"))
    known = set()
    for v in videos:
        url = v.get("youtube_url", "")
        m = re.search(r"v=([A-Za-z0-9_-]{6,})", url) or re.search(r"/shorts/([A-Za-z0-9_-]{6,})", url)
        if m:
            known.add(m.group(1))
    fresh = [i for i in fetch_rss() if i["video_id"] not in known]
    print(f"RSS videos checked, {len(fresh)} new")
    if not fresh:
        return 0
    from datetime import date, timedelta
    cutoff = (date.today() - timedelta(days=MAX_AGE_DAYS)).isoformat()
    fresh = [i for i in fresh if (i.get("published") or "") >= cutoff]
    print(f"{len(fresh)} within {MAX_AGE_DAYS}d window")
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
        meta = fetch_meta(video_id)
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
        cluster, playlist = classify(title, description, classification)
        game = detect_game(title, description)
        upload = str(meta.get("upload_date") or "")
        published = f"{upload[:4]}-{upload[4:6]}-{upload[6:]}" if len(upload) == 8 else item["published"]
        desc = clean_summary(meta.get("description") or item["description"] or "")
        specs.append({
            "slug": slugify(title, item["video_id"]),
            "title": site_title(title),
            "youtube_url": f"https://www.youtube.com/watch?v={item['video_id']}",
            "mission": clean_mission(title),
            "cluster": cluster,
            "game": game,
            "difficulty": "PvP" if cluster == "pvp/archive clip" else "",
            "target": "",
            "published_date": published,
            "duration_seconds": int(meta.get("duration") or 0),
            "tags": tags_for(title, cluster),
            "summary": desc,
            "guide_summary": desc if len(desc) <= 360 else "",
            "playlist": playlist,
            "chapters": meta.get("chapters") or [],
        })
    if not specs:
        print("No addable videos.")
        return 0
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(specs, f, ensure_ascii=False)
        spec_path = f.name
    for s in specs:
        print(f"NEW: {s['title']} [{s['cluster']}]")
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "add_videos.py"), spec_path])
    return r.returncode


if __name__ == "__main__":
    raise SystemExit(main())

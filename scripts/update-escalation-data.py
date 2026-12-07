#!/usr/bin/env python3
import argparse
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path


BASE_URL = "https://raigulus.github.io"
HOST = "raigulus.github.io"
USER_AGENT = "RaigulusGuideDataBot/1.0 (+https://raigulus.github.io/division-2/server-status/)"
PRIMARY_SOURCE_URL = os.environ.get("ESCALATION_PRIMARY_SOURCE_URL", "").strip()
PROTOTRACK_PUBLIC_URL = "https://prototrack.gg/target-loot/target-loot.php"
PROTOTRACK_HOSTS = {"prototrack.gg", "www.prototrack.gg"}


def source_credit_url(source_url, fallback=PROTOTRACK_PUBLIC_URL):
    """Link to the public provider page or the origin of another feed.

    The configured feed path and query may contain credentials.
    """
    parts = urllib.parse.urlsplit(source_url or "")
    if parts.scheme in ("http", "https") and parts.netloc:
        netloc = parts.hostname or ""
        if netloc in PROTOTRACK_HOSTS:
            return PROTOTRACK_PUBLIC_URL
        if parts.port:
            netloc = f"{netloc}:{parts.port}"
        return urllib.parse.urlunsplit((parts.scheme, netloc, "", "", ""))
    return fallback


def source_credit_label(source_url, fallback="ProtoTrack"):
    host = urllib.parse.urlsplit(source_credit_url(source_url)).hostname or ""
    if not host or host in PROTOTRACK_HOSTS:
        return fallback
    return host[4:] if host.startswith("www.") else host
SECONDARY_VENDOR_SNAPSHOT_URL = os.environ.get("DIVISION2_VENDOR_SNAPSHOT_URL", "").strip()
DAILY_SNAPSHOT_RESET_HOUR_UTC = 8
DAILY_SNAPSHOT_GRACE_MINUTES = 60
NEXT_UPDATE_LABEL = 'After 08:00 UTC, when the source publishes'
VENDOR_REFRESH_INTERVAL_HOURS = 12
DIVISION2_STATUS_SOURCE_LABEL = "Official Ubisoft service status"
DIVISION2_STATUS_SOURCE_URL = "https://ubistatic-a.akamaihd.net/0115/tctd2/status.html"
# Targeted-loot data is pulled from the ProtoTrack community feed behind
# ESCALATION_PRIMARY_SOURCE_URL. ProtoTrack asks for a visible on-page credit,
# so it is rendered into every page that displays the snapshot.
#
# The credit is derived from the configured source instead of being hardcoded,
# so it cannot silently drift away from where the data really came from.
# Publish the public provider link, never the configured feed URL.
LOOT_DATA_SOURCE_URL = source_credit_url(PRIMARY_SOURCE_URL)
LOOT_DATA_SOURCE_LABEL = source_credit_label(PRIMARY_SOURCE_URL)
DIVISION2_STATUS_API_URL = (
    "https://public-ubiservices.ubi.com/v1/applications/gameStatuses?"
    "applicationIds=6c6b8cd7-d901-4cd5-8279-07ba92088f06,"
    "6f220906-8a24-4b6a-a356-db5498501572,"
    "7d9bbf16-d76d-43e1-9e82-1e64b4dd5543,"
    "42e81559-1fbc-42cd-bd12-e42460f9aaeb"
)
UBISOFT_PUBLIC_APP_ID = "5c5d3b21-e1fc-4460-9213-87b4cd440d44"
DISCORD_BOT_TOKEN = os.environ.get("DISCORD_BOT_TOKEN", "").strip()
DISCORD_LOOT_CHANNEL_ID = "1528506012900917268"
DISCORD_LOOT_ROLE_MENTION = "<@&1532384877557846057>"
DISCORD_LOOT_EMBED_COLOR = 15895592
DISCORD_VIDEOS_CHANNEL_ID = "1528506023642398782"
DISCORD_VIDEOS_EMBED_COLOR = 16711680
DISCORD_STATUS_CHANNEL_ID = os.environ.get("DISCORD_STATUS_CHANNEL_ID", "").strip()
DISCORD_STATUS_OK_COLOR = 3066993
DISCORD_STATUS_WARN_COLOR = 15105570
DISCORD_STATUS_BAD_COLOR = 15158332


def utc_now():
    return datetime.now(timezone.utc)


def add_cache_buster(url):
    parts = urllib.parse.urlsplit(url)
    query = urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
    query.append(("raigulus_cache_bust", str(int(utc_now().timestamp()))))
    return urllib.parse.urlunsplit(
        (parts.scheme, parts.netloc, parts.path, urllib.parse.urlencode(query), parts.fragment)
    )


# Loot feeds are plain text of a few kilobytes. Unbounded reads let a hostile or
# broken source exhaust the CI runner, so every response is cut off before decoding.
MAX_RESPONSE_BYTES = 2 * 1024 * 1024


def read_limited(response, max_bytes=MAX_RESPONSE_BYTES):
    """Reject an oversized body before decoding it.

    Reads one byte past the limit so "exactly at the limit" stays valid.
    """
    payload = response.read(max_bytes + 1)
    if len(payload) > max_bytes:
        raise ValueError(f"Source response exceeded the {max_bytes} byte limit")
    return payload


def fetch_text(url, timeout=15):
    request = urllib.request.Request(
        add_cache_buster(url),
        headers={
            "User-Agent": USER_AGENT,
            "Cache-Control": "no-cache",
            "Pragma": "no-cache",
        },
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return read_limited(response).decode("utf-8", errors="replace")


def fetch_json(url, timeout=15):
    request = urllib.request.Request(
        add_cache_buster(url),
        headers={
            "User-Agent": USER_AGENT,
            "Ubi-AppId": UBISOFT_PUBLIC_APP_ID,
            "Cache-Control": "no-cache",
            "Pragma": "no-cache",
        },
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(read_limited(response).decode("utf-8", errors="replace"))


def repo_paths():
    cwd = Path.cwd()
    if (cwd / "work" / "input").exists():
        input_path = cwd / "work" / "input" / "escalation-target-loot.json"
        site_dir = Path(os.environ.get("RAIGULUS_SITE_DIR", cwd / "work" / "deploy" / "raigulus.github.io"))
    else:
        input_path = None
        site_dir = cwd
    return input_path, site_dir


def parse_primary_source_text(text):
    data = {
        "date": "",
        "rotation": "",
        "missions": [],
        "vendor_caches": [],
        "last_updated": "",
        "last_checked": "",
        "parsed_at": "",
        "status": "ok",
    }
    section = ""
    seen_missions_header = False
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        lower = line.lower()
        if lower == "missions:":
            section = "missions"
            seen_missions_header = True
            continue
        if lower == "vendor caches:":
            section = "vendor_caches"
            continue
        if line.startswith("Date:"):
            data["date"] = line.split(":", 1)[1].strip()
            continue
        if line.startswith("Rotation:"):
            data["rotation"] = line.split(":", 1)[1].strip()
            continue
        if line.startswith("Last updated:"):
            data["last_updated"] = line.split(":", 1)[1].strip()
            continue
        if line.startswith("Source:"):
            continue
        if line.startswith("- ") and ":" in line:
            key, value = line[2:].split(":", 1)
            if section == "missions":
                data["missions"].append({"mission": key.strip(), "loot": value.strip()})
            elif section == "vendor_caches":
                data["vendor_caches"].append({"type": key.strip(), "item": value.strip()})

    # A reshaped feed would otherwise parse into an empty snapshot that still
    # looks healthy. These checks turn a silent format change into an error that
    # fetch_primary catches and reports while the previous snapshot stays live.
    if not seen_missions_header:
        raise ValueError("Source text has no 'Missions:' header; feed format changed")
    if not data["missions"]:
        raise ValueError("Source text contained a Missions section but no mission rows")
    if not parse_snapshot_date(data["date"]):
        raise ValueError(f"Source date {data['date']!r} is missing or unparseable")
    return data


def clean_vendor_text(value, limit):
    value = re.sub(r"\s+", " ", str(value or "")).strip()
    return value[:limit]


def parse_vendor_snapshot_json(text, checked_at):
    """Accept a small, dated, permission-based vendor highlight feed only.

    This deliberately ignores source URLs, raw descriptions, and full inventories.
    """
    payload = json.loads(text)
    if not isinstance(payload, dict):
        raise ValueError("Vendor snapshot must be a JSON object")

    source_date = parse_snapshot_date(payload.get("date") or payload.get("week_of"))
    if not source_date:
        raise ValueError("Vendor snapshot is missing a valid date")
    if abs((checked_at.date() - source_date).days) > 9:
        raise ValueError("Vendor snapshot date is outside the current weekly window")

    entries = payload.get("highlights") or payload.get("vendors") or []
    if not isinstance(entries, list):
        raise ValueError("Vendor highlights must be a list")

    highlights = []
    for entry in entries[:8]:
        if not isinstance(entry, dict):
            continue
        vendor = clean_vendor_text(entry.get("vendor") or entry.get("location"), 72)
        item = clean_vendor_text(entry.get("item") or entry.get("name"), 112)
        note = clean_vendor_text(entry.get("note") or entry.get("kind"), 112)
        if vendor and item:
            row = {"vendor": vendor, "item": item}
            if note:
                row["note"] = note
            highlights.append(row)
    if not highlights:
        raise ValueError("Vendor snapshot did not contain usable highlights")

    return {
        "vendor_highlights": highlights,
        "vendor_highlights_status": "ok",
        "vendor_highlights_checked": checked_at.strftime("%Y-%m-%d %H:%M UTC"),
        "vendor_highlights_date": source_date.isoformat(),
        "vendor_highlights_note": "Current dated vendor highlights are available.",
    }


def parse_vendor_source_page(text, source_url, checked_at):
    """Derive a small named-item watch from a dated public vendor page.

    The generated output intentionally contains neither the source URL nor a
    full inventory. It is limited to a few named-item highlights.
    """
    paths = re.findall(r"loadData\(['\"]([^'\"]*(?:gear|weapons)\.json\?\d{8})['\"]\)", text)
    if not paths:
        raise ValueError("Vendor page did not expose dated gear and weapon data")

    date_match = re.search(r"\.json\?(\d{8})", paths[0])
    if not date_match:
        raise ValueError("Vendor page did not expose a snapshot date")
    source_date = datetime.strptime(date_match.group(1), "%Y%m%d").date()
    if abs((checked_at.date() - source_date).days) > 9:
        raise ValueError("Vendor page snapshot is outside the current weekly window")

    highlights = []
    for path in paths:
        payload = json.loads(fetch_text(urllib.parse.urljoin(source_url, path)))
        if not isinstance(payload, list):
            continue
        kind = "Named gear" if "gear.json" in path else "Named weapon"
        for entry in payload:
            if not isinstance(entry, dict) or entry.get("rarity") != "header-named":
                continue
            vendor = clean_vendor_text(entry.get("vendor"), 72)
            item = clean_vendor_text(entry.get("name"), 112)
            if vendor and item:
                highlights.append({"vendor": vendor, "item": item, "note": kind})

    if not highlights:
        raise ValueError("Vendor page did not contain named-item highlights")

    return {
        "vendor_highlights": highlights[:8],
        "vendor_highlights_status": "ok",
        "vendor_highlights_checked": checked_at.strftime("%Y-%m-%d %H:%M UTC"),
        "vendor_highlights_date": source_date.isoformat(),
        "vendor_highlights_note": "Current dated vendor highlights are available.",
    }


def parse_snapshot_date(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).strip()).date()
    except ValueError:
        return None


def apply_target_loot_freshness(data, checked_at):
    reset = checked_at.replace(hour=DAILY_SNAPSHOT_RESET_HOUR_UTC, minute=0, second=0, microsecond=0)
    active_date = (reset if checked_at >= reset else reset - timedelta(days=1)).date()
    data["next_expected_update"] = NEXT_UPDATE_LABEL
    snapshot_date = parse_snapshot_date(data.get("date"))

    if data.get("error") or data.get("status") == "error":
        data["status"] = "stale" if data.get("missions") else "error"
        data["snapshot_note"] = "Source check failed. The table shows the last available snapshot."
    elif not snapshot_date:
        data["status"] = "pending"
        data["snapshot_note"] = "Waiting for a dated snapshot for the current loot rotation."
    elif snapshot_date > active_date:
        data["status"] = "pending"
        data["snapshot_note"] = "This is an upcoming rotation. The current rotation ends at the daily game reset."
    elif snapshot_date == active_date:
        data["status"] = "ok"
        data["snapshot_note"] = "This snapshot matches the current daily loot rotation."
    elif checked_at >= reset and checked_at < reset + timedelta(minutes=DAILY_SNAPSHOT_GRACE_MINUTES):
        data["status"] = "pending"
        data["snapshot_note"] = "The game has reset. The table shows the previous snapshot until the source publishes the new rotation."
    else:
        data["status"] = "stale"
        data["snapshot_note"] = "The source has yet to publish the current rotation. The table shows the last available snapshot."
    return data


def read_existing(input_path, site_dir):
    candidates = []
    if input_path:
        candidates.append(input_path)
    candidates.append(site_dir / "assets" / "data" / "escalation-target-loot.json")
    for path in candidates:
        if path.exists():
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                continue
    return {}


def fetch_primary(existing):
    if not PRIMARY_SOURCE_URL:
        data = dict(existing) if existing else {}
        data.setdefault("missions", [])
        data.setdefault("vendor_caches", [])
        sanitize_public_data(data)
        data["status"] = "stale" if data.get("missions") else "pending"
        return data, "Primary source URL is not configured"
    try:
        text = fetch_text(PRIMARY_SOURCE_URL)
        data = sanitize_public_data(parse_primary_source_text(text))
        previous_date = parse_snapshot_date(existing.get("date"))
        incoming_date = parse_snapshot_date(data.get("date"))
        if not data["missions"] or (previous_date and incoming_date < previous_date):
            raise ValueError("Source returned empty or older mission data")
        return data, None
    except Exception as error:
        data = dict(existing) if existing else {}
        data.setdefault("missions", [])
        data.setdefault("vendor_caches", [])
        sanitize_public_data(data)
        data["status"] = "stale" if data.get("missions") else "error"
        return data, "Primary loot source check failed (" + type(error).__name__ + ")"


def fetch_vendor_highlights(existing, checked_at):
    if not SECONDARY_VENDOR_SNAPSHOT_URL:
        return {}, None
    existing_highlights = existing.get("vendor_highlights") if isinstance(existing, dict) else []
    previous_check = str(existing.get("vendor_highlights_checked") or "") if isinstance(existing, dict) else ""
    if isinstance(existing_highlights, list) and existing_highlights and previous_check:
        try:
            checked_before = datetime.strptime(previous_check, "%Y-%m-%d %H:%M UTC").replace(tzinfo=timezone.utc)
            if (checked_at - checked_before).total_seconds() < VENDOR_REFRESH_INTERVAL_HOURS * 3600:
                return {}, None
        except ValueError:
            pass
    try:
        text = fetch_text(SECONDARY_VENDOR_SNAPSHOT_URL)
        if text.lstrip().startswith(("{", "[")):
            return parse_vendor_snapshot_json(text, checked_at), None
        return parse_vendor_source_page(text, SECONDARY_VENDOR_SNAPSHOT_URL, checked_at), None
    except Exception as error:
        if isinstance(existing_highlights, list) and existing_highlights:
            return {
                "vendor_highlights": existing_highlights[:8],
                "vendor_highlights_status": "stale",
                "vendor_highlights_checked": checked_at.strftime("%Y-%m-%d %H:%M UTC"),
                "vendor_highlights_date": str(existing.get("vendor_highlights_date") or ""),
                "vendor_highlights_note": "Latest vendor highlight check failed; showing the last dated snapshot.",
            }, f"{type(error).__name__}: {error}"
        return {
            "vendor_highlights": [],
            "vendor_highlights_status": "pending",
            "vendor_highlights_checked": checked_at.strftime("%Y-%m-%d %H:%M UTC"),
            "vendor_highlights_date": "",
            "vendor_highlights_note": "Waiting for the first dated vendor highlight snapshot.",
        }, f"{type(error).__name__}: {error}"


# Feeds describe a handful of missions and vendor caches, never thousands. Rows
# beyond these caps are dropped instead of rendered so a bloated payload cannot
# flood the guide pages.
MAX_MISSION_ROWS = 24
MAX_VENDOR_CACHE_ROWS = 24
MAX_VENDOR_HIGHLIGHTS = 8

MISSION_FIELD_LIMITS = {"mission": 72, "loot": 112}
VENDOR_CACHE_FIELD_LIMITS = {"type": 72, "item": 112}
VENDOR_HIGHLIGHT_FIELD_LIMITS = {"vendor": 72, "item": 112, "note": 112}

# Turns the data source into an advertising surface: URLs, contact details and
# boost/service spam. Genuine loot names never contain these. The tag pattern
# keeps raw markup out of committed JSON even though esc() already neutralises
# it at render time.
CONTAMINATION_PATTERNS = (
    re.compile(r"https?://", re.IGNORECASE),
    re.compile(r"\bwww\.", re.IGNORECASE),
    re.compile(r"\.(?:com|net|org|info|xyz|gg|io|co|ru|shop|site|link|online)\b", re.IGNORECASE),
    re.compile(r"\S+@\S+\.\S+"),
    re.compile(r"<[a-zA-Z!/?]"),
    re.compile(
        r"\b(?:cheap(?:est)?|boost(?:ing|s)?|discount(?:ed|s)?|coupon|promo(?:tion)?"
        r"|giveaway|sales?|free\s+(?:gems?|robux|cards?)|buy\s+now|order\s+now)\b",
        re.IGNORECASE,
    ),
)


def is_contaminated_value(value):
    text = str(value or "")
    return any(pattern.search(text) for pattern in CONTAMINATION_PATTERNS)


def sanitize_record_list(rows, field_limits, max_rows):
    if not isinstance(rows, list):
        return []
    clean_rows = []
    for row in rows[:max_rows]:
        if not isinstance(row, dict):
            continue
        clean_row = {}
        contaminated = False
        for field, limit in field_limits.items():
            value = clean_vendor_text(row.get(field), limit)
            if is_contaminated_value(value):
                contaminated = True
                break
            if value:
                clean_row[field] = value
        if clean_row and not contaminated:
            clean_rows.append(clean_row)
    return clean_rows


def sanitize_public_data(data):
    allowed_keys = {
        "date",
        "rotation",
        "missions",
        "vendor_caches",
        "vendor_highlights",
        "vendor_highlights_status",
        "vendor_highlights_checked",
        "vendor_highlights_date",
        "vendor_highlights_note",
        "last_updated",
        "last_checked",
        "parsed_at",
        "status",
        "fetched_at",
        "error",
        "snapshot_note",
        "next_expected_update",
    }
    sanitized = {key: value for key, value in data.items() if key in allowed_keys}
    if "missions" in sanitized:
        sanitized["missions"] = sanitize_record_list(
            sanitized["missions"], MISSION_FIELD_LIMITS, MAX_MISSION_ROWS
        )
    if "vendor_caches" in sanitized:
        sanitized["vendor_caches"] = sanitize_record_list(
            sanitized["vendor_caches"], VENDOR_CACHE_FIELD_LIMITS, MAX_VENDOR_CACHE_ROWS
        )
    if "vendor_highlights" in sanitized:
        sanitized["vendor_highlights"] = sanitize_record_list(
            sanitized["vendor_highlights"], VENDOR_HIGHLIGHT_FIELD_LIMITS, MAX_VENDOR_HIGHLIGHTS
        )
    data.clear()
    data.update(sanitized)
    return data


def read_existing_status(site_dir):
    path = site_dir / "assets" / "data" / "division-2-status.json"
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}
    return {}


def normalize_ubisoft_platform_status(status, is_maintenance):
    if is_maintenance:
        return "maintenance"
    status = (status or "").strip().lower()
    if status == "online":
        return "operational"
    if status == "interrupted":
        return "outage"
    if status == "degraded":
        return "problems"
    if status == "maintenance":
        return "maintenance"
    return "unknown"


def aggregate_platform_status(platforms):
    values = set(platforms.values())
    for status in ("outage", "maintenance", "problems", "unknown", "pending"):
        if status in values:
            return status
    if values and values == {"operational"}:
        return "operational"
    return "unknown"


def status_message(status):
    if status == "operational":
        return "Servers appear operational based on the checked official source."
    if status == "maintenance":
        return "Maintenance is indicated by the checked official source."
    if status == "problems":
        return "Service problems are indicated by the checked official source."
    if status == "outage":
        return "An outage is indicated by the checked official source."
    if status == "stale":
        return "Latest automated status check failed; showing stale data."
    return "Status could not be confirmed from the checked official source."


def sanitize_status_data(data):
    allowed_keys = {"status", "platforms", "message", "last_checked", "fetched_at", "source_label", "source_url", "error"}
    sanitized = {key: value for key, value in data.items() if key in allowed_keys}
    platforms = sanitized.get("platforms") if isinstance(sanitized.get("platforms"), dict) else {}
    status = str(sanitized.get("status") or "unknown").lower()
    sanitized["platforms"] = {
        "pc": str(platforms.get("pc") or "unknown").lower(),
        "playstation": str(platforms.get("playstation") or "unknown").lower(),
        "xbox": str(platforms.get("xbox") or "unknown").lower(),
    }
    sanitized["status"] = status
    sanitized.setdefault("message", status_message(status))
    sanitized.setdefault("last_checked", "Waiting for first automated check")
    sanitized.setdefault("fetched_at", "")
    sanitized["source_label"] = DIVISION2_STATUS_SOURCE_LABEL
    sanitized["source_url"] = DIVISION2_STATUS_SOURCE_URL
    data.clear()
    data.update(sanitized)
    return data


def fetch_division2_status(existing):
    try:
        payload = fetch_json(DIVISION2_STATUS_API_URL, timeout=15)
        game_statuses = payload.get("gameStatuses")
        if not isinstance(game_statuses, list) or not game_statuses:
            raise ValueError("No gameStatuses returned")
        platforms = {}
        platform_names = {"pc": "pc", "orbis": "playstation", "durango": "xbox"}
        for item in game_statuses:
            key = platform_names.get(str(item.get("platformType", "")).lower())
            if not key:
                continue
            platforms[key] = normalize_ubisoft_platform_status(item.get("status"), item.get("isMaintenance"))
        if not platforms:
            raise ValueError("No known platforms returned")
        for key in ("pc", "playstation", "xbox"):
            platforms.setdefault(key, "unknown")
        aggregate = aggregate_platform_status(platforms)
        data = {
            "status": aggregate,
            "platforms": platforms,
            "message": status_message(aggregate),
            "source_label": DIVISION2_STATUS_SOURCE_LABEL,
            "source_url": DIVISION2_STATUS_SOURCE_URL,
        }
        return data, None
    except Exception as error:
        data = dict(existing) if existing else {}
        data.setdefault("platforms", {"pc": "unknown", "playstation": "unknown", "xbox": "unknown"})
        data["status"] = "stale"
        data["message"] = status_message("stale")
        data["source_label"] = DIVISION2_STATUS_SOURCE_LABEL
        data["source_url"] = DIVISION2_STATUS_SOURCE_URL
        return data, f"{type(error).__name__}: {error}"


LOOT_STATUS_LABELS = {
    "ok": "Current rotation",
    "pending": "Waiting for current loot",
    "stale": "Previous rotation",
    "error": "Source unavailable",
}
LOOT_SLOT_ICONS = {
    "mask": "mask", "chest": "vest", "chest piece": "vest", "backpack": "backpack",
    "glove": "gloves", "gloves": "gloves", "holster": "holster",
    "kneepad": "kneepads", "kneepads": "kneepads",
}


def mission_key(name):
    return " ".join(name.lower().replace("&", " and ").split())


def loot_mission_media(site_dir):
    records = site_dir / "assets" / "data" / "videos.json"
    if not records.is_file():
        return {}
    media = {}
    ranked = {}
    kinds = {"mission": "Walkthrough", "legendary mission": "Legendary walkthrough", "invaded mission": "Invaded walkthrough"}
    priorities = {kind: index for index, kind in enumerate(kinds)}
    for record in sorted(json.loads(records.read_text(encoding="utf-8")), key=lambda r: r.get("published_date") or "", reverse=True):
        mission = record.get("mission")
        kind = record.get("cluster")
        url = record.get("url") or ""
        if not mission or kind not in kinds or not url.startswith(BASE_URL + "/division-2/videos/"):
            continue
        path = url.removeprefix(BASE_URL)
        if not (site_dir / path.strip("/") / "index.html").is_file():
            continue
        key = mission_key(mission)
        rank = priorities[kind]
        if key in ranked and ranked[key] <= rank:
            continue
        ranked[key] = rank
        video_id = urllib.parse.parse_qs(urllib.parse.urlsplit(record.get("youtube_url") or "").query).get("v", [""])[0]
        image = f"/assets/img/yt/{video_id}-mqdefault.jpg"
        if not (site_dir / image.lstrip("/")).is_file():
            image = ""
        media[key] = {"url": path, "image": image, "label": kinds[kind]}
    campaign = media.get("warlords of new york")
    if campaign:
        media["wall street"] = {**campaign, "label": "Campaign recording"}
    dcd_run = "/division-2/videos/dcd-headquarters-tier-4-escalation-with-bluescreen/"
    if (site_dir / dcd_run.strip("/") / "index.html").is_file():
        media["dcd headquarters"] = {
            "url": dcd_run,
            "image": "/assets/img/yt/o6EkKZIKrTc-hqdefault.jpg",
            "label": "Watch Tier 4 run",
            "build_url": "/division-2/build-maker/#eyJtIjoiUm95YWwgV29ya3MgTWFzayIsImMiOiJSb3lhbCBXb3JrcyBDaGVzdCIsImIiOiJMZW5nbW8gQmFja3BhY2siLCJnIjoiQ29udHJhY3RvcidzIEdsb3ZlcyIsImgiOiJMZW5nbW8gSG9sc3RlciIsImsiOiJGb3gncyBQcmF5ZXIiLCJ3MSI6IkJsdWVzY3JlZW4ifQ",
        }
    return media


def render_loot_cards(missions, media, esc):
    cards = []
    for item in missions:
        mission = item.get("mission") or "Mission"
        loot = item.get("loot") or "Pending"
        guide = media.get(mission_key(mission), {})
        image = guide.get("image")
        picture = f'<img src="{esc(image)}" alt="" width="320" height="180" decoding="async">' if image else ""
        icon = LOOT_SLOT_ICONS.get(loot.lower(), "backpack")
        links = [(guide["url"], guide["label"])] if guide else []
        if guide.get("build_url"):
            links.append((guide["build_url"], "Open Bluescreen build"))
        actions = " ".join(
            f'<a class="loot-card-link" href="{esc(url)}" aria-label="{esc(label + " for " + mission)}">'
            f'{esc(label)} <span aria-hidden="true">→</span></a>' for url, label in links
        )
        if actions:
            actions = f'<div class="loot-card-actions">{actions}</div>'
        cards.append(f"""          <li class="loot-mission-card">
            <div class="loot-card-art" aria-hidden="true">{picture}</div>
            <div class="loot-card-content">
              <h3>{esc(mission)}</h3>
              <p class="loot-card-target"><img src="/assets/img/build-maker/empty-{icon}.png" alt="" width="22" height="22">{esc(loot)}</p>
              {actions}
            </div>
          </li>""")
    return "\n".join(cards) or '<li class="loot-board-empty">Waiting for the first source check.</li>'


def render_loot_board(data, media, esc, cache_rows, highlights_block, last_checked):
    raw_status = data.get("status") or "pending"
    status = LOOT_STATUS_LABELS.get(raw_status, "Waiting for current loot")
    date = data.get("date") or "Date pending"
    note = data.get("snapshot_note") or ""
    if not note:
        note = "The rotation updates when the loot source publishes it."
    cards = render_loot_cards(data.get("missions") or [], media, esc)
    config = json.dumps({"missions": media, "slots": LOOT_SLOT_ICONS, "statuses": LOOT_STATUS_LABELS}).replace("<", "\\u003c")
    return f"""<!-- loot-live-start -->
        <section class="live-loot-hub loot-board" data-live-loot-hub data-loot-card-view data-live-loot-checked="{esc(last_checked)}" aria-labelledby="loot-today">
          <div class="loot-board-header">
            <div>
              <h2 id="loot-today">Escalation targeted loot</h2>
              <p class="loot-board-source">Targeted loot and cache rotation data from <a href="{esc(LOOT_DATA_SOURCE_URL)}"><strong>{esc(LOOT_DATA_SOURCE_LABEL)}</strong></a>.</p>
            </div>
            <div class="loot-board-clock">
              <a href="/division-2/reset/">Daily reset · 08:00 UTC</a>
              <time data-reset-hour="8" hidden></time>
            </div>
          </div>
          <div class="loot-board-state" data-loot-status="{esc(raw_status)}" role="status">
            <strong data-loot-field="freshness">{esc(status)}</strong>
            <span data-loot-field="date">{esc(date)}</span>
          </div>
          <p class="meta">Last checked <span data-loot-field="last_checked">{esc(last_checked)}</span>.</p>
          <p class="loot-board-notice" data-loot-field="snapshot_note"{' hidden' if raw_status == 'ok' else ''}>{esc(note)}</p>
          <ul class="loot-mission-grid" data-loot-mission-cards aria-label="Targeted loot by mission">
{cards}
          </ul>
          <h2 id="requisition-caches">Requisition Vendor caches</h2>
          <table class="facts"><tbody data-loot-caches>{cache_rows}</tbody></table>
{highlights_block}
          <details class="loot-board-details">
            <summary>Source and update times</summary>
            <table class="facts">
              <tr><th>Mission rotation</th><td data-loot-field="rotation">{esc(data.get('rotation') or 'Weekly mission rotation')}</td></tr>
              <tr{' hidden' if not data.get('last_updated') else ''}><th>Source snapshot updated</th><td data-loot-field="last_updated">{esc(data.get('last_updated'))}</td></tr>
              <tr><th>Update window</th><td data-loot-field="next_expected_update">{esc(data.get('next_expected_update') or NEXT_UPDATE_LABEL)}</td></tr>
            </table>
          </details>
          <script type="application/json" data-loot-board-config>{config}</script>
        </section>
<!-- loot-live-end -->"""


def render_live_html(data, marker, heading, intro, mission_heading, cache_heading, mission_media=None):
    def esc(value):
        return html.escape(str(value or ""), quote=True)

    missions = data.get("missions") or []
    caches = data.get("vendor_caches") or []
    highlights = data.get("vendor_highlights") or []
    last_updated = data.get("last_checked") or data.get("last_updated") or data.get("fetched_at") or "Waiting for first automated check"
    date_label = data.get("date") or "Current target loot date"
    mission_rows = "\n".join(
        f"<tr><th>{esc(item.get('mission', 'Mission'))}</th><td>{esc(item.get('loot', 'Target loot pending'))}</td></tr>"
        for item in missions
    ) or '<tr><th>Snapshot</th><td>Waiting for the first automated source check.</td></tr>'
    cache_rows = "\n".join(
        f"<tr><th>{esc(item.get('type', 'Cache'))}</th><td>{esc(item.get('item', 'Pending'))}</td></tr>"
        for item in caches
    ) or '<tr><th>Vendor Caches</th><td>Waiting for the first automated source check.</td></tr>'
    highlight_rows = "\n".join(
        f"<tr><th>{esc(item.get('vendor', 'Vendor'))}</th><td>{esc(item.get('item', 'Pending'))}{(' - ' + esc(item.get('note'))) if item.get('note') else ''}</td></tr>"
        for item in highlights
    )
    highlight_hidden = "" if highlight_rows else " hidden"
    highlights_block = f"""
        <div data-loot-highlights{highlight_hidden}>
          <h2>Vendor Watch</h2>
          <p>Short, dated vendor highlights. Full vendor inventories are not reproduced here.</p>
          <table class="facts"><tbody>{highlight_rows}</tbody></table>
        </div>"""
    if marker == "loot":
        return render_loot_board(data, mission_media or {}, esc, cache_rows, highlights_block, last_updated)
    source_hidden = "" if data.get("last_updated") else " hidden"
    note_hidden = "" if data.get("snapshot_note") else " hidden"
    return f"""<!-- {marker}-live-start -->
        <section class="live-loot-hub" data-live-loot-hub data-live-loot-checked="{esc(last_updated)}">
        <h2>{esc(heading)}</h2>
        <p>Loot data from <a href="{esc(LOOT_DATA_SOURCE_URL)}"><strong>{esc(LOOT_DATA_SOURCE_LABEL)}</strong></a>.</p>
        <p>{esc(intro)}</p>
        <table class="facts">
          <tr><th>Date</th><td data-loot-field="date">{esc(date_label)}</td></tr>
          <tr><th>Mission rotation</th><td data-loot-field="rotation">{esc(data.get('rotation') or 'Weekly mission rotation')}</td></tr>
          <tr><th>Target loot cadence</th><td>Daily</td></tr>
          <tr><th>Status</th><td data-loot-field="status">{esc(data.get('status') or 'pending')}</td></tr>
          <tr><th>Last checked</th><td data-loot-field="last_checked">{esc(last_updated)}</td></tr>
          <tr{source_hidden}><th>Source snapshot updated</th><td data-loot-field="last_updated">{esc(data.get('last_updated'))}</td></tr>
          <tr><th>Expected update window</th><td data-loot-field="next_expected_update">{esc(data.get('next_expected_update') or NEXT_UPDATE_LABEL)}</td></tr>
          <tr{note_hidden}><th>Update note</th><td data-loot-field="snapshot_note">{esc(data.get('snapshot_note'))}</td></tr>
          <tr><th>Snapshot</th><td>Automated daily loot check</td></tr>
        </table>
        <h2>{esc(mission_heading)}</h2>
        <table class="facts"><tbody data-loot-missions>{mission_rows}</tbody></table>
        <h2>{esc(cache_heading)}</h2>
        <table class="facts"><tbody data-loot-caches>{cache_rows}</tbody></table>
        {highlights_block}
        </section>
<!-- {marker}-live-end -->"""


def render_status_live_html(data):
    def esc(value):
        return html.escape(str(value or ""), quote=True)

    status = str(data.get("status") or "pending").lower()
    platforms = data.get("platforms") if isinstance(data.get("platforms"), dict) else {}
    labels = {
        "operational": "Operational",
        "maintenance": "Maintenance",
        "problems": "Problems",
        "outage": "Outage",
        "stale": "Stale",
        "pending": "Pending",
        "unknown": "Unknown",
    }
    platform_rows = "\n".join(
        f"<tr><th>{esc(label)}</th><td>{esc(labels.get(str(platforms.get(key, status)).lower(), 'Unknown'))}</td></tr>"
        for key, label in [("pc", "PC"), ("playstation", "PlayStation"), ("xbox", "Xbox")]
    )
    error_row = ""
    if data.get("error"):
        error_row = f"<tr><th>Last error</th><td>{esc(data.get('error'))}</td></tr>"
    lead = (
        "Servers appear operational. Check today's loot before you play."
        if status == "operational"
        else "Servers do not look clean right now based on public Ubisoft status pages."
    )
    return f"""<!-- division-2-status-live-start -->
        <h2>Current Server Status</h2>
        <p>{esc(lead)}</p>
        <table class="facts">
          <tr><th>Status</th><td><span class="status-chip status-{esc(status)}">{esc(labels.get(status, 'Unknown'))}</span></td></tr>
          <tr><th>Message</th><td>{esc(data.get('message') or status_message(status))}</td></tr>
          <tr><th>Last checked</th><td>{esc(data.get('last_checked') or 'Waiting for first automated check')}</td></tr>
          <tr><th>Source</th><td><a href="{esc(data.get('source_url') or DIVISION2_STATUS_SOURCE_URL)}">{esc(data.get('source_label') or DIVISION2_STATUS_SOURCE_LABEL)}</a></td></tr>
          <tr><th>ETA</th><td>Official ETA not detected from the checked source.</td></tr>
          {error_row}
        </table>
        <h2>Platform Status</h2>
        <table class="facts">{platform_rows}</table>
<!-- division-2-status-live-end -->"""


def update_page_block(site_dir, relative_page, marker, html_block):
    page = site_dir / relative_page
    if not page.exists():
        return False
    content = page.read_text(encoding="utf-8")
    pattern = re.compile(rf"<!-- {re.escape(marker)}-live-start -->.*?<!-- {re.escape(marker)}-live-end -->", re.S)
    if not pattern.search(content):
        return False
    page.write_text(pattern.sub(lambda _match: html_block, content), encoding="utf-8")
    return True


def update_pages(site_dir, data):
    blocks = [
        (
            Path("division-2/escalation/index.html"),
            "escalation",
            render_live_html(
                data,
                "escalation",
                "Escalation Loot Today",
                "Current Escalation loot snapshot. Mission locations can stay weekly, while target loot is checked for daily changes.",
                "Current Escalation Mission Target Loot",
                "Escalation Requisition Vendor Caches",
            ),
        ),
        (
            Path("division-2/loot/index.html"),
            "loot",
            render_live_html(
                data,
                "loot",
                "Targeted Loot Today",
                "Daily loot snapshot for players checking Division 2 loot today, targeted loot, loot map context, and farming routes.",
                "Current Targeted Loot Snapshot",
                "Current Escalation Requisition Vendor Caches",
                loot_mission_media(site_dir),
            ),
        ),
        (
            Path("division-2/prototype-gear/index.html"),
            "prototype-gear",
            render_live_html(
                data,
                "prototype-gear",
                "Prototype Gear and Vendor Snapshot",
                "Current cache and loot snapshot for Prototype Gear, Escalation vendor checks, and gear cache planning.",
                "Current Escalation Mission Loot",
                "Prototype Gear and Vendor Caches",
            ),
        ),
    ]
    changed = 0
    for page, marker, html_block in blocks:
        if update_page_block(site_dir, page, marker, html_block):
            changed += 1
    return changed


def update_status_page(site_dir, data):
    return update_page_block(
        site_dir,
        Path("division-2/server-status/index.html"),
        "division-2-status",
        render_status_live_html(data),
    )


def update_sitemap(site_dir):
    sitemap = site_dir / "sitemap.xml"
    if not sitemap.exists():
        return False
    today = utc_now().date().isoformat()
    content = sitemap.read_text(encoding="utf-8")
    updated = content
    for url in [
        f"{BASE_URL}/division-2/loot/",
        f"{BASE_URL}/division-2/server-status/",
        f"{BASE_URL}/division-2/escalation/",
        f"{BASE_URL}/division-2/prototype-gear/",
    ]:
        target = re.escape(url)
        pattern = re.compile(rf"(<loc>{target}</loc><lastmod>)([^<]+)(</lastmod>)")
        updated = pattern.sub(rf"\g<1>{today}\g<3>", updated)
    if updated != content:
        sitemap.write_text(updated, encoding="utf-8")
        return True
    return False


def find_indexnow_key(site_dir):
    for path in site_dir.glob("*.txt"):
        if re.fullmatch(r"[a-f0-9]{32}\.txt", path.name):
            value = path.read_text(encoding="utf-8").strip()
            if value:
                return value
    return ""


def read_discord_state(site_dir):
    path = site_dir / "assets" / "data" / "discord_loot_state.json"
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return {}


def write_discord_state(site_dir, state):
    path = site_dir / "assets" / "data" / "discord_loot_state.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state) + "\n", encoding="utf-8")


def read_discord_status_state(site_dir):
    path = site_dir / "assets" / "data" / "discord_status_state.json"
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return {}


def write_discord_status_state(site_dir, state):
    path = site_dir / "assets" / "data" / "discord_status_state.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state) + "\n", encoding="utf-8")


def read_videos_state(site_dir):
    path = site_dir / "assets" / "data" / "discord_videos_state.json"
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return {"posted_urls": []}


def write_videos_state(site_dir, state):
    path = site_dir / "assets" / "data" / "discord_videos_state.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def load_videos(site_dir):
    path = site_dir / "assets" / "data" / "videos.json"
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return []


def post_latest_videos_discord(site_dir):
    if not DISCORD_BOT_TOKEN:
        print("Discord videos post skipped: DISCORD_BOT_TOKEN not set")
        return False
    videos = load_videos(site_dir)
    if not videos:
        print("Discord videos post skipped: no videos found")
        return False
    state = read_videos_state(site_dir)
    posted_urls = set(state.get("posted_urls", []))
    now = utc_now()
    try:
        lookback_hours = int(os.environ.get("VIDEOS_LOOKBACK_HOURS") or 48)
    except ValueError:
        lookback_hours = 48
    cutoff = now.timestamp() - (lookback_hours * 3600)
    recent_videos = []
    for v in videos:
        if v.get("cluster") == "live stream":
            continue
        pub_date = v.get("published_date", "")
        if not pub_date:
            continue
        try:
            pub_ts = datetime.strptime(pub_date, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()
        except ValueError:
            continue
        if pub_ts >= cutoff and v.get("url", "") not in posted_urls:
            recent_videos.append(v)
    if not recent_videos:
        print("Discord videos post skipped: no new videos in last 48h")
        return False
    recent_videos.sort(key=lambda v: v.get("published_date", ""))
    posted = 0
    for video in recent_videos[:10]:
        yt_url = video.get("youtube_url", "")
        yt_id = ""
        if "watch?v=" in yt_url:
            yt_id = yt_url.split("watch?v=")[1].split("&")[0]
        elif "youtu.be/" in yt_url:
            yt_id = yt_url.split("youtu.be/")[1].split("?")[0]
        # Discord validates embed thumbnail URLs and rejects a relative path
        # with URL_TYPE_INVALID_URL, which is what silently dropped every post
        # after thumbnails moved onto our own origin.
        thumbnail = f"{BASE_URL}/assets/img/yt/{yt_id}-hqdefault.jpg" if yt_id else ""
        payload = {
            "content": f"New video uploaded! Check it out:",
        "embeds": [
            {
                "title": video.get("title", "New Division 2 Video"),
                "url": video.get("url", ""),
                "description": video.get("summary", ""),
                "color": DISCORD_VIDEOS_EMBED_COLOR,
                "thumbnail": {"url": thumbnail} if thumbnail else {},
                "fields": [
                    {"name": "Published", "value": video.get("published_date", "Unknown"), "inline": True},
                    {"name": "Category", "value": video.get("cluster", "General"), "inline": True},
                ],
                "footer": {"text": "Raigulus Division 2 Archive"},
            }
        ],
    }
        req = urllib.request.Request(
            f"https://discord.com/api/v10/channels/{DISCORD_VIDEOS_CHANNEL_ID}/messages",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bot {DISCORD_BOT_TOKEN}",
                "Content-Type": "application/json",
                "User-Agent": USER_AGENT,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                result = json.loads(resp.read().decode("utf-8"))
                print(f"Discord videos post OK - {video.get('title', '')[:60]} - message id {result.get('id')}")
                posted_urls.add(video.get("url", ""))
                state["posted_urls"] = list(posted_urls)[-100:]
                write_videos_state(site_dir, state)
                posted += 1
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")[:500]
            print(f"Discord videos post FAILED: HTTP {exc.code}: {body}")
        time.sleep(2)
    print(f"Discord videos posted {posted}/{len(recent_videos[:10])} this run")
    return posted > 0


def post_loot_today_discord(site_dir, loot_data):
    if not DISCORD_BOT_TOKEN:
        print("Discord post skipped: DISCORD_BOT_TOKEN not set")
        return False
    today = utc_now().strftime("%Y-%m-%d")
    state = read_discord_state(site_dir)
    if state.get("last_posted") == today:
        print(f"Discord loot post already sent for {today}, skipping.")
        return False
    data_date = str(loot_data.get("date", ""))
    status = str(loot_data.get("status", ""))
    if data_date != today or status != "ok":
        print(f"Discord post skipped: data not ready (date={data_date}, status={status})")
        return False
    missions = "\n".join(
        f"- **{m['mission']}** - {m['loot']}" for m in loot_data.get("missions", [])
    )
    caches = "\n".join(
        f"- **{c['type']}** - {c['item']}" for c in loot_data.get("vendor_caches", [])
    )
    payload = {
        "content": f"{DISCORD_LOOT_ROLE_MENTION} Today's verified Division 2 loot snapshot is live.",
        "allowed_mentions": {"parse": ["roles"]},
        "embeds": [
            {
                "title": "The Division 2 - Loot Today",
                "description": f"Fresh daily snapshot for **{today}**.",
                "color": DISCORD_LOOT_EMBED_COLOR,
                "fields": [
                    {"name": "Targeted loot", "value": missions or "-", "inline": False},
                    {"name": "Cache snapshot", "value": caches or "-", "inline": False},
                    {"name": "Data source", "value": f"[{LOOT_DATA_SOURCE_LABEL}]({LOOT_DATA_SOURCE_URL})", "inline": True},
                ],
                "footer": {"text": f"Raigulus Loot Today // {today}"},
            }
        ],
    }
    req = urllib.request.Request(
        f"https://discord.com/api/v10/channels/{DISCORD_LOOT_CHANNEL_ID}/messages",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bot {DISCORD_BOT_TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            result = json.loads(resp.read().decode("utf-8"))
            print(f"Discord loot post OK - message id {result.get('id')}")
            write_discord_state(site_dir, {"last_posted": today})
            return True
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:500]
        print(f"Discord loot post FAILED: HTTP {exc.code}: {body}")
        return False


def post_server_status_discord(site_dir, status_data):
    if not DISCORD_BOT_TOKEN:
        print("Discord status post skipped: DISCORD_BOT_TOKEN not set")
        return False
    if not DISCORD_STATUS_CHANNEL_ID:
        print("Discord status post skipped: DISCORD_STATUS_CHANNEL_ID not set")
        return False
    status = str(status_data.get("status") or "unknown").lower()
    checked = str(status_data.get("last_checked") or "")
    state = read_discord_status_state(site_dir)
    if state.get("last_status") == status and state.get("last_checked") == checked and state.get("message_id"):
        print(f"Discord status already current ({status} @ {checked}), skipping.")
        return False
    labels = {
        "operational": ("Operational", DISCORD_STATUS_OK_COLOR),
        "maintenance": ("Maintenance", DISCORD_STATUS_WARN_COLOR),
        "problems": ("Problems", DISCORD_STATUS_BAD_COLOR),
        "outage": ("Outage", DISCORD_STATUS_BAD_COLOR),
        "stale": ("Stale", DISCORD_STATUS_WARN_COLOR),
        "pending": ("Pending", DISCORD_STATUS_WARN_COLOR),
        "unknown": ("Unknown", DISCORD_STATUS_BAD_COLOR),
    }
    label, color = labels.get(status, ("Unknown", DISCORD_STATUS_BAD_COLOR))
    platforms = status_data.get("platforms") if isinstance(status_data.get("platforms"), dict) else {}
    plat_lines = []
    for key, name in (("pc", "PC"), ("playstation", "PlayStation"), ("xbox", "Xbox")):
        p = str(platforms.get(key, status)).lower()
        mark = "🟢" if p == "operational" else ("🟡" if p in ("maintenance", "stale", "pending") else "🔴")
        plat_lines.append(f"{mark} {name}")
    payload = {
        "embeds": [
            {
                "title": f"{'🟢' if status == 'operational' else ('🟡' if status in ('maintenance', 'stale', 'pending') else '🔴')} Division 2 Server Status: {label}",
                "description": f"{status_data.get('message') or label}\n[Live tracker]({BASE_URL}/division-2/server-status/)",
                "color": color,
                "fields": [
                    {"name": "Platforms", "value": "\n".join(plat_lines) or "-", "inline": False},
                ],
                "footer": {"text": f"Raigulus Server Status // {checked or 'unverified'}"},
            }
        ],
    }
    message_id = state.get("message_id")
    if message_id:
        url = f"https://discord.com/api/v10/channels/{DISCORD_STATUS_CHANNEL_ID}/messages/{message_id}"
        method = "PATCH"
    else:
        url = f"https://discord.com/api/v10/channels/{DISCORD_STATUS_CHANNEL_ID}/messages"
        method = "POST"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bot {DISCORD_BOT_TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        },
        method=method,
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            result = json.loads(resp.read().decode("utf-8"))
            new_id = result.get("id") or message_id
            print(f"Discord status {method} OK - message id {new_id}")
            write_discord_status_state(site_dir, {"message_id": new_id, "last_status": status, "last_checked": checked})
            return True
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:500]
        print(f"Discord status post FAILED: HTTP {exc.code}: {body}")
        return False


def submit_indexnow(site_dir, extra_urls=None):
    key = find_indexnow_key(site_dir)
    if not key:
        print("IndexNow skipped: key file not found")
        return
    urls = [
        f"{BASE_URL}/division-2/loot/",
        f"{BASE_URL}/division-2/server-status/",
        f"{BASE_URL}/division-2/escalation/",
        f"{BASE_URL}/division-2/prototype-gear/",
        f"{BASE_URL}/division-2/",
        f"{BASE_URL}/sitemap.xml",
    ]
    for url in extra_urls or []:
        url = str(url).strip()
        if url.startswith(f"{BASE_URL}/"):
            urls.append(url)
    payload = json.dumps(
        {
            "host": HOST,
            "key": key,
            "urlList": list(dict.fromkeys(urls)),
        }
    ).encode("utf-8")
    request = urllib.request.Request(
        "https://api.indexnow.org/indexnow",
        data=payload,
        headers={"Content-Type": "application/json; charset=utf-8", "User-Agent": USER_AGENT},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            print(f"IndexNow: {response.status} {response.reason}")
    except urllib.error.HTTPError as error:
        print(f"IndexNow error: {error.code} {error.reason}")


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def detect_snapshot_anomalies(previous, current):
    """Compare a fresh snapshot against the previous one and report suspicious
    shifts. This only reports: the snapshot is still written, so an automated
    run keeps going. A human reads the run log or the workflow warning badge.
    """
    warnings = []
    if not previous:
        return warnings

    previous_missions = previous.get("missions") or []
    current_missions = current.get("missions") or []
    if len(previous_missions) >= 3 and len(current_missions) < len(previous_missions) / 2:
        warnings.append(
            f"Mission rows collapsed from {len(previous_missions)} to {len(current_missions)}"
        )

    previous_names = {row.get("mission") for row in previous_missions if isinstance(row, dict)}
    current_names = {row.get("mission") for row in current_missions if isinstance(row, dict)}
    previous_date = parse_snapshot_date(previous.get("date"))
    current_date = parse_snapshot_date(current.get("date"))

    # Escalation missions rotate as a set, so a full swap on a newer date is
    # routine. Only a same-day total replacement is worth reporting.
    same_day = previous_date == current_date and previous_date is not None
    if same_day and previous_names and current_names and not (previous_names & current_names):
        warnings.append("Every mission name changed on the same date; the feed may have been tampered with")

    if previous_date and current_date and current_date < previous_date:
        warnings.append(
            f"Snapshot date went backwards: {previous_date.isoformat()} -> {current_date.isoformat()}"
        )
    return warnings


def main():
    parser = argparse.ArgumentParser(description="Fetch public The Division 2 Escalation source data for Raigulus.")
    parser.add_argument("--loot-only", action="store_true", help="Refresh loot pages without status checks or notifications.")
    parser.add_argument("--submit-indexnow", action="store_true", help="Submit updated Escalation URLs to IndexNow.")
    parser.add_argument(
        "--indexnow-url",
        action="append",
        default=[],
        help="Additional same-host URL to submit alongside the standard guide hubs.",
    )
    parser.add_argument(
        "--post-discord",
        action="store_true",
        help="Post today's loot snapshot to the Discord loot-today channel.",
    )
    parser.add_argument(
        "--post-latest-videos",
        action="store_true",
        help="Post new videos to the Discord latest-videos channel.",
    )
    parser.add_argument(
        "--post-status",
        action="store_true",
        help="Post/update the Division 2 server status embed in Discord.",
    )
    args = parser.parse_args()

    input_path, site_dir = repo_paths()
    checked_at = utc_now()
    exit_code = 0
    data = {}

    if not PRIMARY_SOURCE_URL:
        print("Primary Escalation source URL is not configured; skipping Escalation source fetch.")
        if args.loot_only:
            return 1
    else:
        existing = read_existing(input_path, site_dir)
        data, error = fetch_primary(existing)
        for warning in detect_snapshot_anomalies(existing, data):
            print(f"Snapshot anomaly: {warning}")
            print(f"::warning::Escalation snapshot anomaly: {warning}")
        data["fetched_at"] = checked_at.isoformat()
        data["last_checked"] = checked_at.strftime("%Y-%m-%d %H:%M UTC")
        if not data.get("parsed_at"):
            data["parsed_at"] = checked_at.isoformat()
        if error:
            data["error"] = error
        else:
            data.pop("error", None)
        apply_target_loot_freshness(data, checked_at)
        vendor_data, vendor_error = fetch_vendor_highlights(existing, checked_at)
        if vendor_data:
            data.update(vendor_data)
        if vendor_error:
            data["vendor_highlights_error"] = vendor_error
        sanitize_public_data(data)

        if input_path:
            write_json(input_path, data)
            print(f"Wrote {input_path}")
        write_json(site_dir / "assets" / "data" / "escalation-target-loot.json", data)
        print(f"Wrote {site_dir / 'assets' / 'data' / 'escalation-target-loot.json'}")
        updated_pages = update_pages(site_dir, data)
        if updated_pages:
            print(f"Updated {updated_pages} guide hub live blocks")
        if data.get("status") == "error":
            exit_code = 1
        if args.loot_only:
            return exit_code
        if args.post_discord and data:
            post_loot_today_discord(site_dir, data)
        if args.post_latest_videos:
            post_latest_videos_discord(site_dir)

    status_existing = read_existing_status(site_dir)
    status_data, status_error = fetch_division2_status(status_existing)
    checked_at = utc_now()
    status_data["fetched_at"] = checked_at.isoformat()
    status_data["last_checked"] = checked_at.strftime("%Y-%m-%d %H:%M UTC")
    if status_error:
        status_data["error"] = status_error
    else:
        status_data.pop("error", None)
    sanitize_status_data(status_data)
    write_json(site_dir / "assets" / "data" / "division-2-status.json", status_data)
    print(f"Wrote {site_dir / 'assets' / 'data' / 'division-2-status.json'}")
    if update_status_page(site_dir, status_data):
        print("Updated Division 2 server status live block")
    if args.post_status and status_data:
        post_server_status_discord(site_dir, status_data)

    update_sitemap(site_dir)
    if args.submit_indexnow:
        submit_indexnow(site_dir, args.indexnow_url)
    if status_data.get("status") == "stale" and status_error:
        exit_code = max(exit_code, 1)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())

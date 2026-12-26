#!/usr/bin/env python3
"""
Raigulus SEO Tool - Keyword Tracker
==========================================
Keyword rank tracking:
- Pull ranking data from GSC
- Track ranking changes
- Weekly comparison report
- Build keyword groups

Usage:
    python keyword_tracker.py add "the division 2 targeted loot"
    python keyword_tracker.py track --days 7
    python keyword_tracker.py report
    python keyword_tracker.py compare --weeks 4
"""

import argparse
import json
import os
import math
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote, urlencode
import urllib.request
import urllib.error
import sys
from zoneinfo import ZoneInfo

# Windows consoles default to a legacy code page; printing a unicode status
# symbol would crash the tool at the last step. Emit UTF-8 instead.
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "assets" / "data"
REPORTS = ROOT / "seo-reports"
KEYWORDS_FILE = DATA / "tracked-keywords.json"
RANKINGS_HISTORY = DATA / "rankings-history.json"

# GSC Configuration
GSC_PROPERTY = "https://raigulus.github.io/"
GSC_API_BASE = "https://www.googleapis.com/webmasters/v3"


def load_tracked_keywords():
    """Load tracked keywords from file."""
    if KEYWORDS_FILE.exists():
        return json.loads(KEYWORDS_FILE.read_text(encoding="utf-8"))
    return {
        "keywords": [],
        "groups": {},
        "created": datetime.now().isoformat(),
    }


def save_tracked_keywords(data):
    """Save tracked keywords to file."""
    KEYWORDS_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"✓ Keywords saved: {KEYWORDS_FILE}")


def load_rankings_history():
    """Load rankings history."""
    if RANKINGS_HISTORY.exists():
        return json.loads(RANKINGS_HISTORY.read_text(encoding="utf-8"))
    return {"snapshots": []}


def save_rankings_history(data):
    """Replace history atomically; a failed write must leave the old file intact."""
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8",
                                         dir=RANKINGS_HISTORY.parent, delete=False) as tmp:
            temp_path = Path(tmp.name)
            json.dump(data, tmp, indent=2, ensure_ascii=False, allow_nan=False)
            tmp.flush()
            os.fsync(tmp.fileno())
        os.replace(temp_path, RANKINGS_HISTORY)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
    print(f"History saved: {RANKINGS_HISTORY}")


class CollectionError(RuntimeError):
    """A failed or indeterminate collection must never become rankings data."""


def get_gsc_credentials():
    keys = {"client_id": "GSC_CLIENT_ID", "client_secret": "GSC_CLIENT_SECRET",
            "refresh_token": "GSC_REFRESH_TOKEN"}
    missing = [env for env in keys.values() if not os.environ.get(env, "").strip()]
    if missing:
        raise CollectionError("Missing GSC configuration: " + ", ".join(missing))
    return {key: os.environ[env] for key, env in keys.items()}


def request_json(request, context, attempts=3):
    """Retry transient failures only; never log headers, credentials or response bodies."""
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                payload = json.loads(response.read().decode("utf-8"))
            if not isinstance(payload, dict) or "error" in payload:
                raise CollectionError(f"{context}: unexpected API payload")
            return payload
        except urllib.error.HTTPError as exc:
            retryable = exc.code == 429 or 500 <= exc.code <= 599
            message = f"{context}: HTTP {exc.code}"
            if exc.code == 401:
                message += " (check OAuth token/scope)"
            elif exc.code == 403:
                message += " (check property permission, API and quota)"
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            retryable = True
            message = f"{context}: network failure ({type(exc).__name__})"
        except (ValueError, UnicodeError):
            raise CollectionError(f"{context}: invalid JSON response") from None
        if not retryable or attempt == attempts - 1:
            raise CollectionError(message) from None
        print(f"Warning: {message}; retry {attempt + 1}/{attempts - 1}", file=sys.stderr)
        time.sleep(2 ** attempt)
    raise AssertionError("unreachable")


def get_access_token(credentials):
    data = urlencode({**credentials, "grant_type": "refresh_token"}).encode("utf-8")
    request = urllib.request.Request(
        "https://oauth2.googleapis.com/token", data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"}, method="POST")
    token = request_json(request, "OAuth refresh").get("access_token")
    if not isinstance(token, str) or not token.strip():
        raise CollectionError("OAuth refresh: missing access token")
    return token


def query_window(days=7, now=None):
    if not isinstance(days, int) or isinstance(days, bool) or days < 1 or days > 90:
        raise CollectionError("days must be between 1 and 90")
    now = now or datetime.now(timezone.utc)
    end = now.astimezone(ZoneInfo("America/Los_Angeles")).date() - timedelta(days=3)
    start = end - timedelta(days=days - 1)
    return start.isoformat(), end.isoformat()


def query_gsc(access_token, body, context):
    endpoint = f"/sites/{quote(GSC_PROPERTY, safe='')}/searchAnalytics/query"
    request = urllib.request.Request(
        GSC_API_BASE + endpoint, data=json.dumps(body).encode("utf-8"),
        headers={"Authorization": f"Bearer {access_token}",
                 "Content-Type": "application/json"}, method="POST")
    payload = request_json(request, context)
    # Google may omit rows when there is no matching data; a completely
    # unrecognizable response is not evidence of zero impressions.
    if "rows" not in payload and payload.get("responseAggregationType") != "byProperty":
        raise CollectionError(f"{context}: missing rows/aggregation metadata")
    if payload.get("responseAggregationType", "byProperty") != "byProperty":
        raise CollectionError(f"{context}: unexpected aggregation type")
    rows = payload.get("rows", [])
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise CollectionError(f"{context}: invalid rows")
    if len(rows) > 1:
        raise CollectionError(f"{context}: unexpected multiple rows")
    return rows


def validated_metrics(row, context):
    metrics = {}
    for name in ("clicks", "impressions", "ctr", "position"):
        value = row.get(name)
        if (isinstance(value, bool) or not isinstance(value, (int, float))
                or not math.isfinite(value) or value < 0):
            raise CollectionError(f"{context}: invalid {name}")
        metrics[name] = value
    if (metrics["clicks"] > metrics["impressions"] or metrics["ctr"] > 1
            or (metrics["impressions"] > 0 and metrics["position"] < 1)
            or (metrics["impressions"] == 0 and (metrics["ctr"] != 0 or metrics["position"] != 0))):
        raise CollectionError(f"{context}: inconsistent metrics")
    if metrics["impressions"] == 0:
        metrics["position"] = None
    return metrics


def fetch_keyword_rankings(keywords, days=7):
    """Return a complete, validated snapshot; do not publish partial runs."""
    start_date, end_date = query_window(days)
    token = get_access_token(get_gsc_credentials())
    body = {"startDate": start_date, "endDate": end_date, "type": "web",
            "dataState": "final", "aggregationType": "byProperty", "rowLimit": 1}
    # A property-wide control distinguishes a reachable, active property from
    # an empty or indeterminate reporting window. It also tests permissions.
    site_rows = query_gsc(token, body, "GSC property control")
    if not site_rows:
        raise CollectionError("GSC property control: no final data returned; inspect property and dates")
    site_metrics = validated_metrics(site_rows[0], "GSC property control")
    results = []
    for keyword in keywords:
        expression = keyword.strip().lower()
        if not expression:
            raise CollectionError("Empty tracked keyword")
        context = f"GSC keyword {keyword!r}"
        rows = query_gsc(token, {**body, "dimensions": ["query"],
            "dimensionFilterGroups": [{"filters": [{"dimension": "query",
                "operator": "equals", "expression": expression}]}]}, context)
        if not rows:
            results.append({"keyword": keyword, "query": expression, "status": "no_data",
                            "clicks": None, "impressions": None, "ctr": None, "position": None})
            continue
        row = rows[0]
        if row.get("keys") != [expression]:
            raise CollectionError(f"{context}: response query does not match requested query")
        metrics = validated_metrics(row, context)
        if metrics["impressions"] > site_metrics["impressions"]:
            raise CollectionError(f"{context}: impressions exceed property total")
        results.append({"keyword": keyword, "query": expression, "status": "ok", **metrics})
    matched = sum(result["status"] == "ok" for result in results)
    print(f"GSC {start_date} to {end_date}: property impressions={site_metrics['impressions']}; "
          f"matched={matched}/{len(results)}, no_data={len(results) - matched}")
    if not matched:
        print("Warning: no tracked queries returned; not evidence of zero site visibility", file=sys.stderr)
    return {"schema_version": 2, "source": "google_search_console", "status": "complete",
            "property": GSC_PROPERTY, "search_type": "web", "data_state": "final",
            "start_date": start_date, "end_date": end_date, "days": days,
            "date": datetime.now(timezone.utc).isoformat(), "site_metrics": site_metrics,
            "results": results}


def add_keyword(keyword, group=None):
    """Add a keyword to track."""
    data = load_tracked_keywords()
    
    # Check if already exists
    for kw in data["keywords"]:
        if kw["keyword"] == keyword:
            print(f"Keyword already tracked: {keyword}")
            return
    
    # Add keyword
    entry = {
        "keyword": keyword,
        "added": datetime.now().isoformat(),
        "group": group,
        "tags": [],
    }
    
    data["keywords"].append(entry)
    
    # Add to group if specified
    if group:
        if group not in data["groups"]:
            data["groups"][group] = []
        data["groups"][group].append(keyword)
    
    save_tracked_keywords(data)
    print(f"✓ Added: {keyword}")


def remove_keyword(keyword):
    """Remove a keyword from tracking."""
    data = load_tracked_keywords()
    
    data["keywords"] = [kw for kw in data["keywords"] if kw["keyword"] != keyword]
    
    # Remove from groups
    for group in data["groups"]:
        if keyword in data["groups"][group]:
            data["groups"][group].remove(keyword)
    
    save_tracked_keywords(data)
    print(f"✓ Removed: {keyword}")


def list_keywords():
    """List all tracked keywords."""
    data = load_tracked_keywords()
    
    if not data["keywords"]:
        print("No keywords tracked yet.")
        return
    
    print(f"\n📊 Tracked Keywords ({len(data['keywords'])} total)")
    print("-" * 60)
    
    for kw in data["keywords"]:
        group = kw.get("group", "-")
        print(f"  • {kw['keyword'][:50]} [{group}]")
    
    if data["groups"]:
        print(f"\n📁 Groups ({len(data['groups'])})")
        print("-" * 60)
        for group, keywords in data["groups"].items():
            print(f"  • {group}: {len(keywords)} keywords")


def track_rankings(days=7):
    """Only a complete API collection may alter production history."""
    keywords = [kw["keyword"] for kw in load_tracked_keywords()["keywords"]]
    if not keywords:
        raise CollectionError("No tracked keywords configured")
    snapshot = fetch_keyword_rankings(keywords, days)
    history = load_rankings_history()
    # Keep historical records intact, including legacy unverified data; replace
    # only a successful snapshot with the exact same verified reporting window.
    history["snapshots"] = [old for old in history["snapshots"]
        if not (is_verified(old) and window_key(old) == window_key(snapshot))]
    history["snapshots"].append(snapshot)
    save_rankings_history(history)
    return snapshot["results"]


def window_key(snapshot):
    return (snapshot.get("property"), snapshot.get("search_type"), snapshot.get("data_state"),
            snapshot.get("start_date"), snapshot.get("end_date"))


def is_verified(snapshot):
    return (snapshot.get("schema_version") == 2 and snapshot.get("source") == "google_search_console"
            and snapshot.get("status") == "complete" and snapshot.get("property") == GSC_PROPERTY
            and snapshot.get("search_type") == "web" and snapshot.get("data_state") == "final")


def verified_history():
    snapshots = load_rankings_history()["snapshots"]
    verified = sorted((s for s in snapshots if is_verified(s)),
                      key=lambda s: (s["end_date"], s["date"]))
    return verified, len(snapshots) - len(verified)


def display(value, fmt=""):
    return "N/A" if value is None else format(value, fmt)


def position_for(snapshot, keyword):
    for result in snapshot["results"]:
        if result["keyword"] == keyword and result["status"] == "ok":
            return result["position"]
    return None


def position_change(first, last):
    if first is None or last is None:
        return "N/A"
    difference = first - last
    return f"+{difference:.1f}" if difference > 0 else f"{difference:.1f}"


def write_report(report, prefix):
    REPORTS.mkdir(exist_ok=True)
    path = REPORTS / f"{prefix}-{datetime.now().strftime('%Y-%m-%d')}.md"
    path.write_text(report, encoding="utf-8")
    print(f"Report saved: {path}")
    return report


def generate_report():
    snapshots, legacy_count = verified_history()
    if not snapshots:
        raise CollectionError(f"No verified GSC snapshots; {legacy_count} legacy snapshots excluded")
    latest = snapshots[-1]
    previous = next((s for s in reversed(snapshots[:-1]) if s["days"] == latest["days"]
                     and s["end_date"] < latest["start_date"]), None)
    matched = sum(r["status"] == "ok" for r in latest["results"])
    lines = ["# Raigulus Keyword Ranking Report", "",
             f"Collected: {latest['date']}", f"GSC window: {latest['start_date']} to {latest['end_date']}",
             f"Property: {latest['property']} (web, final)",
             f"Property impressions: {latest['site_metrics']['impressions']}",
             f"Query rows returned: {matched}/{len(latest['results'])}",
             f"Unverified legacy snapshots excluded: {legacy_count}", "",
             "N/A means unavailable, not zero. No-data queries may be withheld by GSC.",
             "Change compares equal-length, non-overlapping verified windows only; positive is improvement.",
             "", "| Keyword | Status | Position | Clicks | Impressions | CTR | Change |",
             "|---|---|---:|---:|---:|---:|---:|"]
    for r in latest["results"]:
        previous_position = position_for(previous, r["keyword"]) if previous else None
        ctr = display(r["ctr"], ".1%")
        change = position_change(previous_position, r["position"])
        keyword = r["keyword"].replace("|", "\\|")
        lines.append(f"| {keyword} | {r['status']} | {display(r['position'], '.1f')} | "
                     f"{display(r['clicks'])} | {display(r['impressions'])} | {ctr} | {change} |")
    positions = [r["position"] for r in latest["results"] if r["status"] == "ok" and r["position"] is not None]
    lines.extend(["", "## Ranking Distribution (observed positions only)", ""])
    if positions:
        lines.extend(f"- Top {limit}: {sum(p <= limit for p in positions)}/{len(positions)}"
                     for limit in (3, 10, 20, 50))
    else:
        lines.append("No observed positions; ranking distribution unavailable.")
    lines.extend(["", "## Recommendations (observed data only)", ""])
    candidates = [r for r in latest["results"] if r["status"] == "ok"
                  and r["position"] is not None and r["position"] > 10 and r["impressions"] > 10]
    for r in sorted(candidates, key=lambda r: r["impressions"], reverse=True)[:5]:
        lines.append(f"- {r['keyword']}: position {r['position']:.1f}, {r['impressions']} impressions")
    if not candidates:
        lines.append("No qualifying observed keywords.")
    return write_report("\n".join(lines) + "\n", "keyword-report")


def compare_weeks(weeks=4):
    if weeks < 2:
        raise CollectionError("At least two snapshots are required")
    verified, legacy_count = verified_history()
    snapshots = [s for s in verified if s["days"] == 7][-weeks:]
    if len(snapshots) < 2:
        raise CollectionError("Need at least two verified seven-day snapshots")
    keywords = sorted({r["keyword"] for s in snapshots for r in s["results"]})
    windows = [f"{s['start_date']} to {s['end_date']}" for s in snapshots]
    lines = ["# Raigulus Keyword Comparison Report", "",
             f"Verified seven-day snapshots: {len(snapshots)}; excluded legacy: {legacy_count}",
             "N/A means unavailable; change requires observed positions in both non-overlapping endpoint windows.",
             "", "| Keyword | " + " | ".join(windows) + " | Change |",
             "|---|" + "---:|" * (len(snapshots) + 1)]
    for keyword in keywords:
        positions = [position_for(s, keyword) for s in snapshots]
        change = (position_change(positions[0], positions[-1])
                  if snapshots[0]["end_date"] < snapshots[-1]["start_date"] else "N/A")
        lines.append("| " + keyword.replace("|", "\\|") + " | " + " | ".join(
            display(position, ".1f") for position in positions) + f" | {change} |")
    return write_report("\n".join(lines) + "\n", "keyword-compare")


def main():
    parser = argparse.ArgumentParser(description="Raigulus SEO Tool - Keyword Tracker")
    subparsers = parser.add_subparsers(dest="command", help="Command to run")
    
    # Add command
    add_parser = subparsers.add_parser("add", help="Add keyword to track")
    add_parser.add_argument("keyword", help="Keyword to track")
    add_parser.add_argument("--group", help="Group name")
    
    # Remove command
    remove_parser = subparsers.add_parser("remove", help="Remove keyword")
    remove_parser.add_argument("keyword", help="Keyword to remove")
    
    # List command
    subparsers.add_parser("list", help="List tracked keywords")
    
    # Track command
    track_parser = subparsers.add_parser("track", help="Track rankings")
    track_parser.add_argument("--days", type=int, default=7, help="Days to fetch")
    
    # Report command
    subparsers.add_parser("report", help="Generate report")
    
    # Compare command
    compare_parser = subparsers.add_parser("compare", help="Compare weeks")
    compare_parser.add_argument("--weeks", type=int, default=4, help="Weeks to compare")
    
    args = parser.parse_args()
    
    if args.command == "add":
        add_keyword(args.keyword, args.group)
    elif args.command == "remove":
        remove_keyword(args.keyword)
    elif args.command == "list":
        list_keywords()
    elif args.command in ("track", "report", "compare"):
        try:
            if args.command == "track":
                track_rankings(args.days)
            elif args.command == "report":
                generate_report()
            else:
                compare_weeks(args.weeks)
        except (CollectionError, OSError, ValueError) as exc:
            print(f"SEO collection/report failed: {exc}", file=sys.stderr)
            return 1
    else:
        parser.print_help()
    
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

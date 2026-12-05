"""Refresh the stream archive from the public video catalog."""
import json
import re
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://raigulus.github.io"


def main():
    records = json.loads((ROOT / "assets/data/videos.json").read_text(encoding="utf-8"))
    entries = {}
    for item in sorted(records, key=lambda row: row.get("published_date") or "", reverse=True):
        url = item.get("url") or ""
        if item.get("cluster") != "live stream" or not url.startswith(BASE + "/"):
            continue
        path = url.removeprefix(BASE)
        if (ROOT / path.strip("/") / "index.html").is_file():
            entries.setdefault(path, item)
    rows = []
    for path, item in entries.items():
        rows.append(
            f'<li><a href="{escape(path)}">{escape(item["title"])}</a>'
            f' <span class="meta">{escape(item.get("published_date", ""))}</span></li>'
        )
    listing = '<ul class="link-list">\n' + "\n".join(rows) + "\n</ul>" if rows else "<p>No replays yet.</p>"
    target = ROOT / "live-stream/index.html"
    content = target.read_text(encoding="utf-8")
    new, count = re.subn(r"(?s)(<!-- live-archive-start -->).*?(<!-- live-archive-end -->)",
                         lambda match: match[1] + "\n" + listing + "\n        " + match[2], content)
    if count != 1:
        raise ValueError("Expected one stream archive block")
    if new != content:
        target.write_text(new, encoding="utf-8")


if __name__ == "__main__":
    main()

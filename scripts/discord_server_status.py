"""VPS timer. Edit the existing EDI message only, never create a replacement."""
import json
import os
from pathlib import Path
import urllib.request

BASE_URL = "https://raigulus.github.io"
CHANNEL = "1549587887371329607"
MESSAGE = "1549588443451883522"
STATE = Path("/var/lib/raigulus-status/state.json")
DISCORD_STATUS_OK_COLOR = 3066993
DISCORD_STATUS_WARN_COLOR = 15105570
DISCORD_STATUS_BAD_COLOR = 15158332


def embed(status_data, status, checked):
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
    payload["allowed_mentions"] = {"parse": []}
    return payload


def discord(payload=None):
    req = urllib.request.Request(
        f"https://discord.com/api/v10/channels/{CHANNEL}/messages/{MESSAGE}",
        data=json.dumps(payload).encode() if payload else None,
        headers={"Authorization": "Bot " + os.environ["DISCORD_TOKEN"],
                 "Content-Type": "application/json",
                 "User-Agent": "DiscordBot (https://raigulus.github.io, 1.0)"},
        method="PATCH" if payload else "GET",
    )
    with urllib.request.urlopen(req, timeout=20) as response:
        msg = json.load(response)
    if msg["id"] != MESSAGE or msg["channel_id"] != CHANNEL:
        raise ValueError("Unexpected status message")
    return msg["embeds"][0]["footer"]["text"]


def sync(path=STATE):
    state = json.loads(path.read_text())
    if state["message_id"] != MESSAGE:
        raise ValueError("Unexpected local message ID")
    with urllib.request.urlopen(BASE_URL + "/assets/data/division-2-status.json", timeout=20) as response:
        data = json.load(response)
    status = data["status"].lower()
    checked = data["last_checked"]
    if checked < state["last_checked"]:
        raise ValueError("Older site snapshot")
    if checked == state["last_checked"] and status == state["last_status"]:
        print("Already current", checked)
        return
    payload = embed(data, status, checked)
    if discord(payload) != payload["embeds"][0]["footer"]["text"]:
        raise ValueError("Status edit not confirmed")
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(dict(message_id=MESSAGE, last_status=status, last_checked=checked)))
    tmp.replace(path)
    print("Updated existing message", checked)


if __name__ == "__main__":
    sync()

"""Pull what the dashboard needs from Garmin and cache it on disk.

The cache holds activity summaries, shoes and records: no tokens, no password.
It lives next to the token directory with owner-only permissions anyway, since
it is still personal data.
"""

from __future__ import annotations

import json
import os
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

CACHE_DIR = Path(os.environ.get("GARMIN_CACHE_DIR", "~/.garmin_mcp/cache")).expanduser()
CACHE_FILE = CACHE_DIR / "dashboard.json"

PAGE_SIZE = 100
MAX_ACTIVITIES = 10_000

# Only these activity fields are cached. Everything else (owner names, device ids,
# profile image URLs...) is dropped at the door.
ACTIVITY_FIELDS = (
    "activityId",
    "activityName",
    "startTimeLocal",
    "distance",
    "duration",
    "elevationGain",
    "averageHR",
    "maxHR",
    "averageSpeed",
    "avgGradeAdjustedSpeed",
    "activityTrainingLoad",
    "aerobicTrainingEffect",
    "anaerobicTrainingEffect",
    "calories",
    "hrTimeInZone_1",
    "hrTimeInZone_2",
    "hrTimeInZone_3",
    "hrTimeInZone_4",
    "hrTimeInZone_5",
)


def _activity(a: dict[str, Any]) -> dict[str, Any]:
    out = {k: a.get(k) for k in ACTIVITY_FIELDS}
    out["typeKey"] = (a.get("activityType") or {}).get("typeKey")
    return out


def fetch_activities(client: Any) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    while len(out) < MAX_ACTIVITIES:
        page = client.get_activities(len(out), PAGE_SIZE)
        if not page:
            break
        out.extend(_activity(a) for a in page if a.get("startTimeLocal"))
        if len(page) < PAGE_SIZE:
            break
    return out


def fetch_shoes(client: Any) -> list[dict[str, Any]]:
    if client.profile_id is None:
        return []
    shoes = []
    for g in client.get_gear(str(client.profile_id)) or []:
        if g.get("gearTypeName") != "Shoes":
            continue
        uuid = g["uuid"]
        stats = client.get_gear_stats(uuid) or {}
        acts = client.get_gear_activities(uuid) or []
        name = g.get("displayName") or g.get("customMakeModel")
        if not name:
            name = " ".join(x for x in (g.get("gearMakeName"), g.get("gearModelName")) if x) or "Shoes"
        shoes.append(
            {
                "name": name,
                "distance_m": stats.get("totalDistance"),
                "activity_count": stats.get("totalActivities"),
                "max_m": g.get("maximumMeters"),
                "since": (g.get("dateBegin") or "")[:10] or None,
                "active": g.get("gearStatusName") == "active",
                "activities": [
                    {"date": a["startTimeLocal"][:10], "distance_m": a.get("distance")}
                    for a in acts
                    if a.get("startTimeLocal")
                ],
            }
        )
    return shoes


def sync(client: Any) -> dict[str, Any]:
    raw = {
        "synced_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "unit_system": client.get_unit_system(),
        "activities": fetch_activities(client),
        "shoes": fetch_shoes(client),
        "records": client.get_personal_record() or [],
    }
    save(raw)
    return raw


def load() -> dict[str, Any] | None:
    try:
        return json.loads(CACHE_FILE.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def save(raw: dict[str, Any]) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(CACHE_DIR, 0o700)
    fd, tmp = tempfile.mkstemp(dir=CACHE_DIR, prefix=".dashboard-", suffix=".json")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(raw, f)
        os.chmod(tmp, 0o600)
        os.replace(tmp, CACHE_FILE)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise

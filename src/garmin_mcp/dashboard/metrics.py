"""Pure analytics over cached Garmin data. No I/O, no network: easy to test.

Units: meters, seconds, m/s. The browser converts to miles or km for display.
"""

from __future__ import annotations

import statistics
from collections import defaultdict
from datetime import date, timedelta
from typing import Any

# Exponential time constants for the fitness/fatigue model, in days.
FITNESS_DAYS = 42
FATIGUE_DAYS = 7

# Form zones as a share of fitness, so they hold on Garmin's load scale (not TSS).
FORM_ZONES = [
    (20.0, "Transition", "Fitness is fading. Time to build again."),
    (5.0, "Fresh", "Rested and ready to race."),
    (-10.0, "Neutral", "Maintaining. Neither building nor recovering."),
    (-30.0, "Optimal", "Productive training load."),
    (float("-inf"), "Overreaching", "Fatigue is high. Ease off before it costs you."),
]

# Form as a share of fitness is noise until some fitness has built up.
MIN_FITNESS_FOR_FORM = 10.0
# Fallback when no activity has both Garmin load and HR zones to calibrate against.
DEFAULT_LOAD_PER_TRIMP = 0.8

# Runs need this long before their averages say anything about efficiency.
MIN_EFFICIENCY_S = 15 * 60
EFFICIENCY_WINDOW_DAYS = 42

SPORT_GROUPS = {
    "running": "Running",
    "track_running": "Running",
    "treadmill_running": "Running",
    "trail_running": "Running",
    "indoor_running": "Running",
    "virtual_run": "Running",
    "walking": "Walking",
    "hiking": "Walking",
    "cycling": "Cycling",
    "indoor_cycling": "Cycling",
    "road_biking": "Cycling",
    "mountain_biking": "Cycling",
    "virtual_ride": "Cycling",
    "lap_swimming": "Swimming",
    "open_water_swimming": "Swimming",
}

# Garmin personal-record typeIds.
RECORD_TYPES: dict[int, tuple[str, str]] = {
    1: ("1K", "time"),
    2: ("Mile", "time"),
    3: ("5K", "time"),
    4: ("10K", "time"),
    5: ("Half marathon", "time"),
    6: ("Marathon", "time"),
    7: ("Longest run", "distance"),
    12: ("Most steps in a day", "steps"),
    13: ("Most steps in a week", "steps"),
    14: ("Most steps in a month", "steps"),
    15: ("Longest goal streak", "days"),
    16: ("Current goal streak", "days"),
}
RECORD_DISTANCES_M = {1: 1000.0, 2: 1609.344, 3: 5000.0, 4: 10000.0, 5: 21097.5, 6: 42195.0}


def _day(a: dict[str, Any]) -> date:
    return date.fromisoformat(a["startTimeLocal"][:10])


def _num(v: Any) -> float:
    return float(v) if isinstance(v, int | float) else 0.0


def is_run(a: dict[str, Any]) -> bool:
    return SPORT_GROUPS.get(a.get("typeKey") or "") == "Running"


def sport_group(a: dict[str, Any]) -> str:
    return SPORT_GROUPS.get(a.get("typeKey") or "", "Other")


# --------------------------------------------------------------------------- load


def form_zone(form_pct: float) -> dict[str, str]:
    for floor, name, blurb in FORM_ZONES:
        if form_pct > floor:
            return {"name": name, "blurb": blurb}
    raise AssertionError("unreachable")


def trimp(a: dict[str, Any]) -> float:
    """Edwards TRIMP: minutes in each heart-rate zone weighted by the zone number."""
    return sum(_num(a.get(f"hrTimeInZone_{z}")) / 60 * z for z in range(1, 6))


def load_calibration(activities: list[dict[str, Any]]) -> float:
    """Garmin load per TRIMP point, fitted on activities that have both."""
    ratios = [
        _num(a.get("activityTrainingLoad")) / trimp(a)
        for a in activities
        if _num(a.get("activityTrainingLoad")) > 0 and trimp(a) > 0
    ]
    return statistics.median(ratios) if ratios else DEFAULT_LOAD_PER_TRIMP


def activity_load(a: dict[str, Any], per_trimp: float) -> tuple[float, bool]:
    """(load, estimated). Garmin's own load when present, else calibrated TRIMP."""
    garmin = _num(a.get("activityTrainingLoad"))
    if garmin > 0:
        return garmin, False
    estimate = trimp(a) * per_trimp
    return estimate, estimate > 0


def training_load(activities: list[dict[str, Any]], today: date) -> dict[str, Any]:
    """Daily fitness (chronic load), fatigue (acute load) and form.

    Form is fitness minus fatigue at the end of the day: how fresh you are going
    into tomorrow. Reported as a share of fitness so it reads the same at any level,
    and left out while fitness is too low for the ratio to mean anything.
    """
    per_trimp = load_calibration(activities)
    daily: dict[date, float] = defaultdict(float)
    estimated: set[date] = set()
    for a in activities:
        load, guessed = activity_load(a, per_trimp)
        daily[_day(a)] += load
        if guessed:
            estimated.add(_day(a))
    if not daily:
        return {"days": [], "today": None, "estimated_days": 0}

    days = []
    fitness = fatigue = 0.0
    d = min(daily)
    while d <= today:
        load = daily.get(d, 0.0)
        fitness += (load - fitness) / FITNESS_DAYS
        fatigue += (load - fatigue) / FATIGUE_DAYS
        form = fitness - fatigue
        form_pct = round(form / fitness * 100, 1) if fitness >= MIN_FITNESS_FOR_FORM else None
        days.append(
            {
                "date": d.isoformat(),
                "load": round(load, 1),
                "estimated": d in estimated,
                "fitness": round(fitness, 2),
                "fatigue": round(fatigue, 2),
                "form": round(form, 2),
                "form_pct": form_pct,
            }
        )
        d += timedelta(days=1)

    last = days[-1]
    week_ago = days[-8] if len(days) >= 8 else days[0]
    return {
        "days": days,
        "estimated_days": len(estimated),
        "last_estimated": max(estimated).isoformat() if estimated else None,
        "today": {
            **last,
            "zone": form_zone(last["form_pct"]) if last["form_pct"] is not None else None,
            "ramp": round(last["fitness"] - week_ago["fitness"], 2),
        },
    }


# --------------------------------------------------------------------- efficiency


def classify_effort(a: dict[str, Any]) -> str | None:
    """'aerobic', 'anaerobic', or None for mixed or unusable runs."""
    duration = _num(a.get("duration"))
    if not is_run(a) or duration < MIN_EFFICIENCY_S or _num(a.get("averageHR")) <= 0:
        return None
    if _num(a.get("averageSpeed")) <= 0:
        return None
    hard_share = (_num(a.get("hrTimeInZone_4")) + _num(a.get("hrTimeInZone_5"))) / duration
    anaerobic_te = _num(a.get("anaerobicTrainingEffect"))
    if anaerobic_te >= 2.0 or hard_share >= 0.25:
        return "anaerobic"
    if anaerobic_te < 1.0 and hard_share < 0.10:
        return "aerobic"
    return None


def efficiency_factor(a: dict[str, Any]) -> float:
    """Meters covered per heartbeat (grade-adjusted when Garmin provides it)."""
    speed = _num(a.get("avgGradeAdjustedSpeed")) or _num(a.get("averageSpeed"))
    return speed * 60 / _num(a.get("averageHR"))


def _rolling_median(points: list[dict[str, Any]], window_days: int) -> list[dict[str, Any]]:
    out = []
    for i, p in enumerate(points):
        end = date.fromisoformat(p["date"])
        start = end - timedelta(days=window_days)
        window = [q["ef"] for q in points[: i + 1] if date.fromisoformat(q["date"]) > start]
        out.append({"date": p["date"], "ef": round(statistics.median(window), 4)})
    return out


def _change_pct(points: list[dict[str, Any]], today: date, window_days: int) -> float | None:
    recent_start = today - timedelta(days=window_days)
    prior_start = recent_start - timedelta(days=window_days)
    recent = [p["ef"] for p in points if date.fromisoformat(p["date"]) > recent_start]
    prior = [p["ef"] for p in points if prior_start < date.fromisoformat(p["date"]) <= recent_start]
    if len(recent) < 2 or len(prior) < 2:
        return None
    before = statistics.median(prior)
    return round((statistics.median(recent) - before) / before * 100, 1)


def efficiency(activities: list[dict[str, Any]], today: date) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for kind in ("aerobic", "anaerobic"):
        runs = sorted(
            (a for a in activities if classify_effort(a) == kind), key=lambda a: a["startTimeLocal"]
        )
        points = [
            {
                "date": _day(a).isoformat(),
                "ef": round(efficiency_factor(a), 4),
                "speed": round(_num(a.get("averageSpeed")), 4),
                "hr": round(_num(a.get("averageHR"))),
                "distance_m": round(_num(a.get("distance")), 1),
                "name": a.get("activityName") or "",
                "id": a.get("activityId"),
            }
            for a in runs
        ]
        out[kind] = {
            "points": points,
            "trend": _rolling_median(points, EFFICIENCY_WINDOW_DAYS),
            "change_pct": _change_pct(points, today, EFFICIENCY_WINDOW_DAYS),
            "window_days": EFFICIENCY_WINDOW_DAYS,
        }
    return out


# ------------------------------------------------------------------- year review


def _longest_streak(days: set[date]) -> dict[str, Any] | None:
    best: tuple[int, date, date] | None = None
    for d in sorted(days):
        if d - timedelta(days=1) in days:
            continue
        end = d
        while end + timedelta(days=1) in days:
            end += timedelta(days=1)
        length = (end - d).days + 1
        if best is None or length > best[0]:
            best = (length, d, end)
    if best is None:
        return None
    return {"days": best[0], "start": best[1].isoformat(), "end": best[2].isoformat()}


def _cumulative(acts: list[dict[str, Any]], year: int, through: date) -> list[list[float]]:
    by_day: dict[int, float] = defaultdict(float)
    for a in acts:
        by_day[_day(a).timetuple().tm_yday] += _num(a.get("distance"))
    last = date(year, 12, 31) if through.year != year else through
    total, out = 0.0, []
    for doy in range(1, last.timetuple().tm_yday + 1):
        total += by_day.get(doy, 0.0)
        out.append([doy, round(total, 1)])
    return out


def year_review(activities: list[dict[str, Any]], year: int, today: date) -> dict[str, Any]:
    acts = [a for a in activities if _day(a).year == year]
    runs = [a for a in acts if is_run(a)]
    active_days = {_day(a) for a in acts}

    monthly = [{"month": m, "distance_m": 0.0, "duration_s": 0.0, "count": 0} for m in range(1, 13)]
    for a in acts:
        row = monthly[_day(a).month - 1]
        row["distance_m"] += _num(a.get("distance"))
        row["duration_s"] += _num(a.get("duration"))
        row["count"] += 1
    for row in monthly:
        row["distance_m"] = round(row["distance_m"], 1)
        row["duration_s"] = round(row["duration_s"], 1)

    sports: dict[str, float] = defaultdict(float)
    for a in acts:
        sports[sport_group(a)] += _num(a.get("duration"))

    longest = max(runs, key=lambda a: _num(a.get("distance")), default=None)
    earliest = min(acts, key=lambda a: a["startTimeLocal"][11:16], default=None)
    busiest = max(monthly, key=lambda r: r["distance_m"]) if acts else None

    return {
        "year": year,
        "activities": len(acts),
        "runs": len(runs),
        "distance_m": round(sum(_num(a.get("distance")) for a in acts), 1),
        "run_distance_m": round(sum(_num(a.get("distance")) for a in runs), 1),
        "duration_s": round(sum(_num(a.get("duration")) for a in acts), 1),
        "elevation_m": round(sum(_num(a.get("elevationGain")) for a in acts), 1),
        "calories": round(sum(_num(a.get("calories")) for a in acts)),
        "active_days": len(active_days),
        "longest_streak": _longest_streak(active_days),
        "longest_run": longest
        and {
            "distance_m": round(_num(longest.get("distance")), 1),
            "duration_s": round(_num(longest.get("duration")), 1),
            "date": _day(longest).isoformat(),
            "name": longest.get("activityName") or "",
        },
        "earliest_start": earliest
        and {
            "time": earliest["startTimeLocal"][11:16],
            "date": _day(earliest).isoformat(),
            "name": earliest.get("activityName") or "",
        },
        "busiest_month": busiest and {"month": busiest["month"], "distance_m": busiest["distance_m"]},
        "monthly": monthly,
        "sports": [
            {"sport": s, "duration_s": round(v, 1)} for s, v in sorted(sports.items(), key=lambda kv: -kv[1])
        ],
        "cumulative": _cumulative(acts, year, today),
    }


# ------------------------------------------------------------------------- shoes


def shoe_summary(shoe: dict[str, Any], today: date) -> dict[str, Any]:
    """One shoe: lifetime distance, wear against its limit, projected retirement."""
    distance = _num(shoe.get("distance_m"))
    limit = _num(shoe.get("max_m")) or None
    acts = sorted(shoe.get("activities") or [], key=lambda a: a["date"])

    total, series = 0.0, []
    for a in acts:
        total += _num(a.get("distance_m"))
        series.append([a["date"], round(total, 1)])

    cutoff = today - timedelta(days=28)
    recent = sum(_num(a.get("distance_m")) for a in acts if date.fromisoformat(a["date"]) > cutoff)
    weekly = recent / 4
    wear = distance / limit if limit else None

    retire_on = None
    if limit and weekly > 0 and distance < limit:
        retire_on = (today + timedelta(weeks=(limit - distance) / weekly)).isoformat()

    if wear is None:
        status = "unknown"
    elif wear >= 1:
        status = "retire"
    elif wear >= 0.8:
        status = "soon"
    else:
        status = "good"

    return {
        "name": shoe.get("name") or "Shoes",
        "distance_m": round(distance, 1),
        "max_m": limit and round(limit, 1),
        "wear": wear and round(wear, 4),
        "status": status,
        "activities": shoe.get("activity_count") or len(acts),
        "since": shoe.get("since"),
        "active": shoe.get("active", True),
        "weekly_m": round(weekly, 1),
        "retire_on": retire_on,
        "series": series,
    }


# ----------------------------------------------------------------------- records


def records(raw: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for r in raw:
        type_id = r.get("typeId")
        if type_id not in RECORD_TYPES:
            continue
        label, kind = RECORD_TYPES[type_id]
        value = _num(r.get("value"))
        if value <= 0:
            continue
        when = r.get("prStartTimeGmtFormatted") or r.get("actStartDateTimeInGMTFormatted") or ""
        row: dict[str, Any] = {
            "type_id": type_id,
            "label": label,
            "kind": kind,
            "value": round(value, 2),
            "date": when[:10] or None,
            "activity": r.get("activityName"),
        }
        if type_id in RECORD_DISTANCES_M:
            row["distance_m"] = RECORD_DISTANCES_M[type_id]
        out.append(row)
    out.sort(key=lambda r: r["type_id"])
    return out


# -------------------------------------------------------------------------- all


def build(raw: dict[str, Any], today: date) -> dict[str, Any]:
    activities = raw.get("activities") or []
    years = sorted({_day(a).year for a in activities}, reverse=True)
    return {
        "synced_at": raw.get("synced_at"),
        "unit_system": raw.get("unit_system"),
        "activity_count": len(activities),
        "load": training_load(activities, today),
        "efficiency": efficiency(activities, today),
        "years": {str(y): year_review(activities, y, today) for y in years},
        "shoes": [shoe_summary(s, today) for s in raw.get("shoes") or []],
        "records": records(raw.get("records") or []),
    }

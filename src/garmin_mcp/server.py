"""Garmin Connect MCP server (stdio, local only).

Every tool returns structured JSON. Credentials never pass through this
process: it only resumes the session tokens created by ``garmin-mcp-login``.
"""

import datetime as dt
import logging
import sys
from collections.abc import Callable
from typing import Any, Literal

from garminconnect import (
    GarminConnectAuthenticationError,
    GarminConnectConnectionError,
    GarminConnectNotFoundError,
    GarminConnectTooManyRequestsError,
    parse_activity_detail_metrics,
)
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from .auth import LOGIN_HINT, NotLoggedIn, get_client, reset_client
from .workouts import Sport, Step, build_workout, edit_workout

# stdout is the MCP channel; keep logs on stderr and quiet enough that nothing
# auth-related is ever printed.
logging.basicConfig(stream=sys.stderr, level=logging.WARNING)

mcp = MCPServer(
    "garmin",
    instructions=(
        "Tools for the user's Garmin Connect account. Read tools return raw-ish JSON "
        "for your own analysis (distances in meters, durations in seconds, speeds in m/s). "
        "Write tools create/edit/schedule/delete workouts in the user's Garmin library and "
        "calendar; confirm with the user before deleting anything."
    ),
)


def _call[T](fn: Callable[[], T]) -> T:
    """Run a Garmin call, turning expected failures into messages the model can read."""
    try:
        return fn()
    except NotLoggedIn as e:
        raise ToolError(str(e)) from e
    except GarminConnectAuthenticationError as e:
        reset_client()
        raise ToolError(f"Garmin session rejected. {LOGIN_HINT}") from e
    except GarminConnectTooManyRequestsError as e:
        raise ToolError("Garmin rate limit hit (429). Wait a few minutes and retry.") from e
    except GarminConnectNotFoundError as e:
        raise ToolError(f"Not found: {e}") from e
    except (GarminConnectConnectionError, ValueError) as e:
        raise ToolError(str(e)) from e


def _sections(**fetchers: Callable[[], Any]) -> dict[str, Any]:
    """Fetch several independent sections; one failing doesn't sink the rest."""
    out: dict[str, Any] = {}
    errors: dict[str, str] = {}
    for name, fetch in fetchers.items():
        try:
            out[name] = _call(fetch)
        except ToolError as e:
            if "Garmin session" in str(e) or "No valid Garmin session" in str(e):
                raise
            errors[name] = str(e)
    if errors:
        out["errors"] = errors
    return out


def _today() -> str:
    return dt.date.today().isoformat()


def _pace_s_per_km(speed_mps: float | None) -> float | None:
    return round(1000 / speed_mps, 1) if speed_mps else None


def _activity_summary(a: dict[str, Any]) -> dict[str, Any]:
    return {
        "activity_id": a.get("activityId"),
        "name": a.get("activityName"),
        "type": (a.get("activityType") or {}).get("typeKey"),
        "start_local": a.get("startTimeLocal"),
        "duration_s": a.get("duration"),
        "moving_duration_s": a.get("movingDuration"),
        "distance_m": a.get("distance"),
        "avg_hr": a.get("averageHR"),
        "max_hr": a.get("maxHR"),
        "avg_speed_mps": a.get("averageSpeed"),
        "avg_pace_s_per_km": _pace_s_per_km(a.get("averageSpeed")),
        "avg_power_w": a.get("avgPower"),
        "normalized_power_w": a.get("normPower"),
        "avg_cadence": a.get("averageRunningCadenceInStepsPerMinute")
        or a.get("averageBikingCadenceInRevPerMinute"),
        "elevation_gain_m": a.get("elevationGain"),
        "calories": a.get("calories"),
        "training_load": a.get("activityTrainingLoad"),
        "aerobic_te": a.get("aerobicTrainingEffect"),
        "anaerobic_te": a.get("anaerobicTrainingEffect"),
        "vo2max": a.get("vO2MaxValue"),
    }


# ---------------------------------------------------------------- read tools


@mcp.tool()
def list_activities(
    limit: int = 20,
    start_date: str | None = None,
    end_date: str | None = None,
    activity_type: str | None = None,
) -> list[dict[str, Any]]:
    """List recent activities (newest first) with key summary metrics.

    Dates are YYYY-MM-DD. activity_type examples: running, cycling, swimming,
    walking, hiking, strength_training, multi_sport.
    """
    client = _call(get_client)
    if start_date:
        activities = _call(lambda: client.get_activities_by_date(start_date, end_date, activity_type))
    else:
        activities = _call(lambda: client.get_activities(0, limit, activity_type))
    if not isinstance(activities, list):
        return []
    return [_activity_summary(a) for a in activities[:limit]]


@mcp.tool()
def get_activity_detail(
    activity_id: int, include_samples: bool = False, max_samples: int = 500
) -> dict[str, Any]:
    """Full metrics for one activity: summary, laps/splits, HR and power time-in-zone.

    include_samples adds a time series (HR, pace/speed, power, cadence, elevation, ...)
    downsampled to at most max_samples points.
    """
    client = _call(get_client)
    aid = str(activity_id)
    fetchers: dict[str, Callable[[], Any]] = {
        "summary": lambda: client.get_activity(aid),
        "splits": lambda: client.get_activity_splits(aid),
        "hr_time_in_zones": lambda: client.get_activity_hr_in_timezones(aid),
        "power_time_in_zones": lambda: client.get_activity_power_in_timezones(aid),
    }
    if include_samples:
        fetchers["samples"] = lambda: parse_activity_detail_metrics(
            client.get_activity_details(aid, maxchart=max_samples, maxpoly=0)
        )
    return _sections(**fetchers)


@mcp.tool()
def get_daily_summary(date: str | None = None, include_raw: bool = False) -> dict[str, Any]:
    """Daily wellness snapshot for a date (YYYY-MM-DD, default today):
    steps, resting HR, stress, body battery, intensity minutes, sleep."""
    client = _call(get_client)
    day = date or _today()
    data = _sections(
        summary=lambda: client.get_user_summary(day),
        sleep=lambda: client.get_sleep_data(day),
    )
    s = data.get("summary") or {}
    sleep = (data.get("sleep") or {}).get("dailySleepDTO") or {}
    result: dict[str, Any] = {
        "date": day,
        "steps": s.get("totalSteps"),
        "resting_hr": s.get("restingHeartRate"),
        "min_hr": s.get("minHeartRate"),
        "max_hr": s.get("maxHeartRate"),
        "avg_stress": s.get("averageStressLevel"),
        "max_stress": s.get("maxStressLevel"),
        "body_battery": {
            "most_recent": s.get("bodyBatteryMostRecentValue"),
            "high": s.get("bodyBatteryHighestValue"),
            "low": s.get("bodyBatteryLowestValue"),
            "charged": s.get("bodyBatteryChargedValue"),
            "drained": s.get("bodyBatteryDrainedValue"),
        },
        "intensity_minutes": {
            "moderate": s.get("moderateIntensityMinutes"),
            "vigorous": s.get("vigorousIntensityMinutes"),
        },
        "calories": {"total": s.get("totalKilocalories"), "active": s.get("activeKilocalories")},
        "sleep": {
            "score": ((sleep.get("sleepScores") or {}).get("overall") or {}).get("value"),
            "total_s": sleep.get("sleepTimeSeconds"),
            "deep_s": sleep.get("deepSleepSeconds"),
            "light_s": sleep.get("lightSleepSeconds"),
            "rem_s": sleep.get("remSleepSeconds"),
            "awake_s": sleep.get("awakeSleepSeconds"),
        },
    }
    if "errors" in data:
        result["errors"] = data["errors"]
    if include_raw:
        result["raw"] = {"summary": data.get("summary"), "sleep": data.get("sleep")}
    return result


@mcp.tool()
def get_training_status(date: str | None = None) -> dict[str, Any]:
    """Training status/load, VO2max and training readiness for a date (default today).

    Availability depends on the user's device; missing sections are reported in 'errors'.
    """
    client = _call(get_client)
    day = date or _today()
    return {
        "date": day,
        **_sections(
            training_status=lambda: client.get_training_status(day),
            max_metrics=lambda: client.get_max_metrics(day),
            training_readiness=lambda: client.get_training_readiness(day),
        ),
    }


METERS_PER_MILE = 1609.344


def _pacepro_summary(p: dict[str, Any]) -> dict[str, Any]:
    goal_speed = p.get("goalSpeed")
    return {
        "plan_id": p.get("paceBandPk"),
        "name": p.get("name"),
        "course_id": p.get("courseId") or None,
        "distance_m": p.get("totalDistance"),
        "goal_time_s": p.get("goalTime"),
        "goal_pace_s_per_km": _pace_s_per_km(goal_speed),
        "goal_pace_s_per_mile": round(METERS_PER_MILE / goal_speed, 1) if goal_speed else None,
        "split_type": p.get("splitType"),
        "distance_unit": p.get("distanceUnit"),
        "pacing_strategy": p.get("pacingStrategy"),
        "uphill_effort": p.get("uphillEffort"),
        "manual_pace_edit": p.get("manualPaceEdit"),
        "event_date": p.get("eventDate"),
        "created": p.get("createdDate"),
        "updated": p.get("lastUpdatedDate"),
    }


@mcp.tool()
def list_pacepro_plans() -> list[dict[str, Any]]:
    """List the user's PacePro pacing plans (goal time, distance, pacing strategy).

    pacing_strategy and uphill_effort are Garmin's raw slider values.
    """
    client = _call(get_client)
    plans = _call(lambda: client.connectapi("/course-service/pacebands/summaries"))
    if not isinstance(plans, list):
        return []
    return [_pacepro_summary(p) for p in plans]


@mcp.tool()
def get_pacepro_plan(plan_id: int, include_points: bool = False) -> dict[str, Any]:
    """One PacePro plan with its per-split targets (distance, cumulative time, target pace).

    include_points adds each split's start/end GPS coordinates.
    """
    client = _call(get_client)
    data = _call(lambda: client.connectapi(f"/course-service/pacebands/{int(plan_id)}")) or {}
    splits = []
    for i, sp in enumerate(data.get("paceBandSplits") or [], start=1):
        speed = sp.get("splitAvgSpeed")
        split = {
            "split": i,
            "distance_m": sp.get("splitDistance"),
            "cumulative_distance_m": sp.get("cumulativeDistanceFromStart"),
            "cumulative_time_s": sp.get("cumulativeTimeFromStart"),
            "target_speed_mps": speed,
            "target_pace_s_per_km": _pace_s_per_km(speed),
            "target_pace_s_per_mile": round(METERS_PER_MILE / speed, 1) if speed else None,
        }
        if include_points:
            split["start_point"] = sp.get("startPoint")
            split["end_point"] = sp.get("endPoint")
        splits.append(split)
    return {**_pacepro_summary(data.get("paceBandSummary") or {}), "splits": splits}


# --------------------------------------------------------------- write tools


def build_pacepro_splits(
    distance_m: float, goal_time_s: float, split_m: float, split_change_pct: float
) -> list[dict[str, Any]]:
    """Split a race into fixed-length splits whose times sum exactly to goal_time_s.

    split_change_pct is the speed change from the first split to the last:
    positive = negative split (finish faster), negative = positive split, 0 = even.
    Speed changes linearly across splits.
    """
    if distance_m <= 0 or goal_time_s <= 0:
        raise ValueError("distance_m and goal_time_s must be positive")
    lengths: list[float] = []
    remaining = distance_m
    while remaining > 1e-6:
        lengths.append(min(split_m, remaining))
        remaining -= lengths[-1]
    # Like Garmin, fold a short leftover (< half a split) into the final split.
    if len(lengths) > 1 and lengths[-1] < split_m / 2:
        leftover = lengths.pop()
        lengths[-1] += leftover
    n = len(lengths)
    ramp = split_change_pct / 100.0
    # relative speed for split i, linear from (1 - ramp/2) to (1 + ramp/2)
    rel = [1.0 + ramp * ((i / (n - 1)) - 0.5) if n > 1 else 1.0 for i in range(n)]
    if min(rel) <= 0:
        raise ValueError("split_change_pct is too extreme")
    # choose base speed so that total time == goal_time_s
    base = sum(length / r for length, r in zip(lengths, rel, strict=True)) / goal_time_s
    splits: list[dict[str, Any]] = []
    cum_d = cum_t = 0.0
    null_point = {"elevation": None, "latitude": None, "longitude": None}
    for length, r in zip(lengths, rel, strict=True):
        speed = base * r
        cum_d += length
        cum_t += length / speed
        splits.append(
            {
                "cumulativeDistanceFromStart": round(cum_d, 3),
                "splitAvgSpeed": speed,
                "cumulativeTimeFromStart": round(cum_t, 3),
                "splitDistance": length,
                "startPoint": dict(null_point),
                "endPoint": dict(null_point),
            }
        )
    return splits


@mcp.tool()
def create_pacepro_plan(
    name: str,
    distance_m: float,
    goal_time_s: float,
    split_unit: Literal["mile", "km"] = "mile",
    split_change_pct: float = 0.0,
) -> dict[str, Any]:
    """Create a new PacePro pacing plan (not tied to a course) in Garmin Connect.

    distance_m: race distance (5K = 5000, 10K = 10000, half = 21097.5, marathon = 42195).
    goal_time_s: finish time in seconds. split_unit: one split per mile or per km.
    split_change_pct: speed change from first to last split; e.g. 4 = gradual negative
    split finishing ~4% faster, -4 = positive split, 0 = even pacing.
    Creates a new plan only; it never modifies existing ones. Returns the new plan.
    """
    split_m = METERS_PER_MILE if split_unit == "mile" else 1000.0
    splits = _call(lambda: build_pacepro_splits(distance_m, goal_time_s, split_m, split_change_pct))
    body = {
        "paceBandSplits": splits,
        "paceBandSummary": {
            "courseId": None,
            "goalTime": goal_time_s,
            "goalSpeed": distance_m / goal_time_s,
            "name": name,
            "splitType": "DISTANCE_MILE" if split_unit == "mile" else "DISTANCE_KILOMETER",
            "totalDistance": distance_m,
            "uphillEffort": 0,
            "pacingStrategy": 0,
            "manualPaceEdit": True,
            "distanceUnit": "MILE" if split_unit == "mile" else "KILOMETER",
            "elevationSegmentationTolerance": 50,
            "paceFactor": 2,
            "elevationSegmentMinLength": 1700,
        },
    }
    client = _call(get_client)
    created = _call(
        lambda: client.client.post("connectapi", "/course-service/pacebands", json=body, api=True)
    )
    plan_id = (created or {}).get("paceBandPk") or ((created or {}).get("paceBandSummary") or {}).get(
        "paceBandPk"
    )
    if not plan_id:
        return {"status": "created", "garmin_response": created}
    return {"status": "created", **get_pacepro_plan(int(plan_id))}


@mcp.tool()
def delete_pacepro_plan(plan_id: int) -> dict[str, Any]:
    """Permanently delete a PacePro plan from Garmin Connect. Confirm with the user first."""
    client = _call(get_client)
    _call(lambda: client.client.delete("connectapi", f"/course-service/pacebands/{int(plan_id)}", api=True))
    return {"deleted": True, "plan_id": plan_id}


@mcp.tool()
def create_workout(
    sport: Sport, name: str, steps: list[Step], description: str | None = None
) -> dict[str, Any]:
    """Create a structured workout in the user's Garmin Connect workout library.

    Each step ends after duration_s or distance_m (or the lap button if neither).
    Use type 'repeat' with iterations + nested steps for intervals. Example:
    [{"type":"warmup","duration_s":600},
     {"type":"repeat","iterations":5,"steps":[
        {"type":"interval","distance_m":1000,"target":{"kind":"pace","low":"4:30","high":"4:45"}},
        {"type":"recovery","duration_s":120}]},
     {"type":"cooldown","duration_s":600}]
    Returns the new workout_id (use with schedule_workout).
    """
    payload = _call(lambda: build_workout(sport, name, steps, description))
    client = _call(get_client)
    created = _call(lambda: client.upload_workout(payload))
    return {
        "workout_id": created.get("workoutId"),
        "name": created.get("workoutName"),
        "sport": sport,
        "estimated_duration_s": created.get("estimatedDurationInSecs"),
    }


def _calendar_entries(client: Any, workout_id: int, day: dt.date) -> list[dict[str, Any]]:
    """Every calendar entry for this workout in the month Garmin returns for ``day``."""
    calendar = client.get_scheduled_workouts(day.year, day.month) or {}
    return [
        item
        for item in calendar.get("calendarItems") or []
        if item.get("itemType") == "workout" and item.get("workoutId") == workout_id
    ]


def _is_scheduled(client: Any, workout_id: int, day: dt.date) -> bool:
    return any(e.get("date") == day.isoformat() for e in _calendar_entries(client, workout_id, day))


@mcp.tool()
def update_workout(
    workout_id: int,
    name: str | None = None,
    steps: list[Step] | None = None,
    description: str | None = None,
    schedule_date: str | None = None,
) -> dict[str, Any]:
    """Edit an existing workout in place, and optionally put it on the Garmin calendar.

    Only the fields you pass change. steps uses the same format as create_workout and
    replaces ALL existing steps, so call get_workout first and send the complete list.
    The sport can't change. The workout keeps its id, so days it is already scheduled
    on get the edited version too; tell the user if that matters.
    schedule_date (YYYY-MM-DD) adds that day to the calendar; it doesn't remove other
    days, so to move a workout call unschedule_workout first. To schedule without
    editing, use schedule_workout.
    """
    if name is None and steps is None and description is None:
        raise ToolError("Nothing to edit: pass name, steps or description.")
    # Checked first so a bad date can't leave the edit saved but unscheduled.
    day = _call(lambda: dt.date.fromisoformat(schedule_date)) if schedule_date is not None else None
    client = _call(get_client)
    current = _call(lambda: client.get_workout_by_id(workout_id))
    edited = _call(lambda: edit_workout(current, name, steps, description))
    _call(lambda: client.update_workout(workout_id, edited))
    result: dict[str, Any] = {
        "status": "updated",
        "workout_id": workout_id,
        "name": edited.get("workoutName"),
        "sport": (edited.get("sportType") or {}).get("sportTypeKey"),
        "estimated_duration_s": edited.get("estimatedDurationInSecs"),
    }
    if day is None:
        return result
    try:
        if _call(lambda: _is_scheduled(client, workout_id, day)):
            result["already_scheduled"] = True
        else:
            _call(lambda: client.schedule_workout(workout_id, day.isoformat()))
        result["scheduled_date"] = day.isoformat()
    except ToolError as e:
        # The edit is already saved, so report both halves instead of a plain failure.
        result["schedule_error"] = f"Edit saved, but scheduling failed: {e}"
    return result


@mcp.tool()
def schedule_workout(workout_id: int, date: str) -> dict[str, Any]:
    """Put an existing workout on the Garmin Connect calendar (YYYY-MM-DD); it syncs to the watch."""
    client = _call(get_client)
    result = _call(lambda: client.schedule_workout(workout_id, date))
    return {"workout_id": workout_id, "date": date, "garmin_response": result}


UNSCHEDULE_MONTHS = 12  # Garmin's calendar is read a month at a time


@mcp.tool()
def unschedule_workout(workout_id: int) -> dict[str, Any]:
    """Take a workout off the Garmin Connect calendar: every day from today on, up to a year ahead.

    The workout stays in the library, and past days are left alone.
    To move a workout to another day, call this first, then schedule_workout.
    """
    client = _call(get_client)
    today = dt.date.today()
    upcoming: dict[int, str] = {}  # by entry id: neighbouring months can repeat an entry
    for i in range(UNSCHEDULE_MONTHS + 1):
        years, month = divmod(today.month - 1 + i, 12)
        start = dt.date(today.year + years, month + 1, 1)
        for entry in _call(lambda start=start: _calendar_entries(client, workout_id, start)):
            if str(entry.get("date")) >= today.isoformat():
                upcoming[entry["id"]] = entry["date"]
    if not upcoming:
        raise ToolError(f"Workout {workout_id} isn't on the calendar from today on.")
    for entry_id in upcoming:
        _call(lambda entry_id=entry_id: client.unschedule_workout(entry_id))
    return {"workout_id": workout_id, "removed_dates": sorted(upcoming.values())}


@mcp.tool()
def list_workouts(start: int = 0, limit: int = 50) -> list[dict[str, Any]]:
    """List workouts in the user's Garmin Connect library."""
    client = _call(get_client)
    workouts = _call(lambda: client.get_workouts(start, limit)) or []
    return [
        {
            "workout_id": w.get("workoutId"),
            "name": w.get("workoutName"),
            "sport": (w.get("sportType") or {}).get("sportTypeKey"),
            "estimated_duration_s": w.get("estimatedDurationInSecs"),
            "created": w.get("createdDate"),
            "updated": w.get("updatedDate"),
        }
        for w in workouts
    ]


@mcp.tool()
def get_workout(workout_id: int) -> dict[str, Any]:
    """Full Garmin JSON for one workout, including all steps and targets."""
    client = _call(get_client)
    return _call(lambda: client.get_workout_by_id(workout_id))


@mcp.tool()
def delete_workout(workout_id: int) -> dict[str, Any]:
    """Permanently delete a workout from the Garmin library. Confirm with the user first."""
    client = _call(get_client)
    _call(lambda: client.delete_workout(workout_id))
    return {"deleted": True, "workout_id": workout_id}


def main(transport: Literal["stdio"] = "stdio") -> None:
    mcp.run(transport)


if __name__ == "__main__":
    main()

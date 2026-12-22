import datetime as dt
from typing import Any

from garminconnect import GarminConnectConnectionError

from garmin_mcp import server
from garmin_mcp.auth import NotLoggedIn

EXPECTED_TOOLS = {
    "list_activities",
    "get_activity_detail",
    "get_daily_summary",
    "get_training_status",
    "create_workout",
    "update_workout",
    "schedule_workout",
    "unschedule_workout",
    "list_workouts",
    "get_workout",
    "delete_workout",
    "list_pacepro_plans",
    "get_pacepro_plan",
    "create_pacepro_plan",
    "delete_pacepro_plan",
}


def payload(result: Any) -> Any:
    assert not result.is_error, result.content
    data = result.structured_content
    return data["result"] if isinstance(data, dict) and set(data) == {"result"} else data


async def test_lists_all_tools(mcp_client):
    tools = (await mcp_client.list_tools()).tools
    assert {t.name for t in tools} == EXPECTED_TOOLS


async def test_not_logged_in_returns_readable_error(mcp_client, monkeypatch):
    def not_logged_in():
        raise NotLoggedIn("No valid Garmin session. Run ./run")

    monkeypatch.setattr(server, "get_client", not_logged_in)
    result = await mcp_client.call_tool("list_activities", {"limit": 1})
    assert result.is_error
    assert "No valid Garmin session" in result.content[0].text


async def test_list_activities_is_trimmed(mcp_client, fake_garmin):
    activities = payload(await mcp_client.call_tool("list_activities", {"limit": 5}))
    assert len(activities) == 2
    run = activities[0]
    assert run["activity_id"] == 101
    assert run["type"] == "running"
    assert run["avg_pace_s_per_km"] == 300.0
    assert run["training_load"] == 82.5


async def test_activity_detail_isolates_failing_sections(mcp_client, fake_garmin):
    detail = payload(await mcp_client.call_tool("get_activity_detail", {"activity_id": 101}))
    assert detail["splits"]["lapDTOs"][0]["distance"] == 1000.0
    assert "power_time_in_zones" not in detail
    assert "no power data" in detail["errors"]["power_time_in_zones"]


async def test_daily_summary(mcp_client, fake_garmin):
    day = payload(await mcp_client.call_tool("get_daily_summary", {"date": "2026-10-01"}))
    assert day["steps"] == 12345
    assert day["resting_hr"] == 48
    assert day["sleep"]["score"] == 84
    assert day["body_battery"]["most_recent"] == 71


async def test_training_status(mcp_client, fake_garmin):
    status = payload(await mcp_client.call_tool("get_training_status", {"date": "2026-10-01"}))
    assert status["max_metrics"]["generic"]["vo2MaxValue"] == 55


async def test_create_and_schedule_workout(mcp_client, fake_garmin):
    created = payload(
        await mcp_client.call_tool(
            "create_workout",
            {
                "sport": "running",
                "name": "Tempo",
                "steps": [
                    {"type": "warmup", "duration_s": 600},
                    {
                        "type": "interval",
                        "duration_s": 1200,
                        "target": {"kind": "heart_rate", "low": 160, "high": 170},
                    },
                    {"type": "cooldown", "duration_s": 600},
                ],
            },
        )
    )
    assert created["workout_id"] == 555
    assert created["estimated_duration_s"] == 2400
    (uploaded,) = fake_garmin.uploaded
    assert uploaded["workoutName"] == "Tempo"
    assert len(uploaded["workoutSegments"][0]["workoutSteps"]) == 3

    scheduled = payload(
        await mcp_client.call_tool("schedule_workout", {"workout_id": 555, "date": "2026-10-20"})
    )
    assert scheduled["date"] == "2026-10-20"
    assert fake_garmin.scheduled == [(555, "2026-10-20")]


async def test_invalid_workout_is_rejected_before_upload(mcp_client, fake_garmin):
    result = await mcp_client.call_tool(
        "create_workout", {"sport": "running", "name": "bad", "steps": [{"type": "repeat"}]}
    )
    assert result.is_error
    assert fake_garmin.uploaded == []


async def test_update_workout_changes_only_what_is_passed(mcp_client, fake_garmin):
    result = payload(await mcp_client.call_tool("update_workout", {"workout_id": 9, "name": "6x1k"}))
    assert result["status"] == "updated"
    assert "scheduled_date" not in result
    ((workout_id, sent),) = fake_garmin.updated
    assert workout_id == 9
    assert sent == {**fake_garmin.get_workout_by_id(9), "workoutName": "6x1k"}
    assert fake_garmin.scheduled == []


async def test_update_workout_replaces_steps_and_schedules_once(mcp_client, fake_garmin):
    args = {
        "workout_id": 9,
        "steps": [{"type": "warmup", "duration_s": 600}, {"type": "interval", "duration_s": 1200}],
        "schedule_date": "2026-10-20",
    }
    result = payload(await mcp_client.call_tool("update_workout", args))
    assert result["estimated_duration_s"] == 1800
    assert result["scheduled_date"] == "2026-10-20"
    sent = fake_garmin.updated[0][1]
    assert sent["workoutName"] == "5x1k"
    assert sent["description"] == "track"
    assert sent["estimatedDistanceInMeters"] is None
    assert len(sent["workoutSegments"][0]["workoutSteps"]) == 2

    again = payload(await mcp_client.call_tool("update_workout", args))
    assert again["already_scheduled"] is True
    assert fake_garmin.scheduled == [(9, "2026-10-20")]


async def test_bad_workout_edit_changes_nothing(mcp_client, fake_garmin):
    bad_edits: list[dict[str, Any]] = [
        {},
        {"schedule_date": "2026-10-20"},
        {"name": " "},
        {"steps": []},
        {"name": "x", "schedule_date": "20 Oct"},
        {"name": "x", "schedule_date": ""},
    ]
    for args in bad_edits:
        assert (await mcp_client.call_tool("update_workout", {"workout_id": 9, **args})).is_error, args
    assert fake_garmin.updated == []
    assert fake_garmin.scheduled == []


async def test_update_workout_reports_saved_edit_when_scheduling_fails(mcp_client, fake_garmin, monkeypatch):
    def refuse(*_: Any) -> None:
        raise GarminConnectConnectionError("calendar down")

    monkeypatch.setattr(fake_garmin, "schedule_workout", refuse)
    args = {"workout_id": 9, "name": "x", "schedule_date": "2026-10-20"}
    result = payload(await mcp_client.call_tool("update_workout", args))
    assert result["status"] == "updated"
    assert "calendar down" in result["schedule_error"]
    assert "scheduled_date" not in result


async def test_unschedule_removes_every_upcoming_day(mcp_client, fake_garmin):
    today = dt.date.today()
    past, now, later = (str(today + dt.timedelta(days=d)) for d in (-1, 0, 300))
    fake_garmin.scheduled = [(9, past), (8, now), (9, now), (9, later)]
    result = payload(await mcp_client.call_tool("unschedule_workout", {"workout_id": 9}))
    assert result == {"workout_id": 9, "removed_dates": [now, later]}
    assert fake_garmin.unscheduled == [702, 703]
    assert fake_garmin.deleted == []

    again = await mcp_client.call_tool("unschedule_workout", {"workout_id": 9})
    assert again.is_error
    assert "isn't on the calendar" in again.content[0].text


async def test_workout_library(mcp_client, fake_garmin):
    workouts = payload(await mcp_client.call_tool("list_workouts", {}))
    assert workouts[0]["workout_id"] == 9
    assert workouts[0]["sport"] == "running"
    assert payload(await mcp_client.call_tool("get_workout", {"workout_id": 9}))["workoutId"] == 9
    assert payload(await mcp_client.call_tool("delete_workout", {"workout_id": 9}))["deleted"] is True
    assert fake_garmin.deleted == [9]


async def test_list_pacepro_plans(mcp_client, fake_garmin):
    (plan,) = payload(await mcp_client.call_tool("list_pacepro_plans", {}))
    assert plan["plan_id"] == 42
    assert plan["course_id"] is None  # Garmin uses 0 for "no course"
    assert plan["goal_time_s"] == 1495
    assert plan["goal_pace_s_per_km"] == 299.0
    assert plan["goal_pace_s_per_mile"] == round(1609.344 / (5000 / 1495), 1)


async def test_get_pacepro_plan_splits_without_points(mcp_client, fake_garmin):
    plan = payload(await mcp_client.call_tool("get_pacepro_plan", {"plan_id": 42}))
    assert plan["name"] == "sub 25 5k"
    (split,) = plan["splits"]
    assert split["split"] == 1
    assert split["target_pace_s_per_mile"] == 489.6
    assert "start_point" not in split


async def test_get_pacepro_plan_with_points(mcp_client, fake_garmin):
    plan = payload(await mcp_client.call_tool("get_pacepro_plan", {"plan_id": 42, "include_points": True}))
    assert plan["splits"][0]["start_point"] == {"latitude": 1.0, "longitude": 2.0}


async def test_unknown_pacepro_plan_is_readable_error(mcp_client, fake_garmin):
    result = await mcp_client.call_tool("get_pacepro_plan", {"plan_id": 7})
    assert result.is_error
    assert "Not found" in result.content[0].text


async def test_create_pacepro_plan_posts_even_splits(mcp_client, fake_garmin):
    result = payload(
        await mcp_client.call_tool(
            "create_pacepro_plan",
            {"name": "Goal 5k", "distance_m": 5000, "goal_time_s": 1500, "split_unit": "km"},
        )
    )
    assert result["status"] == "created"
    assert result["plan_id"] == 42
    ((path, body),) = fake_garmin.client.posted
    assert path == "/course-service/pacebands"
    summary = body["paceBandSummary"]
    assert summary["name"] == "Goal 5k"
    assert summary["splitType"] == "DISTANCE_KILOMETER"
    assert summary["manualPaceEdit"] is True
    splits = body["paceBandSplits"]
    assert [s["splitDistance"] for s in splits] == [1000.0] * 5
    assert {round(s["splitAvgSpeed"], 9) for s in splits} == {round(5000 / 1500, 9)}
    assert splits[-1]["cumulativeTimeFromStart"] == 1500.0


async def test_delete_pacepro_plan(mcp_client, fake_garmin):
    result = payload(await mcp_client.call_tool("delete_pacepro_plan", {"plan_id": 42}))
    assert result == {"deleted": True, "plan_id": 42}
    assert fake_garmin.client.deleted == ["/course-service/pacebands/42"]

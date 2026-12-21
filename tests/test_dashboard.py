"""Dashboard: analytics math, cache privacy, and the localhost server's defenses."""

from __future__ import annotations

import http.client
import json
import stat
import threading
from collections.abc import Iterator
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest
from garminconnect import GarminConnectAuthenticationError

from garmin_mcp.auth import SignIn
from garmin_mcp.dashboard import data, metrics, server

from .conftest import FAKE_TOKEN, FakeGarmin

TODAY = date(2026, 12, 7)


def act(day: str, **kw: Any) -> dict[str, Any]:
    base = {
        "activityId": hash(day) % 10**6,
        "activityName": "Run",
        "startTimeLocal": f"{day} 07:30:00",
        "typeKey": "running",
    }
    return base | kw


# ------------------------------------------------------------------ training load


def test_fitness_and_fatigue_are_exponentially_weighted():
    result = metrics.training_load([act("2026-12-01", activityTrainingLoad=420.0)], date(2026, 12, 2))
    first, second = result["days"]
    assert first["fitness"] == pytest.approx(10.0)  # 420 / 42
    assert first["fatigue"] == pytest.approx(60.0)  # 420 / 7
    assert second["fitness"] == pytest.approx(10.0 * 41 / 42, abs=0.01)
    assert second["fatigue"] == pytest.approx(60.0 * 6 / 7, abs=0.01)
    assert second["form"] == pytest.approx(second["fitness"] - second["fatigue"], abs=0.01)


def test_form_is_withheld_until_fitness_builds():
    result = metrics.training_load([act("2026-12-01", activityTrainingLoad=42.0)], date(2026, 12, 1))
    assert result["days"][0]["form_pct"] is None
    assert result["today"]["zone"] is None


def test_form_zones():
    assert metrics.form_zone(25)["name"] == "Transition"
    assert metrics.form_zone(10)["name"] == "Fresh"
    assert metrics.form_zone(0)["name"] == "Neutral"
    assert metrics.form_zone(-20)["name"] == "Optimal"
    assert metrics.form_zone(-45)["name"] == "Overreaching"


def test_missing_load_is_estimated_from_calibrated_hr_zones():
    zones = {"hrTimeInZone_2": 1800.0, "hrTimeInZone_3": 600.0}  # TRIMP = 30*2 + 10*3 = 90
    calibrator = act("2026-12-02", activityTrainingLoad=45.0, **zones)  # 0.5 load per TRIMP
    old = act("2026-12-01", **zones)
    result = metrics.training_load([old, calibrator], date(2026, 12, 2))
    first = result["days"][0]
    assert first["load"] == pytest.approx(45.0)
    assert first["estimated"] is True
    assert result["days"][1]["estimated"] is False
    assert result["last_estimated"] == "2026-12-01"


# ------------------------------------------------------------------- efficiency


def test_effort_classification():
    easy = act("2026-12-01", duration=3000.0, averageHR=140.0, averageSpeed=2.8, hrTimeInZone_4=60.0)
    hard = act("2026-12-02", duration=3000.0, averageHR=165.0, averageSpeed=3.2, anaerobicTrainingEffect=2.4)
    mixed = act("2026-12-03", duration=3000.0, averageHR=155.0, averageSpeed=3.0, hrTimeInZone_4=500.0)
    short = act("2026-12-04", duration=600.0, averageHR=140.0, averageSpeed=2.8)
    ride = act("2026-12-05", duration=3000.0, averageHR=140.0, averageSpeed=7.0, typeKey="cycling")
    assert metrics.classify_effort(easy) == "aerobic"
    assert metrics.classify_effort(hard) == "anaerobic"
    assert metrics.classify_effort(mixed) is None
    assert metrics.classify_effort(short) is None
    assert metrics.classify_effort(ride) is None


def test_efficiency_factor_is_meters_per_heartbeat():
    run = act("2026-12-01", averageSpeed=3.0, averageHR=150.0)
    assert metrics.efficiency_factor(run) == pytest.approx(1.2)
    graded = run | {"avgGradeAdjustedSpeed": 3.3}
    assert metrics.efficiency_factor(graded) == pytest.approx(1.32)


def test_efficiency_change_compares_two_windows():
    runs = []
    for i, ef_speed in enumerate([2.5, 2.5, 2.5, 2.75, 2.75, 2.75]):
        day = (TODAY - timedelta(days=80 - i * 14)).isoformat()
        runs.append(act(day, duration=3000.0, averageHR=150.0, averageSpeed=ef_speed))
    out = metrics.efficiency(runs, TODAY)["aerobic"]
    assert len(out["points"]) == 6
    assert out["change_pct"] == pytest.approx(10.0)


# ------------------------------------------------------------------ year review


def test_year_review():
    acts = [
        act("2026-03-01", distance=10000.0, duration=3600.0, elevationGain=50.0),
        act("2026-03-02", distance=5000.0, duration=1500.0),
        act("2026-03-03", distance=3000.0, duration=1800.0, typeKey="walking"),
        act("2026-05-10", distance=21000.0, duration=7200.0, startTimeLocal="2026-05-10 05:45:00"),
        act("2025-12-31", distance=8000.0, duration=2400.0),
    ]
    y = metrics.year_review(acts, 2026, TODAY)
    assert y["activities"] == 4
    assert y["runs"] == 3
    assert y["distance_m"] == pytest.approx(39000.0)
    assert y["run_distance_m"] == pytest.approx(36000.0)
    assert y["longest_streak"] == {"days": 3, "start": "2026-03-01", "end": "2026-03-03"}
    assert y["longest_run"]["distance_m"] == pytest.approx(21000.0)
    assert y["earliest_start"]["time"] == "05:45"
    assert y["busiest_month"]["month"] == 5
    assert y["monthly"][2]["count"] == 3
    assert {s["sport"] for s in y["sports"]} == {"Running", "Walking"}
    # Cumulative runs to today in the current year, to Dec 31 in past years.
    assert len(y["cumulative"]) == TODAY.timetuple().tm_yday
    assert y["cumulative"][-1][1] == pytest.approx(39000.0)
    assert len(metrics.year_review(acts, 2025, TODAY)["cumulative"]) == 365


# ------------------------------------------------------------------------ shoes


def test_shoe_wear_and_retirement_projection():
    recent = [
        {"date": (TODAY - timedelta(days=d)).isoformat(), "distance_m": 10000.0} for d in (1, 8, 15, 22)
    ]
    shoe = {"name": "Daily trainer", "distance_m": 560000.0, "max_m": 640000.0, "activities": recent}
    s = metrics.shoe_summary(shoe, TODAY)
    assert s["status"] == "soon"  # 87.5% of its limit
    assert s["weekly_m"] == pytest.approx(10000.0)
    assert s["retire_on"] == (TODAY + timedelta(weeks=8)).isoformat()
    assert metrics.shoe_summary(shoe | {"distance_m": 700000.0}, TODAY)["status"] == "retire"
    assert metrics.shoe_summary(shoe | {"max_m": None}, TODAY)["status"] == "unknown"


def test_records_are_labeled_and_empty_ones_dropped():
    raw = [
        {
            "typeId": 3,
            "value": 1590.5,
            "prStartTimeGmtFormatted": "2026-10-24T17:00:22.0",
            "activityName": "5K",
        },
        {"typeId": 16, "value": 0.0},
        {"typeId": 99, "value": 5.0},
    ]
    out = metrics.records(raw)
    assert out == [
        {
            "type_id": 3,
            "label": "5K",
            "kind": "time",
            "value": 1590.5,
            "date": "2026-10-24",
            "activity": "5K",
            "distance_m": 5000.0,
        }
    ]


# ------------------------------------------------------------------------ cache


class SyncGarmin(FakeGarmin):
    profile_id = 7

    def get_activities(self, start: int, limit: int, activitytype: str | None = None) -> list[dict[str, Any]]:
        if start:
            return []
        rows = super().get_activities(0, 2)
        for r in rows:
            r.setdefault("startTimeLocal", "2026-10-02 08:00:00")
            r["ownerFullName"] = "Somebody"
            r["ownerProfileImageUrlLarge"] = "https://example.invalid/me.jpg"
        return rows

    def get_unit_system(self) -> str:
        return "statute_us"

    def get_gear(self, profile: str) -> list[dict[str, Any]]:
        return [
            {
                "uuid": "a" * 32,
                "gearTypeName": "Shoes",
                "customMakeModel": "Racer",
                "maximumMeters": 640000.0,
                "dateBegin": "2026-01-01T00:00:00.0",
                "gearStatusName": "active",
            },
            {"uuid": "b" * 32, "gearTypeName": "Bike", "customMakeModel": "Not a shoe"},
        ]

    def get_gear_stats(self, uuid: str) -> dict[str, Any]:
        return {"totalDistance": 12000.0, "totalActivities": 2}

    def get_gear_activities(self, uuid: str) -> list[dict[str, Any]]:
        return [{"startTimeLocal": "2026-10-01 07:00:00", "distance": 6000.0}]

    def get_personal_record(self) -> list[dict[str, Any]]:
        return [{"typeId": 3, "value": 1590.5}]


@pytest.fixture
def cache_dir(tmp_path, monkeypatch):
    d = tmp_path / "cache"
    monkeypatch.setattr(data, "CACHE_DIR", d)
    monkeypatch.setattr(data, "CACHE_FILE", d / "dashboard.json")
    return d


def test_sync_caches_only_whitelisted_fields_with_private_permissions(cache_dir):
    raw = data.sync(SyncGarmin())
    text = (cache_dir / "dashboard.json").read_text()
    assert FAKE_TOKEN not in text
    assert "Somebody" not in text and "example.invalid" not in text
    assert set(raw["activities"][0]) == {*data.ACTIVITY_FIELDS, "typeKey"}
    assert [s["name"] for s in raw["shoes"]] == ["Racer"]
    assert stat.S_IMODE((cache_dir / "dashboard.json").stat().st_mode) == 0o600
    assert stat.S_IMODE(cache_dir.stat().st_mode) == 0o700
    assert data.load() == raw


# ----------------------------------------------------------------------- server


class IdleState(server.SyncState):
    def __init__(self) -> None:
        super().__init__()
        self.started = 0
        self.sign_in = FakeSignIn()

    def start(self) -> bool:
        self.started += 1
        return True


class FakeSignIn(SignIn):
    def __init__(self) -> None:
        super().__init__()
        self.calls: list[tuple[str, ...]] = []

    def start(self, email: str, password: str):
        self.calls.append((email, password))
        return "needs_code"

    def finish(self, code: str):
        self.calls.append((code,))
        return "ok"


@pytest.fixture
def running(cache_dir) -> Iterator[tuple[int, IdleState]]:
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), BaseHTTPRequestHandler)
    port = httpd.server_address[1]
    state = IdleState()
    httpd.RequestHandlerClass = server.make_handler(port, state, state.sign_in)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield port, state
    finally:
        httpd.shutdown()
        httpd.server_close()


def request(port: int, method: str, path: str, headers: dict[str, str] | None = None, body: str = ""):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    conn.request(method, path, body=body or None, headers={"Host": f"127.0.0.1:{port}", **(headers or {})})
    res = conn.getresponse()
    payload = res.read()
    conn.close()
    return res, payload


def test_server_rejects_foreign_host_headers(running):
    port, _ = running
    res, _ = request(port, "GET", "/api/status", {"Host": f"evil.example:{port}"})
    assert res.status == 421
    res, _ = request(port, "GET", "/api/status", {"Host": f"localhost:{port}"})
    assert res.status == 200


def test_server_sends_strict_security_headers(running):
    port, _ = running
    res, _ = request(port, "GET", "/api/status")
    csp = res.getheader("Content-Security-Policy") or ""
    assert "default-src 'none'" in csp and "script-src 'self'" in csp and "frame-ancestors 'none'" in csp
    assert res.getheader("X-Content-Type-Options") == "nosniff"
    assert res.getheader("Cache-Control") == "no-store"


def test_sync_requires_custom_header_and_same_origin(running):
    port, state = running
    assert request(port, "POST", "/api/sync")[0].status == 403
    origin = {"X-Garmin-Dashboard": "1", "Origin": "https://evil.example"}
    assert request(port, "POST", "/api/sync", origin)[0].status == 403
    assert state.started == 0
    res, _ = request(
        port, "POST", "/api/sync", {"X-Garmin-Dashboard": "1", "Origin": f"http://127.0.0.1:{port}"}
    )
    assert res.status == 202
    assert state.started == 1


def test_static_files_cannot_escape_the_build_folder(running):
    port, _ = running
    for path in ("/../server.py", "/assets/../../server.py", "/%2e%2e/server.py", "/data.py"):
        assert request(port, "GET", path)[0].status == 404
    assert server.static_file("/../__init__.py") is None
    assert server.static_file("/server.py") is None


def test_dashboard_api_serves_cached_metrics_without_tokens(running, cache_dir):
    port, _ = running
    res, body = request(port, "GET", "/api/dashboard")
    assert json.loads(body)["empty"] is True
    data.sync(SyncGarmin())
    res, body = request(port, "GET", "/api/dashboard")
    payload = json.loads(body)
    assert res.status == 200
    assert payload["activity_count"] == 2
    assert payload["shoes"][0]["name"] == "Racer"
    assert FAKE_TOKEN not in body.decode()


JSON_POST = {"X-Garmin-Dashboard": "1", "Content-Type": "application/json"}


def test_sign_in_has_the_same_guards_as_sync(running):
    port, state = running
    creds = json.dumps({"email": "me@example.com", "password": "pw"})
    for headers in (
        {"Content-Type": "application/json"},
        {**JSON_POST, "Origin": "https://evil.example"},
    ):
        for path in ("/api/login", "/api/login/code", "/api/login/cancel"):
            assert request(port, "POST", path, headers, creds)[0].status == 403
    assert request(port, "POST", "/api/login", {**JSON_POST, "Host": "evil.example"}, creds)[0].status == 421
    assert state.sign_in.calls == []


def test_sign_in_rejects_malformed_bodies(running):
    port, state = running
    for body in (
        "",
        "not json",
        "[]",
        "{}",
        '{"email": "a", "password": 1}',
        '{"email": "a", "password": ""}',
    ):
        assert request(port, "POST", "/api/login", JSON_POST, body)[0].status == 400
    form = {**JSON_POST, "Content-Type": "text/plain"}
    assert request(port, "POST", "/api/login", form, '{"email": "a", "password": "b"}')[0].status == 400
    big = {**JSON_POST, "Content-Length": str(server.MAX_BODY + 1)}
    assert request(port, "POST", "/api/login", big)[0].status == 400
    assert state.sign_in.calls == []


def test_sign_in_steps_and_never_echoes_the_password(running):
    port, state = running
    creds = json.dumps({"email": "me@example.com", "password": "hunter2"})
    res, body = request(port, "POST", "/api/login", JSON_POST, creds)
    assert (res.status, json.loads(body)) == (200, {"state": "needs_code"})
    assert b"hunter2" not in body
    _, body = request(port, "POST", "/api/login/code", JSON_POST, '{"code": "123456"}')
    assert json.loads(body) == {"state": "ok"}
    assert state.sign_in.calls == [("me@example.com", "hunter2"), ("123456",)]


def test_expired_session_asks_for_a_new_sign_in(monkeypatch, cache_dir):
    def rejected() -> Any:
        raise GarminConnectAuthenticationError("401")

    monkeypatch.setattr(server, "get_client", rejected)
    state = server.SyncState()
    state._run()
    assert state.status()["error"] == "not_logged_in"

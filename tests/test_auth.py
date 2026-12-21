from __future__ import annotations

import logging
import stat
from pathlib import Path
from typing import Any

import pytest
from garminconnect import (
    GarminConnectAuthenticationError,
    GarminConnectConnectionError,
    GarminConnectTooManyRequestsError,
)

from garmin_mcp import auth


@pytest.fixture(autouse=True)
def isolated_token_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(auth, "TOKEN_DIR", tmp_path / "tokens")
    auth.reset_client()
    yield
    auth.reset_client()


def test_missing_tokens_means_not_logged_in():
    with pytest.raises(auth.NotLoggedIn, match="No valid Garmin session"):
        auth.get_client()


def test_corrupt_token_file_means_not_logged_in(tmp_path):
    token_dir = tmp_path / "tokens"
    token_dir.mkdir()
    (token_dir / "garmin_tokens.json").write_text("{not json")
    with pytest.raises(auth.NotLoggedIn):
        auth.get_client()


def test_login_hint_never_asks_for_password_in_chat():
    assert "Never ask for the password in chat" in auth.LOGIN_HINT


# --------------------------------------------------------------- dashboard sign-in

PASSWORD = "correct horse"


class FakeSession:
    """Garmin's auth client after the password step."""

    def resume_login(self, _state: Any, code: str) -> tuple[None, None]:
        if code == "429429":
            raise GarminConnectTooManyRequestsError("slow down")
        if code != "123456":
            raise GarminConnectAuthenticationError(f"MFA verification failed: {code}")
        return None, None

    def dump(self, path: str) -> None:
        Path(path).mkdir()
        (Path(path) / "saved").write_text("token")


class FakeLogin:
    """garminconnect.Garmin, with an account that may want a one-time code."""

    mfa = False
    error: Exception | None = None
    last: FakeLogin

    def __init__(self, email: str, password: str, return_on_mfa: bool) -> None:
        self.password: str | None = password
        self.return_on_mfa = return_on_mfa
        self.client = FakeSession()
        FakeLogin.last = self

    def login(self) -> tuple[str | None, None]:
        assert self.return_on_mfa
        if self.error:
            raise self.error
        if self.password != PASSWORD:
            raise GarminConnectAuthenticationError(f"bad password {self.password}")
        return ("needs_mfa" if self.mfa else None), None


@pytest.fixture
def garmin(monkeypatch):
    monkeypatch.setattr(auth, "Garmin", FakeLogin)
    monkeypatch.setattr(FakeLogin, "mfa", False)
    monkeypatch.setattr(FakeLogin, "error", None)
    return FakeLogin


def test_sign_in_saves_tokens_but_not_the_password(garmin):
    assert auth.SignIn().start("me@example.com", PASSWORD) == "ok"
    assert (auth.TOKEN_DIR / "saved").exists()
    assert stat.S_IMODE(auth.TOKEN_DIR.parent.stat().st_mode) == 0o700
    assert garmin.last.password is None
    assert all(PASSWORD not in p.read_text() for p in auth.TOKEN_DIR.iterdir())


def test_sign_in_with_a_code_can_be_retried(garmin, monkeypatch):
    monkeypatch.setattr(garmin, "mfa", True)
    s = auth.SignIn()
    assert s.start("me@example.com", PASSWORD) == "needs_code"
    assert s.needs_code
    assert garmin.last.password is None  # not held while waiting for the code
    assert not auth.TOKEN_DIR.exists()
    assert s.finish("000000") == "wrong_code"
    assert s.finish("429429") == "rate_limited"
    assert s.needs_code
    assert s.finish("123456") == "ok"
    assert not s.needs_code
    assert (auth.TOKEN_DIR / "saved").exists()


def test_a_waiting_sign_in_expires_and_can_be_cancelled(garmin, monkeypatch):
    monkeypatch.setattr(garmin, "mfa", True)
    s = auth.SignIn()
    s.start("me@example.com", PASSWORD)
    s.cancel()
    assert not s.needs_code
    assert s.finish("123456") == "expired"
    s.start("me@example.com", PASSWORD)
    monkeypatch.setattr(s, "CODE_TTL_S", 0)
    assert not s.needs_code
    assert s.finish("123456") == "expired"
    assert not auth.TOKEN_DIR.exists()


@pytest.mark.parametrize(
    ("error", "state"),
    [
        (GarminConnectTooManyRequestsError("429"), "rate_limited"),
        (GarminConnectConnectionError("offline"), "unreachable"),
        (RuntimeError("surprise"), "unreachable"),
    ],
)
def test_sign_in_failures_are_named(garmin, monkeypatch, error, state):
    monkeypatch.setattr(garmin, "error", error)
    assert auth.SignIn().start("me@example.com", PASSWORD) == state


def test_sign_in_never_logs_what_was_typed(garmin, caplog):
    with caplog.at_level(logging.DEBUG):
        assert auth.SignIn().start("me@example.com", "hunter2") == "wrong_login"
    assert "GarminConnectAuthenticationError" in caplog.text
    assert "hunter2" not in caplog.text
    assert "me@example.com" not in caplog.text

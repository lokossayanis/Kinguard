"""KINGUARD_CORS_ORIGINS: JSON list or comma-separated, from the environment."""

from __future__ import annotations

import pytest

from app.core.config import Settings

WEB = "https://kinguard-web.deployxa.online"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (f'["{WEB}"]', [WEB]),
        (f'["{WEB}", "http://localhost:3000"]', [WEB, "http://localhost:3000"]),
        (WEB, [WEB]),
        (f" {WEB} , http://localhost:3000 ,", [WEB, "http://localhost:3000"]),
        ("[]", []),
        ("", []),
    ],
)
def test_origins_read_from_the_environment(monkeypatch, raw, expected):
    monkeypatch.setenv("KINGUARD_SECRET_KEY", "s" * 40)
    monkeypatch.setenv("KINGUARD_CORS_ORIGINS", raw)
    assert Settings(_env_file=None).cors_origins == expected


def test_origins_passed_as_a_list_still_work():
    assert Settings(_env_file=None, secret_key="s" * 40, cors_origins=[WEB]).cors_origins == [WEB]

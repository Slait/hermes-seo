from __future__ import annotations

import json
import os
import sys
from argparse import Namespace
from pathlib import Path
from urllib.request import Request

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from yandex_metrica import (  # noqa: E402
    MetricaError,
    NoRedirectHandler,
    _error_message,
    api_get,
    list_counters,
    load_config,
    report,
    require_token,
)


class FakeResponse:
    def __init__(self, payload: dict):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return self.payload


class FakeOpener:
    def __init__(self, payload: dict):
        self.response = FakeResponse(payload)
        self.request = None
        self.timeout = None

    def open(self, request, timeout):
        self.request = request
        self.timeout = timeout
        return self.response


def test_load_config_reads_token_without_exposing_it(tmp_path: Path) -> None:
    path = tmp_path / "yandex-metrica.json"
    path.write_text(json.dumps({"access_token": "secret-token", "default_counter_id": "123"}), encoding="utf-8")
    path.chmod(0o600)
    config = load_config(path, {})
    assert config["access_token"] == "secret-token"
    assert config["default_counter_id"] == "123"


def test_environment_token_overrides_profile_token(tmp_path: Path) -> None:
    path = tmp_path / "yandex-metrica.json"
    path.write_text(json.dumps({"access_token": "profile-token"}), encoding="utf-8")
    path.chmod(0o600)
    config = load_config(path, {"YANDEX_METRIKA_TOKEN": "environment-token"})
    assert config["access_token"] == "environment-token"


def test_open_config_permissions_are_rejected(tmp_path: Path) -> None:
    if os.name == "nt":
        pytest.skip("POSIX permission bits are not meaningful on Windows")
    path = tmp_path / "yandex-metrica.json"
    path.write_text(json.dumps({"access_token": "secret"}), encoding="utf-8")
    path.chmod(0o644)
    with pytest.raises(MetricaError, match="chmod 600"):
        load_config(path, {})


def test_require_token_fails_closed() -> None:
    with pytest.raises(MetricaError, match="metrika:read"):
        require_token({})


def test_api_get_uses_oauth_header_and_official_https_host() -> None:
    opener = FakeOpener({"ok": True})
    result = api_get("/stat/v1/data", {"ids": "123", "metrics": "ym:s:visits"}, "abc123", opener)
    assert result == {"ok": True}
    assert opener.request.full_url.startswith("https://api-metrika.yandex.net/stat/v1/data?")
    assert opener.request.get_header("Authorization") == "OAuth abc123"
    assert opener.request.get_method() == "GET"
    assert opener.timeout == 30


def test_api_get_does_not_follow_redirects() -> None:
    handler = NoRedirectHandler()
    request = Request("https://api-metrika.yandex.net/stat/v1/data")
    assert handler.redirect_request(request, None, 302, "Found", {}, "https://evil.example/") is None


def test_api_error_redacts_token() -> None:
    message = _error_message(400, b'{"message":"bad request"}', "secret-token")
    assert "secret-token" not in message
    assert "bad request" in message


def test_list_counters_returns_only_safe_fields(monkeypatch) -> None:
    monkeypatch.setattr("yandex_metrica.api_get", lambda *a, **k: {
        "rows": 1,
        "counters": [{
            "id": 123, "name": "Demo", "site2": {"site": "example.ru"},
            "status": "Active", "permission": "view", "time_zone_name": "Europe/Moscow",
            "measurement_tokens": ["must-not-leak"],
        }],
    })
    result = list_counters("token")
    assert result["counters"] == [{
        "id": 123, "name": "Demo", "site": "example.ru", "status": "Active",
        "permission": "view", "time_zone_name": "Europe/Moscow",
    }]
    assert "measurement_tokens" not in json.dumps(result)


def test_report_uses_plural_ids_and_read_only_report_fields() -> None:
    captured = {}

    def fake_api(path, params, token):
        captured.update({"path": path, "params": params, "token": token})
        return {
            "sampled": False, "sample_share": 1.0, "contains_sensitive_data": False,
            "data_lag": 60, "total_rows": 1, "total_rows_rounded": False, "sample_size": 20, "sample_space": 20, "totals": [12, 8],
            "data": [{"dimensions": [{"name": "Яндекс"}], "metrics": [12, 8]}],
        }

    import yandex_metrica
    original = yandex_metrica.api_get
    yandex_metrica.api_get = fake_api
    try:
        args = Namespace(
            counter_id="123", date1="30daysAgo", date2="yesterday",
            dimensions="ym:s:searchEngine", metrics="ym:s:visits,ym:s:users",
            limit=100, offset=1, accuracy="medium", filters="",
        )
        result = report(args, {"default_counter_id": "999"}, "token")
    finally:
        yandex_metrica.api_get = original
    assert captured["path"] == "/stat/v1/data"
    assert captured["params"]["ids"] == "123"
    assert captured["params"]["metrics"] == "ym:s:visits,ym:s:users"
    assert result["data"][0]["dimensions"][0]["name"] == "Яндекс"


def test_report_rejects_invalid_counter_id() -> None:
    args = Namespace(
        counter_id="https://example.com", date1="30daysAgo", date2="yesterday",
        dimensions="ym:s:searchEngine", metrics="ym:s:visits,ym:s:users",
        limit=100, offset=1, accuracy="medium", filters="",
    )
    with pytest.raises(MetricaError, match="numeric"):
        report(args, {}, "token")


def test_report_enforces_api_dimension_and_metric_limits() -> None:
    args = Namespace(
        counter_id="123", date1="30daysAgo", date2="yesterday",
        dimensions=",".join(["ym:s:regionCityName"] * 11),
        metrics="ym:s:visits", limit=100, offset=1, accuracy="medium", filters="",
    )
    with pytest.raises(MetricaError, match="At most 10 dimension"):
        report(args, {}, "token")

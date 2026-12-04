from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from yandex_webmaster import (  # noqa: E402
    NoRedirectHandler,
    WebmasterError,
    _error_message,
    api_get,
    api_post_readonly,
    fetch_query_analytics,
    get_user,
    list_hosts,
    load_config,
    popular_queries,
    query_analytics_page,
    site_summary,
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


class FakeSequenceOpener:
    def __init__(self, payloads: list[dict]):
        self.payloads = list(payloads)
        self.requests = []

    def open(self, request, timeout):
        self.requests.append(request)
        return FakeResponse(self.payloads.pop(0))


def test_load_config_reads_token(tmp_path: Path) -> None:
    path = tmp_path / "yandex-webmaster.json"
    path.write_text(json.dumps({"access_token": "secret-token"}), encoding="utf-8")
    path.chmod(0o600)
    assert load_config(path, {})["access_token"] == "secret-token"


def test_environment_token_overrides_profile_token(tmp_path: Path) -> None:
    path = tmp_path / "yandex-webmaster.json"
    path.write_text(json.dumps({"access_token": "profile-token"}), encoding="utf-8")
    path.chmod(0o600)
    config = load_config(path, {"YANDEX_WEBMASTER_TOKEN": "environment-token"})
    assert config["access_token"] == "environment-token"


def test_open_config_permissions_are_rejected(tmp_path: Path) -> None:
    if os.name == "nt":
        pytest.skip("POSIX permission bits are not meaningful on Windows")
    path = tmp_path / "yandex-webmaster.json"
    path.write_text(json.dumps({"access_token": "secret"}), encoding="utf-8")
    path.chmod(0o644)
    with pytest.raises(WebmasterError, match="chmod 600"):
        load_config(path, {})


def test_api_get_uses_https_oauth_and_get_only() -> None:
    opener = FakeOpener({"user_id": 42})
    result = api_get("/v4/user", {}, "token-value", opener)
    assert result == {"user_id": 42}
    assert opener.request.full_url == "https://api.webmaster.yandex.net/v4/user"
    assert opener.request.get_header("Authorization") == "OAuth token-value"
    assert opener.request.get_method() == "GET"
    assert opener.timeout == 30


def test_api_get_rejects_paths_outside_versioned_api() -> None:
    with pytest.raises(WebmasterError, match="Invalid API path"):
        api_get("https://evil.example/", {}, "token", FakeOpener({}))


def test_redirects_are_not_followed() -> None:
    from urllib.request import Request

    handler = NoRedirectHandler()
    request = Request("https://api.webmaster.yandex.net/v4/user")
    assert handler.redirect_request(request, None, 302, "Found", {}, "https://evil.example/") is None


def test_api_errors_never_echo_oauth_token() -> None:
    message = _error_message(400, b'{"error_message":"bad request token-value"}', "token-value")
    assert "token-value" not in message
    assert "bad request" in message


def test_get_user_returns_only_numeric_user_id(monkeypatch) -> None:
    monkeypatch.setattr("yandex_webmaster.api_get", lambda *args, **kwargs: {"user_id": "42", "email": "private"})
    assert get_user("token") == {"user_id": 42}


def test_hosts_response_is_allowlisted(monkeypatch) -> None:
    monkeypatch.setattr(
        "yandex_webmaster.api_get",
        lambda *args, **kwargs: {
            "hosts": [
                {
                    "host_id": "https:example.ru:443",
                    "ascii_host_url": "https://example.ru/",
                    "unicode_host_url": "https://пример.рф/",
                    "verified": True,
                    "private_field": "must-not-leak",
                    "main_mirror": {"host_id": "https:example.ru:443", "verified": True, "secret": "no"},
                }
            ]
        },
    )
    result = list_hosts(42, "token")
    serialized = json.dumps(result, ensure_ascii=False)
    assert "private_field" not in serialized
    assert '"secret"' not in serialized
    assert result["hosts"][0]["verified"] is True


def test_summary_returns_only_documented_fields(monkeypatch) -> None:
    monkeypatch.setattr(
        "yandex_webmaster.api_get",
        lambda *args, **kwargs: {
            "sqi": 100,
            "excluded_pages_count": 5,
            "searchable_pages_count": 20,
            "site_problems": {"FATAL": 0},
            "unknown": "must-not-leak",
        },
    )
    result = site_summary(42, "https:example.ru:443", "token")
    assert result["sqi"] == 100
    assert result["host_id"] == "https:example.ru:443"
    assert "unknown" not in result


def test_popular_queries_uses_documented_limits_and_allowlisted_indicators(monkeypatch) -> None:
    captured = {}

    def fake_api(path, params, token):
        captured.update({"path": path, "params": params, "token": token})
        return {
            "date_from": "2026-11-01",
            "date_to": "2026-11-07",
            "count": 1,
            "queries": [
                {
                    "query_id": "q1",
                    "query_text": "купить велосипед",
                    "indicators": {"TOTAL_SHOWS": 100, "TOTAL_CLICKS": 8, "PRIVATE": "hidden"},
                    "private_field": "hidden",
                }
            ],
        }

    monkeypatch.setattr("yandex_webmaster.api_get", fake_api)
    result = popular_queries(
        42,
        "https:example.ru:443",
        "token",
        order_by="TOTAL_SHOWS",
        device_type_indicator="MOBILE",
        date_from="2026-11-01",
        date_to="2026-11-07",
        limit=200,
    )
    assert captured["path"].endswith("/search-queries/popular")
    assert captured["params"]["limit"] == 200
    assert captured["params"]["order_by"] == "TOTAL_SHOWS"
    assert result["queries"][0]["indicators"] == {"TOTAL_SHOWS": 100, "TOTAL_CLICKS": 8}
    assert "private_field" not in json.dumps(result)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"order_by": "INVALID"},
        {"device_type_indicator": "SMART_TV"},
        {"date_from": "2026-02-30"},
        {"date_from": "2026-12-02", "date_to": "2026-12-01"},
        {"limit": 501},
        {"offset": -1},
    ],
)
def test_popular_queries_rejects_invalid_parameters(kwargs) -> None:
    defaults = {"order_by": "TOTAL_SHOWS", "device_type_indicator": "ALL", "offset": 0, "limit": 500}
    defaults.update(kwargs)
    with pytest.raises(WebmasterError):
        popular_queries(42, "https:example.ru:443", "token", **defaults)


def test_api_post_readonly_uses_allowlisted_analytics_route_and_json() -> None:
    opener = FakeOpener({"count": 0, "text_indicator_to_statistics": []})
    result = api_post_readonly(
        "/v4/user/42/hosts/https:example.ru:443/query-analytics/list",
        {"offset": 0, "limit": 20},
        "token-value",
        opener,
    )
    assert result["count"] == 0
    assert opener.request.get_method() == "POST"
    assert opener.request.full_url.endswith("/query-analytics/list")
    assert opener.request.get_header("Authorization") == "OAuth token-value"
    assert opener.request.get_header("Content-type") == "application/json; charset=UTF-8"
    assert json.loads(opener.request.data) == {"offset": 0, "limit": 20}
    assert opener.timeout == 30


def test_api_post_readonly_rejects_every_non_analytics_post_route() -> None:
    with pytest.raises(WebmasterError, match="restricted"):
        api_post_readonly("/v4/user/42/hosts/https:example.ru:443/recrawl/queue", {}, "token")


def test_query_analytics_page_filters_by_query_url_and_region_and_allowlists_fields() -> None:
    opener = FakeOpener({
        "count": 1,
        "text_indicator_to_statistics": [{
            "text_indicator": {"type": "URL", "value": "https://example.ru/bikes"},
            "popular_complementary_indicator": {"type": "QUERY", "value": "купить велосипед"},
            "statistics": [
                {"date": "2026-12-01", "field": "IMPRESSIONS", "value": 120},
                {"date": "2026-12-01", "field": "CLICKS", "value": 9},
                {"date": "2026-12-01", "field": "POSITION", "value": 4.5},
                {"date": "2026-12-01", "field": "PRIVATE", "value": 999},
            ],
            "private_field": "must-not-leak",
        }],
    })
    result = query_analytics_page(
        42,
        "https:example.ru:443",
        "token",
        text_indicator="URL",
        region_ids=[1],
        query="купить велосипед",
        url_contains="/bikes",
        opener=opener,
    )
    payload = json.loads(opener.request.data)
    assert payload["text_indicator"] == "URL"
    assert payload["search_location"] == "WEB_LOCATION"
    assert payload["region_ids"] == [1]
    assert payload["filters"]["text_filters"] == [
        {"text_indicator": "QUERY", "operation": "TEXT_MATCH", "value": "купить велосипед"},
        {"text_indicator": "URL", "operation": "TEXT_CONTAINS", "value": "/bikes"},
    ]
    assert result["date_window"] == "last_14_days"
    assert result["records"][0]["text_indicator"]["type"] == "URL"
    assert result["records"][0]["statistics"] == [
        {"date": "2026-12-01", "field": "IMPRESSIONS", "value": 120.0},
        {"date": "2026-12-01", "field": "CLICKS", "value": 9.0},
        {"date": "2026-12-01", "field": "POSITION", "value": 4.5},
    ]
    assert "private_field" not in json.dumps(result)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"text_indicator": "INVALID"},
        {"search_location": "INVALID"},
        {"region_ids": [0]},
        {"region_ids": [True]},
        {"limit": 501},
        {"offset": -1},
        {"query": ""},
    ],
)
def test_query_analytics_page_rejects_invalid_parameters(kwargs) -> None:
    with pytest.raises(WebmasterError):
        query_analytics_page(42, "https:example.ru:443", "token", **kwargs)


def test_fetch_query_analytics_paginates_and_reports_truncation() -> None:
    def record(index: int) -> dict:
        return {
            "text_indicator": {"type": "QUERY", "value": f"запрос {index}"},
            "popular_complementary_indicator": {"type": "URL", "value": "https://example.ru/"},
            "statistics": [],
        }

    opener = FakeSequenceOpener([
        {"count": 600, "text_indicator_to_statistics": [record(i) for i in range(500)]},
        {"count": 600, "text_indicator_to_statistics": [record(i) for i in range(500, 600)]},
    ])
    result = fetch_query_analytics(
        42, "https:example.ru:443", "token", max_rows=600, opener=opener
    )
    assert len(opener.requests) == 2
    assert [json.loads(req.data)["offset"] for req in opener.requests] == [0, 500]
    assert result["fetched_count"] == 600
    assert result["truncated"] is False


def test_fetch_query_analytics_marks_truncated_when_count_is_missing() -> None:
    rows = [{
        "text_indicator": {"type": "QUERY", "value": f"запрос {index}"},
        "popular_complementary_indicator": {"type": "URL", "value": "https://example.ru/"},
        "statistics": [],
    } for index in range(500)]
    opener = FakeOpener({"text_indicator_to_statistics": rows})
    result = fetch_query_analytics(
        42, "https:example.ru:443", "token", max_rows=500, opener=opener
    )
    assert result["fetched_count"] == 500
    assert result["truncated"] is True

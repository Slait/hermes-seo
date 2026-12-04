from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import yandex_webmaster_export as export  # noqa: E402
from yandex_webmaster import WebmasterError  # noqa: E402


class FakeResponse:
    def __init__(self, payload: bytes | dict):
        self.payload = payload if isinstance(payload, bytes) else json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size: int = -1):
        return self.payload if size < 0 else self.payload[:size]


class FakeSequenceOpener:
    def __init__(self, payloads: list[bytes | dict]):
        self.payloads = list(payloads)
        self.requests: list[Request] = []
        self.timeouts: list[int] = []

    def open(self, request, timeout):
        self.requests.append(request)
        self.timeouts.append(timeout)
        payload = self.payloads.pop(0)
        return FakeResponse(payload)


class FailingSequenceOpener:
    def __init__(self):
        self.requests = []

    def open(self, request, timeout):
        self.requests.append(request)
        if request.get_method() == "POST":
            raise URLError("connection reset")
        return FakeResponse({"dates": ["2026-12-01"]})


def _task_response(**overrides):
    value = {
        "task_id": "2f1c5d3b-7d9b-4c3e-8a14-9d8b924a12ef",
        "free_quota_used": 1,
        "pro_quota_used": 0,
        "total_quota_used": 1,
        "free_quota_remaining": 99,
        "pro_quota_remaining": 0,
    }
    value.update(overrides)
    return value


def test_export_submit_hardcodes_basic_tariff_and_tracks_local_quota(tmp_path: Path) -> None:
    opener = FakeSequenceOpener([
        {"dates": ["2026-12-01"]},
        _task_response(),
    ])
    ledger = tmp_path / "quota.json"
    result = export.submit_enhanced_export(
        42,
        "https:example.ru:443",
        ["2026-12-01"],
        ["/catalog/"],
        "oauth-token",
        region_ids=[11309],
        ledger_path=ledger,
        opener=opener,
        now=datetime.fromisoformat("2026-12-05T12:00:00+03:00"),
    )
    assert result["use_pro_tariff"] is False
    assert result["paid_quota_used_detected"] is False
    assert result["requested_url_day_units"] == 1
    assert [request.get_method() for request in opener.requests] == ["GET", "POST"]
    payload = json.loads(opener.requests[1].data)
    assert payload["use_pro_tariff"] == "false"
    assert payload["dates"] == ["2026-12-01"]
    assert payload["paths"] == ["/catalog/"]
    assert payload["region_ids"] == [11309]
    snapshot = export.export_quota_snapshot(
        ledger, now=datetime.fromisoformat("2026-12-05T12:00:00+03:00")
    )
    assert snapshot["submitted_by_this_installation"] == 1
    assert snapshot["last_server_reported_free_remaining"] == 99


@pytest.mark.parametrize("path", ["https://evil.example/", "//evil.example/path", "/../secret", "/a/../../b", "/a\\b", "/a#fragment"])
def test_export_paths_reject_absolute_traversal_and_fragments(path: str) -> None:
    with pytest.raises(WebmasterError):
        export._clean_export_path(path)


def test_export_request_enforces_free_payload_and_url_day_limits() -> None:
    with pytest.raises(WebmasterError, match="too large"):
        export._validate_export_request(
            ["2026-12-01", "2026-12-02"],
            [f"/p/{index}" for index in range(51)],
            [],
        )


def test_local_quota_guard_blocks_before_export_submission(tmp_path: Path) -> None:
    ledger = tmp_path / "quota.json"
    day = "2026-12-05"
    ledger.write_text(json.dumps({
        "schema_version": 1,
        "timezone": "Europe/Moscow",
        "days": {day: {
            "submitted_units": 99,
            "reserved_units": 0,
            "uncertain_units": 0,
            "server_free_quota_remaining": 99,
        }},
        "tasks": {},
    }), encoding="utf-8")
    with pytest.raises(WebmasterError, match="Local free-quota guard"):
        export._reserve_quota(ledger, 2, day)


def test_uncertain_network_submission_keeps_quota_reserved(tmp_path: Path) -> None:
    ledger = tmp_path / "quota.json"
    opener = FailingSequenceOpener()
    with pytest.raises(export.WebmasterSubmissionUncertain):
        export.submit_enhanced_export(
            42, "https:example.ru:443", ["2026-12-01"], ["/catalog/"],
            "token", ledger_path=ledger, opener=opener,
            now=datetime.fromisoformat("2026-12-05T12:00:00+03:00"),
        )
    snapshot = export.export_quota_snapshot(
        ledger, now=datetime.fromisoformat("2026-12-05T12:00:00+03:00")
    )
    assert snapshot["uncertain_submissions"] == 1
    assert snapshot["reserved"] == 0
    assert snapshot["effective_estimated_remaining"] == 99


def test_export_regions_allowlists_documented_fields(monkeypatch) -> None:
    monkeypatch.setattr(export, "api_get", lambda *args, **kwargs: {
        "regions": [
            {"id": 11309, "name": "Красноярский край", "secret": "hidden"},
            {"id": True, "name": "bad"},
            {"id": 1, "name": ""},
        ],
        "private": "hidden",
    })
    result = export.list_export_regions(42, "https:example.ru:443", "token")
    assert result["regions"] == [{"id": 11309, "name": "Красноярский край"}]
    assert "secret" not in json.dumps(result)


def test_available_dates_validates_and_deduplicates(monkeypatch) -> None:
    monkeypatch.setattr(export, "api_get", lambda *args, **kwargs: {
        "dates": ["2026-12-01", "2026-12-01", "2026-02-30", "bad", 123]
    })
    result = export.available_export_dates(42, "https:example.ru:443", "token")
    assert result["dates"] == ["2026-12-01"]


def test_export_status_keeps_signed_url_internal_and_filters_fields(monkeypatch) -> None:
    signed = "https://storage.mds.yandex.net/get-webmaster-download/task-id?sig=secret"
    monkeypatch.setattr(export, "api_get", lambda *args, **kwargs: {
        "download_status": "SUCCESS",
        "url": signed,
        "private": "hidden",
    })
    result = export.export_task_status(
        42, "https:example.ru:443", "2f1c5d3b-7d9b-4c3e-8a14-9d8b924a12ef", "token"
    )
    assert result["download_url"] == signed
    assert "private" not in json.dumps(result)


def test_export_status_rejects_unknown_status(monkeypatch) -> None:
    monkeypatch.setattr(export, "api_get", lambda *args, **kwargs: {"download_status": "UNKNOWN"})
    with pytest.raises(WebmasterError, match="unknown"):
        export.export_task_status(
            42, "https:example.ru:443", "2f1c5d3b-7d9b-4c3e-8a14-9d8b924a12ef", "token"
        )


def test_download_url_is_allowlisted_and_never_receives_oauth() -> None:
    opener = FakeSequenceOpener([b"Date,Host,URL,Query,Region,Clicks,Impressions,Ranking\n"])
    with pytest.raises(WebmasterError, match="safety check"):
        export._download_csv("https://evil.example/get-webmaster-download/abc", opener)
    payload = export._download_csv(
        "https://storage.mds.yandex.net/get-webmaster-download/abc?sig=secret", opener
    )
    assert payload.startswith(b"Date")
    assert opener.requests[0].get_method() == "GET"
    assert opener.requests[0].get_header("Authorization") is None


def test_download_rejects_non_https_and_wrong_storage_path() -> None:
    with pytest.raises(WebmasterError):
        export._download_csv("http://storage.mds.yandex.net/get-webmaster-download/id")
    with pytest.raises(WebmasterError):
        export._download_csv("https://storage.mds.yandex.net/other/id")


def test_csv_parser_normalizes_russian_headers_and_semicolon_delimiter() -> None:
    csv_data = (
        "Дата;Хост;URL;Запрос;Регион;Клики;Показы;Позиция\n"
        "2026-12-01;example.ru;https://example.ru/catalog/;купить велосипед;Красноярский край;2;20;4,5\n"
    ).encode("utf-8-sig")
    result = export.parse_enhanced_export_csv(
        csv_data,
        "https:example.ru:443",
        requested_region_ids=[11309],
    )
    assert result["summary"]["parsed_rows"] == 1
    run = result["runs"][0]
    assert run["region_id"] == 11309
    record = run["records"][0]
    assert record["text_indicator"]["value"] == "купить велосипед"
    assert record["popular_complementary_indicator"]["value"] == "https://example.ru/catalog/"
    assert record["statistics"] == [
        {"date": "2026-12-01", "field": "CLICKS", "value": 2.0},
        {"date": "2026-12-01", "field": "IMPRESSIONS", "value": 20.0},
        {"date": "2026-12-01", "field": "POSITION", "value": 4.5},
    ]


def test_csv_parser_resolves_multiple_regions_from_yandex_directory() -> None:
    csv_data = (
        "Дата,Хост,URL,Запрос,Регион,Клики,Показы,Позиция\n"
        "2026-12-01,example.ru,https://example.ru/a,запрос А,Красноярский край,1,10,5\n"
        "2026-12-01,example.ru,https://example.ru/b,запрос Б,Москва и Московская область,2,20,3\n"
    ).encode("utf-8")
    result = export.parse_enhanced_export_csv(
        csv_data,
        "https:example.ru:443",
        requested_region_ids=[11309, 1],
        regions=[
            {"id": 11309, "name": "Красноярский край"},
            {"id": 1, "name": "Москва и Московская область"},
        ],
    )
    assert {run["region_id"] for run in result["runs"]} == {1, 11309}


def test_csv_parser_rejects_unmapped_region_and_cross_host_urls() -> None:
    unknown_region = (
        "Дата;URL;Запрос;Регион\n"
        "2026-12-01;https://example.ru/a;query;Неизвестный регион\n"
    ).encode("utf-8")
    with pytest.raises(WebmasterError, match="Cannot map CSV region"):
        export.parse_enhanced_export_csv(unknown_region, "https:example.ru:443")
    cross_host = (
        "Дата;URL;Запрос;Регион\n"
        "2026-12-01;https://evil.example/a;query;Красноярский край\n"
    ).encode("utf-8")
    with pytest.raises(WebmasterError, match="outside the selected"):
        export.parse_enhanced_export_csv(
            cross_host, "https:example.ru:443", requested_region_ids=[11309]
        )


def test_csv_parser_rejects_non_finite_and_negative_metrics() -> None:
    for metric in ("-1", "nan", "inf"):
        csv_data = (
            "Дата;URL;Запрос;Регион;Показы\n"
            f"2026-12-01;https://example.ru/a;query;Красноярский край;{metric}\n"
        ).encode("utf-8")
        with pytest.raises(WebmasterError):
            export.parse_enhanced_export_csv(
                csv_data, "https:example.ru:443", requested_region_ids=[11309]
            )


def test_export_quota_uses_moscow_calendar_day_without_external_tzdata() -> None:
    instant = datetime.fromisoformat("2026-12-04T21:30:00+00:00")
    assert export.MOSCOW_TZ.utcoffset(instant) == timedelta(hours=3)
    assert export._moscow_day(instant) == "2026-12-05"


def test_export_cli_has_no_pro_tariff_option() -> None:
    parser = export.build_parser()
    args = parser.parse_args([
        "export-submit", "--host-id", "https:example.ru:443",
        "--path", "/a", "--date", "2026-12-01",
    ])
    assert args.command == "export-submit"
    assert not hasattr(args, "use_pro_tariff")


def test_csv_parser_ignores_extra_columns_without_losing_required_fields() -> None:
    csv_data = (
        "Дата;Хост;URL;Запрос;Регион;Клики;Показы;Позиция;Дополнительное поле\n"
        "2026-12-01;example.ru;https://example.ru/a;запрос;Красноярский край;1;10;5;ignored\n"
    ).encode("utf-8")
    result = export.parse_enhanced_export_csv(
        csv_data, "https:example.ru:443", requested_region_ids=[11309]
    )
    assert result["summary"]["parsed_rows"] == 1


def test_csv_parser_does_not_merge_rows_with_unknown_region() -> None:
    csv_data = (
        "Дата;URL;Запрос;Регион\n"
        "2026-12-01;https://example.ru/a;query;\n"
    ).encode("utf-8")
    with pytest.raises(WebmasterError, match="no region label"):
        export.parse_enhanced_export_csv(csv_data, "https:example.ru:443")


def test_csv_parser_records_observed_date_window() -> None:
    csv_data = (
        "Дата;URL;Запрос;Регион\n"
        "2026-12-01;https://example.ru/a;query one;Красноярский край\n"
        "2026-12-03;https://example.ru/b;query two;Красноярский край\n"
    ).encode("utf-8")
    result = export.parse_enhanced_export_csv(
        csv_data, "https:example.ru:443", requested_region_ids=[11309]
    )
    assert result["date_window"] == {
        "from": "2026-12-01",
        "to": "2026-12-03",
        "dates": ["2026-12-01", "2026-12-03"],
    }


def test_export_download_rejects_invalid_region_ids_before_network(monkeypatch, tmp_path: Path) -> None:
    def fail_status(*args, **kwargs):
        raise AssertionError("network must not be called")

    monkeypatch.setattr(export, "export_task_status", fail_status)
    with pytest.raises(WebmasterError, match="positive integer"):
        export.download_enhanced_export(
            42,
            "https:example.ru:443",
            "2f1c5d3b-7d9b-4c3e-8a14-9d8b924a12ef",
            "token",
            tmp_path / "out.json",
            region_ids=[0],
            ledger_path=tmp_path / "quota.json",
        )


def test_export_quota_is_local_and_does_not_load_oauth(monkeypatch, tmp_path: Path, capsys) -> None:
    ledger = tmp_path / "quota.json"
    monkeypatch.setattr(export, "_quota_ledger_path", lambda: ledger)
    monkeypatch.setattr(export, "load_config", lambda: pytest.fail("export-quota must not load OAuth config"))
    assert export.main(["export-quota"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["daily_free_limit"] == 100
    assert result["submitted_by_this_installation"] == 0

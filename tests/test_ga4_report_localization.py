"""Human-readable GA4 CLI reports must be Russian; JSON keys stay stable."""
import sys
from pathlib import Path

import pytest

pytest.importorskip("google.analytics.data_v1beta")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import ga4_report  # noqa: E402


def test_ga4_client_error_is_russian(monkeypatch):
    monkeypatch.setattr(ga4_report, "_build_ga4_client", lambda: None)

    result = ga4_report.device_breakdown("123456789")

    assert result["error"] == "Не удалось создать клиент GA4."
    assert "Could not build" not in result["error"]


def test_device_report_is_russian_without_changing_machine_payload(monkeypatch, capsys):
    monkeypatch.setattr(
        sys,
        "argv",
        ["ga4_report.py", "--property", "123456789", "--report", "device"],
    )
    monkeypatch.setattr(
        ga4_report,
        "device_breakdown",
        lambda *_args: {
            "date_range": {"start": "2026-11-01", "end": "2026-11-28"},
            "devices": [{
                "category": "mobile",
                "sessions": 3,
                "users": 2,
                "bounce_rate": 45.0,
                "engagement_rate": 55.0,
            }],
            "error": None,
        },
    )

    ga4_report.main()
    output = capsys.readouterr().out

    assert "Органический трафик по устройствам" in output
    assert "Ресурс GA4" in output
    assert "Период: с 2026-11-01 по 2026-11-28" in output
    assert "Мобильное устройство" in output
    assert "сеансы — 3" in output
    assert "пользователи — 2" in output
    assert "Отказы: 45.0%" in output
    assert "Вовлечённость: 55.0%" in output
    assert "sessions" not in output
    assert "users" not in output
    assert "Bounce" not in output

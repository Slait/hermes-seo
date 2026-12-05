"""SEO drift reports must use Russian labels and localized rule explanations."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from drift_report import generate_html  # noqa: E402


def test_drift_report_localizes_status_labels_and_rule_messages():
    report = generate_html({
        "url": "https://example.com/",
        "baseline_timestamp": "2026-12-01T10:00:00Z",
        "comparison_timestamp": "2026-12-05T10:00:00Z",
        "summary": {"critical": 1, "warning": 1, "info": 0, "triggered": 1},
        "triggered_findings": [{
            "severity": "CRITICAL",
            "rule": "title_removed",
            "message": "Title tag has been removed. Google will auto-generate one, often poorly.",
            "old_value": "Example title",
            "new_value": None,
        }],
        "untriggered_findings": [{
            "severity": "WARNING",
            "rule": "h1_changed",
            "message": "H1 text is similar enough (similarity: 92%).",
            "old_value": "Example heading",
            "new_value": "Example heading updated",
        }],
    })

    assert '<html lang="ru">' in report
    assert "Отчёт об изменениях SEO" in report
    assert "ОБНАРУЖЕН ДРЕЙФ SEO" in report
    assert "Критические" in report
    assert "Предупреждения" in report
    assert "До:" in report and "После:" in report
    assert "Тег title удалён." in report
    assert "WARNING" not in report
    assert "CRITICAL" not in report
    assert "Before:" not in report and "After:" not in report

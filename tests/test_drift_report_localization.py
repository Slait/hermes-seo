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
        "summary": {"critical": 4, "warning": 3, "info": 1, "triggered": 8},
        "triggered_findings": [
            {
                "severity": "CRITICAL",
                "rule": "title_removed",
                "message": "Title tag has been removed. Google will auto-generate one, often poorly.",
                "old_value": "Example title",
                "new_value": None,
            },
            {
                "severity": "CRITICAL",
                "rule": "noindex_added",
                "message": "A 'noindex' directive has been added. The page will be dropped from search results within days.",
                "old_value": "index,follow",
                "new_value": "noindex,follow",
            },
            {
                "severity": "CRITICAL",
                "rule": "canonical_removed",
                "message": "Canonical tag has been removed. Google will guess the canonical, often incorrectly.",
                "old_value": "https://example.com/",
                "new_value": None,
            },
            {
                "severity": "CRITICAL",
                "rule": "h1_removed",
                "message": "H1 heading has been removed. Primary topic signal for search engines is gone.",
                "old_value": "Example heading",
                "new_value": None,
            },
            {
                "severity": "WARNING",
                "rule": "schema_removed",
                "message": "All JSON-LD structured data has been removed. Validate schema types individually before assuming rich-result impact.",
                "old_value": "2 schema block(s)",
                "new_value": "0 schema blocks",
            },
            {
                "severity": "WARNING",
                "rule": "og_tags_removed",
                "message": "All Open Graph tags have been removed. Social sharing will show generic previews.",
                "old_value": ["og:title"],
                "new_value": [],
            },
            {
                "severity": "WARNING",
                "rule": "schema_modified",
                "message": "Schema/JSON-LD content has been modified. Validate with /seo schema.",
                "old_value": "abc123",
                "new_value": "def456",
            },
            {
                "severity": "INFO",
                "rule": "content_hash_changed",
                "message": "Page content has changed (HTML body hash differs from baseline).",
                "old_value": "abc",
                "new_value": "def",
            },
        ],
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
    assert "Добавлена директива 'noindex'." in report
    assert "Заголовок H1 удалён." in report
    assert "Вся структурированная разметка JSON-LD удалена." in report
    assert "Все теги Open Graph удалены." in report
    assert "Содержимое Schema/JSON-LD изменено." in report
    assert "Содержимое страницы изменилось:" in report
    assert "Удаление тега title" in report
    assert "Добавление директивы noindex" in report
    assert "title_removed" not in report
    assert "noindex_added" not in report
    assert "WARNING" not in report
    assert "CRITICAL" not in report
    assert "Before:" not in report and "After:" not in report

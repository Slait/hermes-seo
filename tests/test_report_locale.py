"""Tests for Russian localization of human-facing SEO report artifacts."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from report_locale import format_report_date, translate_report_html, translate_text, translate_workbook  # noqa: E402


def test_translate_text_localizes_report_labels_without_corrupting_product_names():
    assert translate_text("Executive Summary") == "Краткое резюме"
    assert translate_text("PageSpeed Insights") == "PageSpeed Insights"
    assert translate_text("Noindex") == "Noindex"
    assert translate_text("Typewriter and Information Architecture") == "Typewriter and Information Architecture"
    assert translate_text("The Example Page") == "The Example Page"
    assert translate_text("High") == "Высокий"
    assert translate_text("Page 1 of 2") == "Страница 1 из 2"
    assert translate_text("High-impact") == "High-impact"
    assert translate_text("Fix 1 Accessibility Issue(s)") == "Устранить 1 проблему доступности"
    assert translate_text("Address 3 Accessibility Issue(s)") == "Устраните 3 проблемы доступности"
    assert translate_text("Resolve 3 Non-Indexed URL(s)") == "Устранить проблемы с 3 неиндексируемыми URL"
    assert translate_text("Optimize 3 Quick-Win Queries") == "Оптимизировать 3 перспективных запроса"
    assert translate_text("Implement 3 performance optimization(s)") == "Внедрить 3 улучшения производительности"


def test_translate_report_html_localizes_visible_text_and_accessible_labels():
    document = """<!doctype html>
<html lang="en">
<head><title>SEO Audit Report</title>
<script>const label = "Quick Wins";</script>
<style>.quick-wins { color: red; }</style></head>
<body>
<h1>Executive Summary</h1>
<button aria-label="Mark resolved">Mark resolved</button>
<p>PageSpeed Insights</p>
<p><strong>Effort:</strong> High (2-4 hrs)</p>
<blockquote>High-impact content, no source changes. Effort: High</blockquote>
</body></html>"""

    localized = translate_report_html(document)

    assert '<html lang="ru">' in localized
    assert "<title>Отчёт SEO-аудита</title>" in localized
    assert "<h1>Краткое резюме</h1>" in localized
    assert 'aria-label="Отметить как исправленное"' in localized
    assert "<button aria-label=\"Отметить как исправленное\">Отметить как исправленное</button>" in localized
    assert "PageSpeed Insights" in localized
    assert "<strong>Трудоёмкость:</strong> Высокая (2–4 ч)" in localized
    assert "<blockquote>High-impact content, no source changes. Effort: High</blockquote>" in localized
    assert 'const label = "Quick Wins";' in localized
    assert ".quick-wins { color: red; }" in localized


def test_english_locale_is_an_explicit_noop():
    document = '<html lang="en"><body><h1>Executive Summary</h1></body></html>'
    assert translate_text("Executive Summary", language="en") == "Executive Summary"
    assert translate_report_html(document, language="en") == document


def test_translate_workbook_localizes_sheet_names_and_text_but_preserves_formulas():
    from openpyxl import Workbook

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Summary"
    sheet["A1"] = "SEO Audit Report"
    sheet["A2"] = "Critical"
    sheet["A3"] = "=1+1"
    sheet["A4"] = "largest_contentful_paint"
    plan = workbook.create_sheet("Action Plan")
    plan.append(["Task", "Effort"])
    plan.append(["Improve page", "High (2-4 hrs)"])

    translate_workbook(workbook)

    assert sheet.title == "Сводка"
    assert sheet["A1"].value == "Отчёт SEO-аудита"
    assert sheet["A2"].value == "Критический"
    assert sheet["A3"].value == "=1+1"
    assert sheet["A4"].value == "largest_contentful_paint"
    assert plan.title == "План действий"
    assert plan["B2"].value == "Высокая (2–4 ч)"


def test_full_audit_section_headings_are_russian():
    document = (
        "<html lang=\"en\"><body>"
        "<h3>Scope, Sources &amp; Data Limitations</h3>"
        "<h4>Verified Profiles &amp; Directories</h4>"
        "<h2>Visual Proof &amp; Above-the-Fold Captures</h2>"
        "<th>Data Source</th><th>Status / Coverage</th>"
        "</body></html>"
    )
    localized = translate_report_html(document)

    assert "Объём проверки, источники и ограничения данных" in localized
    assert "Проверенные профили и каталоги" in localized
    assert "Визуальные материалы и скриншоты первого экрана" in localized
    assert "Источник данных" in localized
    assert "Статус / покрытие" in localized


def test_skip_validation_banner_is_localized():
    banner = (
        "<div><strong>Warning:</strong> Validation skipped (--skip-validation); "
        "metrics and fix-kit files were not verified by validate_audit_data.py.</div>"
    )
    localized = translate_report_html(banner)

    assert "Предупреждение:" in localized
    assert "Проверка пропущена (--skip-validation)" in localized
    assert "metrics and fix-kit files" not in localized


def test_report_date_uses_russian_month_names_by_default():
    from datetime import datetime

    assert format_report_date(datetime(2026, 5, 14)) == "14 мая 2026 г."
    assert format_report_date("2026-12-05") == "5 декабря 2026 г."
    assert format_report_date("May 14, 2026") == "14 мая 2026 г."
    assert format_report_date("2026-05-14", language="en") == "May 14, 2026"

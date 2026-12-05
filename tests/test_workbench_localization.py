"""Interactive HTML workbench status messages must follow the report language."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import google_report  # noqa: E402
from report_locale import translate_report_html  # noqa: E402


def test_workbench_script_uses_russian_messages_by_default_and_can_opt_into_english():
    russian = google_report._build_workbench_script()
    english = google_report._build_workbench_script("en")

    assert "Скопировано в буфер обмена." in russian
    assert "Копирование недоступно в этом браузере." in russian
    assert "Скопировать фрагмент" in russian
    assert "исправлений отмечено" in russian
    assert "Включена " in russian
    assert "severityLabels" in russian and "Критический" in russian
    assert "Copied to clipboard." not in russian

    assert "Copied to clipboard." in english
    assert "Copy unavailable in this browser." in english


def test_workbench_toolbar_labels_are_russian():
    toolbar = translate_report_html(google_report._build_workbench_toolbar())

    assert "Все" in toolbar
    assert "Фильтр проблем по критичности" in toolbar
    assert "Фильтр по категории" in toolbar
    assert "Поиск проблем..." in toolbar
    assert "Copy Remaining as Markdown" not in toolbar
    assert "Печать / сохранить PDF" in toolbar

"""Regression checks for the Russian-language Hermes SEO report contract."""
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_full_audit_requires_russian_for_all_persisted_artifacts():
    audit_skill = (ROOT / "hermes/skills/seo-audit/SKILL.md").read_text(encoding="utf-8")
    orchestrator = (ROOT / "hermes/skills/seo/SKILL.md").read_text(encoding="utf-8")

    assert "все сохраняемые результаты должны быть написаны на русском языке" in audit_skill
    assert "output_language=Russian" in audit_skill
    assert "весь пользовательский результат должен быть на русском языке" in orchestrator
    assert "output_language=Russian" in orchestrator
    assert "--language ru" in audit_skill
    assert "--language ru" in orchestrator


def test_google_report_templates_are_russian():
    template_dir = ROOT / "skills/seo-google/assets/templates"

    assert "# Аудит Core Web Vitals" in (template_dir / "cwv-audit-report.md").read_text(encoding="utf-8")
    assert "# Отчёт о результатах Google Search Console" in (
        template_dir / "gsc-performance-report.md"
    ).read_text(encoding="utf-8")
    assert "# Отчёт о статусе индексации URL" in (
        template_dir / "indexation-status-report.md"
    ).read_text(encoding="utf-8")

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


def test_every_hermes_skill_and_specialist_agent_requires_russian_artifacts():
    skill_files = sorted((ROOT / "hermes/skills").glob("*/SKILL.md"))
    agent_files = sorted((ROOT / "hermes/agents").glob("*.md"))

    assert len(skill_files) == 36
    assert len(agent_files) == 21
    for path in skill_files:
        content = path.read_text(encoding="utf-8")
        assert any(
            phrase in content
            for phrase in (
                "All saved files and report artifacts",
                "все сохраняемые результаты должны быть написаны на русском языке",
                "весь пользовательский результат должен быть на русском языке",
                "Все человекочитаемые отчёты",
                "Human-readable CLI output",
                "The saved HTML drift report",
                "По умолчанию весь пользовательский результат должен быть на русском языке",
            )
        ), f"Missing Russian artifact-language rule in {path}"

    for path in agent_files:
        content = path.read_text(encoding="utf-8")
        assert (
            "All persisted findings and generated artifacts" in content
            or "Все сохраняемые результаты" in content
        ), f"Missing Russian findings-language rule in {path}"

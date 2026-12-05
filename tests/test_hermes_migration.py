from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPTS = REPO / "scripts"
sys.path.insert(0, str(SCRIPTS))

import profile_paths  # noqa: E402
import runtime  # noqa: E402


def test_hermes_tree_has_all_skills_and_role_prompts() -> None:
    skills = [p for p in (REPO / "hermes" / "skills").iterdir() if (p / "SKILL.md").is_file()]
    agents = list((REPO / "hermes" / "agents").glob("seo-*.md"))
    assert len(skills) == 36
    assert len(agents) == 21
    assert (REPO / "hermes" / "skills" / "seo-yandex" / "SKILL.md").is_file()
    assert (REPO / "hermes" / "agents" / "seo-yandex.md").is_file()
    assert (SCRIPTS / "russian_semantics.py").is_file()


def test_skills_tap_groupings_cover_every_hermes_skill_once() -> None:
    manifest = json.loads((REPO / "skills.sh.json").read_text(encoding="utf-8"))
    assert manifest["paths"] == ["./hermes/skills"]
    grouped = [slug for group in manifest["groupings"] for slug in group["skills"]]
    expected = {path.parent.name for path in (REPO / "hermes" / "skills").glob("*/SKILL.md")}
    assert len(grouped) == len(set(grouped))
    assert set(grouped) == expected


def test_original_claude_sources_remain_unchanged_and_complete() -> None:
    skills = [p for p in (REPO / "skills").iterdir() if (p / "SKILL.md").is_file()]
    agents = list((REPO / "agents").glob("seo-*.md"))
    assert len(skills) == 29
    assert len(agents) == 20
    assert "user-invocable: true" in (REPO / "skills" / "seo" / "SKILL.md").read_text(encoding="utf-8")
    assert "model: sonnet" in (REPO / "agents" / "seo-technical.md").read_text(encoding="utf-8")


def test_hermes_skill_frontmatter_is_clean_and_versioned() -> None:
    for path in (REPO / "hermes" / "skills").glob("*/SKILL.md"):
        text = path.read_text(encoding="utf-8")
        frontmatter = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
        assert frontmatter, path
        block = frontmatter.group(1)
        assert re.search(r"^name:\s*[a-z0-9-]+$", block, re.MULTILINE), path
        assert re.search(r"^description:\s*.+$", block, re.MULTILINE), path
        assert re.search(r'^  version:\s*"[^"]+"$', block, re.MULTILINE), path
        assert not re.search(r"^(?:model|maxTurns|tools|user-invocable|argument-hint):", block, re.MULTILINE), path
        assert "CLAUDE_PLUGIN_ROOT" not in text, path


def test_hermes_agent_prompts_are_native_role_templates() -> None:
    agents = list((REPO / "hermes" / "agents").glob("seo-*.md"))
    assert len(agents) == 21
    for path in agents:
        text = path.read_text(encoding="utf-8")
        assert "delegate_task" in text, path
        assert "CLAUDE_PLUGIN_ROOT" not in text, path
        frontmatter = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
        assert frontmatter, path
        assert not re.search(r"^(?:model|maxTurns|tools):", frontmatter.group(1), re.MULTILINE), path


def test_hermes_runtime_environment_overrides_legacy_paths(tmp_path: Path, monkeypatch) -> None:
    data = tmp_path / "runtime-data"
    monkeypatch.setenv("HERMES_SEO_DATA_DIR", str(data))
    monkeypatch.setenv("CLAUDE_SEO_DATA_DIR", str(tmp_path / "legacy-data"))
    resolved, mode = runtime._data_dir(REPO)
    assert resolved == data.resolve()
    assert mode == "hermes"


def test_hermes_profile_variable_takes_precedence(tmp_path: Path, monkeypatch) -> None:
    hermes_profile = tmp_path / "hermes-profile"
    legacy_profile = tmp_path / "claude-profile"
    monkeypatch.setenv("HERMES_SEO_PROFILE_DIR", str(hermes_profile))
    monkeypatch.setenv("CLAUDE_SEO_PROFILE_DIR", str(legacy_profile))
    assert profile_paths.profile_dir() == hermes_profile.resolve()


def test_hermes_profile_rejects_relative_paths(monkeypatch) -> None:
    monkeypatch.setenv("HERMES_SEO_PROFILE_DIR", "profiles/relative")
    with pytest.raises(ValueError, match="HERMES_SEO_PROFILE_DIR"):
        profile_paths.profile_dir()


def test_hermes_profile_default_is_separate_from_claude(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.delenv("HERMES_SEO_PROFILE_DIR", raising=False)
    monkeypatch.delenv("CLAUDE_SEO_PROFILE_DIR", raising=False)
    monkeypatch.setenv("HERMES_SEO_MODE", "1")
    assert profile_paths.profile_dir() == (tmp_path / ".config" / "hermes-seo-russia")


def test_runtime_allowlist_contains_yandex_scripts() -> None:
    assert "yandex_metrica.py" in runtime.ALLOWED_CORE_SCRIPTS
    assert "yandex_webmaster.py" in runtime.ALLOWED_CORE_SCRIPTS
    assert "yandex_webmaster_export.py" in runtime.ALLOWED_CORE_SCRIPTS
    assert "russian_semantics.py" in runtime.ALLOWED_CORE_SCRIPTS


def test_hermes_installers_and_launchers_exist() -> None:
    for rel in (
        "skills.sh.json",
        "install-hermes.sh",
        "install-hermes.ps1",
        "scripts/hermes-seo",
        "scripts/yandex_webmaster_export.py",
        "scripts/hermes-seo.ps1",
        "docs/HERMES-SEO-RUSSIA.md",
    ):
        assert (REPO / rel).is_file(), rel


def test_installers_refresh_remote_tracking_branch_and_backup_outside_skill_scan() -> None:
    bash = (REPO / "install-hermes.sh").read_text(encoding="utf-8")
    powershell = (REPO / "install-hermes.ps1").read_text(encoding="utf-8")
    assert "refs/remotes/origin/${REF}" in bash
    assert "refs/remotes/origin/$Ref" in powershell
    assert "seo-russia-skills-backup-" in bash
    assert "seo-russia-skills-backup-" in powershell
    assert "skills/seo-russia.backup-" not in bash
    assert 'Join-Path $HermesHome "skills/seo-russia.backup-' not in powershell


def test_russian_semantics_is_wired_into_hermes_skills_and_agents() -> None:
    for rel in (
        "hermes/skills/seo-cluster/SKILL.md",
        "hermes/skills/seo-content/SKILL.md",
        "hermes/skills/seo-yandex/SKILL.md",
        "hermes/agents/seo-cluster.md",
        "hermes/agents/seo-content.md",
        "hermes/agents/seo-yandex.md",
    ):
        assert "russian_semantics.py" in (REPO / rel).read_text(encoding="utf-8")


def test_yandex_skill_defaults_to_public_site_and_local_data_without_credentials() -> None:
    skill = (REPO / "hermes/skills/seo-yandex/SKILL.md").read_text(encoding="utf-8")
    for expected in (
        "без токенов, OAuth, API-ключей и платных сервисов",
        "Не предлагай пользователю регистрировать OAuth-приложение",
        "продолжай аудит по публичному сайту и локальным данным",
        "Не запускай API-команды и не создавай задачи расширенной выгрузки",
        "russian_semantics.py",
        "seo_page_mapping.py",
        "Не выдумывай показы, клики, позиции, визиты",
    ):
        assert expected in skill


def test_yandex_skill_documents_actual_install_layout_and_automatic_path_fix() -> None:
    skill = (REPO / "hermes/skills/seo-yandex/SKILL.md").read_text(encoding="utf-8")
    for expected in (
        ".hermes/skills/seo-russia/scripts/hermes-seo",
        "Hermes launcher автоматически преобразует MSYS-пути",
        "Ручной экспорт `HERMES_SEO_PROFILE_DIR` не требуется",
        "Установщик автоматически подготавливает изолированный Python runtime",
        "git rev-parse HEAD` неприменим",
    ):
        assert expected in skill


def test_hermes_installers_bootstrap_the_isolated_runtime_without_browser() -> None:
    bash = (REPO / "install-hermes.sh").read_text(encoding="utf-8")
    powershell = (REPO / "install-hermes.ps1").read_text(encoding="utf-8")
    assert 'scripts/hermes-seo" setup --skip-browser' in bash
    assert 'scripts/hermes-seo.ps1") setup --skip-browser' in powershell
    assert "Runtime setup failed" in bash
    assert "Runtime setup failed" in powershell


def test_hermes_launchers_are_native_and_do_not_use_claude_environment() -> None:
    bash = (REPO / "scripts/hermes-seo").read_text(encoding="utf-8")
    powershell = (REPO / "scripts/hermes-seo.ps1").read_text(encoding="utf-8")
    assert "cygpath -am" in bash
    assert "pwd -W" in bash
    assert "HERMES_SEO_ROOT" in bash
    assert "HERMES_SEO_PROFILE_DIR" in bash
    assert "HERMES_SEO_PYTHON" in bash
    assert "claude-seo" not in bash
    assert "CLAUDE_SEO_" not in bash
    assert "CLAUDE_PLUGIN_" not in bash
    assert "$env:HERMES_SEO_ROOT" in powershell
    assert "$env:HERMES_SEO_DATA_DIR" in powershell
    assert "$env:HERMES_SEO_PROFILE_DIR" in powershell
    assert "$env:HERMES_SEO_PYTHON" in powershell
    assert "Resolve-HermesPath" in powershell
    assert "CLAUDE_SEO_" not in powershell
    assert "CLAUDE_PLUGIN_" not in powershell


def test_legacy_claude_launcher_keeps_its_original_environment_contract() -> None:
    launcher = (REPO / "scripts/claude-seo").read_text(encoding="utf-8")
    assert 'if [[ -n "${CLAUDE_SEO_PYTHON:-}" ]]' in launcher
    assert "HERMES_SEO_PYTHON" not in launcher

def test_cluster_skill_has_no_claude_blog_or_slash_command_dependency() -> None:
    skill = (REPO / "hermes/skills/seo-cluster/SKILL.md").read_text(encoding="utf-8")
    assert "claude-blog" not in skill
    assert "~/.claude/" not in skill
    assert "blog-write" not in skill
    assert "Create briefs or draft requested pages directly" in skill
    assert "paid endpoint" in skill


def test_yandex_skill_defaults_to_token_free_offline_workflow() -> None:
    skill = (REPO / "hermes/skills/seo-yandex/SKILL.md").read_text(encoding="utf-8")
    assert "без токенов, OAuth, API-ключей и платных сервисов" in skill
    assert "Не предлагай пользователю регистрировать OAuth-приложение" in skill
    assert "продолжай аудит по публичному сайту и локальным данным" in skill
    assert "Не запускай API-команды и не создавай задачи расширенной выгрузки" in skill
    assert "russian_semantics.py" in skill
    assert "seo_page_mapping.py" in skill


def test_russian_content_skill_covers_commercial_and_regional_quality() -> None:
    skill = (REPO / "hermes/skills/seo-content/SKILL.md").read_text(encoding="utf-8")
    assert "Русский коммерческий контент и региональная релевантность" in skill
    assert "условия оплаты, доставки, возврата" in skill
    assert "Не называй" in skill


def test_yandex_agent_never_requests_credentials_or_starts_export_tasks() -> None:
    agent = (REPO / "hermes/agents/seo-yandex.md").read_text(encoding="utf-8")
    assert "Не запрашивай и не выводи OAuth-токены, API-ключи" in agent
    assert "Не создавать API-задачи, не расходовать квоту и не инициировать OAuth" in agent

def test_all_hermes_skills_and_agents_are_free_of_legacy_cli_and_env_contracts() -> None:
    skill_files = sorted((REPO / "hermes/skills").glob("*/SKILL.md"))
    agent_files = sorted((REPO / "hermes/agents").glob("seo-*.md"))
    assert len(skill_files) == 36
    assert len(agent_files) >= 20
    for path in [*skill_files, *agent_files]:
        text = path.read_text(encoding="utf-8")
        assert "claude-blog" not in text, path
        assert "CLAUDE_PLUGIN_ROOT" not in text, path
        assert "CLAUDE_SEO_" not in text, path
        assert "/seo " not in text, path


def test_hermes_launcher_normalizes_explicit_msys_profile_and_data_paths() -> None:
    launcher = (REPO / "scripts/hermes-seo").read_text(encoding="utf-8")
    assert "to_native_path" in launcher
    assert "HERMES_SEO_DATA_DIR" in launcher
    assert "HERMES_SEO_PROFILE_DIR" in launcher
    assert "CLAUDE_SEO_PROFILE_DIR" not in launcher

def test_unix_hermes_entrypoints_keep_executable_bits() -> None:
    if os.name == "nt":
        return
    for rel in ("scripts/hermes-seo", "scripts/claude-seo", "install-hermes.sh"):
        mode = (REPO / rel).stat().st_mode
        assert mode & 0o111, rel

def test_hermes_mode_ignores_legacy_claude_data_environment(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("HERMES_SEO_MODE", "1")
    monkeypatch.delenv("HERMES_SEO_DATA_DIR", raising=False)
    legacy = tmp_path / "legacy-claude-data"
    monkeypatch.setenv("CLAUDE_SEO_DATA_DIR", str(legacy))
    monkeypatch.setenv("CLAUDE_PLUGIN_DATA", str(legacy))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
    monkeypatch.setattr(runtime.sys, "platform", "linux")
    resolved, mode = runtime._data_dir(REPO)
    assert resolved == (tmp_path / "xdg" / "hermes-seo-russia").resolve()
    assert mode == "hermes-fallback"


def test_hermes_python_error_does_not_mention_legacy_override(monkeypatch) -> None:
    monkeypatch.setenv("HERMES_SEO_MODE", "1")
    message = runtime._python_range_message()
    assert "HERMES_SEO_PYTHON" in message
    assert "CLAUDE_SEO_PYTHON" not in message
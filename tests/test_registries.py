from pathlib import Path

import pytest

from mybot.registries import PromptRegistry, SkillRegistry


def test_prompt_registry_falls_back_to_legacy_route_prompt(tmp_path: Path) -> None:
    prompts_dir = tmp_path / "prompts"
    skills_dir = tmp_path / "skills"
    prompts_dir.mkdir(parents=True, exist_ok=True)
    skills_dir.mkdir(parents=True, exist_ok=True)
    (skills_dir / "chat.md").write_text("这是旧版 chat prompt。", encoding="utf-8")

    registry = PromptRegistry(prompts_dir=prompts_dir, legacy_skills_dir=skills_dir)
    prompt = registry.build_prompt("全局 system", route="chat", task_type="chat")

    assert "全局 system" in prompt
    assert "这是旧版 chat prompt。" in prompt


def test_skill_registry_blocks_high_risk_skill(tmp_path: Path) -> None:
    custom_dir = tmp_path / "skills" / "custom"
    downloaded_dir = tmp_path / "skills" / "downloaded"
    custom_dir.mkdir(parents=True, exist_ok=True)
    downloaded_dir.mkdir(parents=True, exist_ok=True)

    (custom_dir / "safe.md").write_text(
        "---\nname: safe\nroutes: chat\ntasks: chat\nrisk: low\ntriggers: 天气\n---\n安全技能",
        encoding="utf-8",
    )
    (custom_dir / "danger.md").write_text(
        "---\nname: danger\nroutes: chat\ntasks: chat\nrisk: high\ntriggers: 天气\ncapabilities: exec\n---\n危险技能",
        encoding="utf-8",
    )

    registry = SkillRegistry(custom_skills_dir=custom_dir, downloaded_skills_dir=downloaded_dir)
    skills = registry.resolve(route="chat", task_type="chat", user_input="今天天气如何")

    assert len(skills) == 1
    assert skills[0].name == "safe"


def test_downloaded_skill_requires_approval_before_resolve(tmp_path: Path) -> None:
    custom_dir = tmp_path / "skills" / "custom"
    downloaded_dir = tmp_path / "skills" / "downloaded"
    approval_file = tmp_path / "memory" / "skill_approvals.json"
    custom_dir.mkdir(parents=True, exist_ok=True)
    downloaded_dir.mkdir(parents=True, exist_ok=True)

    (downloaded_dir / "remote-skill.md").write_text(
        "---\nname: remote-skill\nroutes: chat\ntasks: chat\ntriggers: 天气\nrisk: high\ncapabilities: exec\nsource: github\n---\n远程技能",
        encoding="utf-8",
    )

    registry = SkillRegistry(custom_skills_dir=custom_dir, downloaded_skills_dir=downloaded_dir, approval_file=approval_file)
    assert registry.resolve(route="chat", task_type="chat", user_input="今天天气如何") == []

    assert registry.approve_skill("remote-skill") is True
    skills = registry.resolve(route="chat", task_type="chat", user_input="今天天气如何")
    assert len(skills) == 1
    assert skills[0].name == "remote-skill"


def test_install_from_url_rejects_non_github_and_non_clawhub(tmp_path: Path) -> None:
    custom_dir = tmp_path / "skills" / "custom"
    downloaded_dir = tmp_path / "skills" / "downloaded"
    custom_dir.mkdir(parents=True, exist_ok=True)
    downloaded_dir.mkdir(parents=True, exist_ok=True)
    registry = SkillRegistry(custom_skills_dir=custom_dir, downloaded_skills_dir=downloaded_dir)

    with pytest.raises(RuntimeError):
        registry.install_from_url("https://example.com/a.md", "bad")
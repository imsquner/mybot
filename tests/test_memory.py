from pathlib import Path

from mybot.memory import MEMORY_FACT, MEMORY_PREFERENCE, MEMORY_TASK, MemoryStore


def test_memory_append_and_recall(tmp_path: Path) -> None:
    memory_file = tmp_path / "MEMORY.md"
    store = MemoryStore(memory_file)

    store.append_entry(
        title="回答风格",
        content="用户偏好简洁、少废话的回答。",
        tags=["profile"],
        source="tester",
    )

    recalled = store.read_relevant("简洁回答")
    assert "简洁" in recalled


def test_memory_plan_classifies_preference() -> None:
    store = MemoryStore(Path("memory/test-memory.md"))
    plan = store.plan_write("我喜欢简洁直接、少废话的回答方式。")
    assert plan.should_write is True
    assert plan.kind == MEMORY_PREFERENCE


def test_memory_plan_rejects_ephemeral_fact() -> None:
    store = MemoryStore(Path("memory/test-memory.md"))
    plan = store.plan_write("今天下午我临时去买个咖啡。")
    assert plan.should_write is False


def test_memory_read_context_groups_layers(tmp_path: Path) -> None:
    memory_file = tmp_path / "MEMORY.md"
    store = MemoryStore(memory_file)
    store.append_entry(
        title="回答风格",
        content="用户喜欢简洁直接的回答。",
        kind=MEMORY_PREFERENCE,
        tags=["preference-memory"],
        source="tester",
    )
    store.append_entry(
        title="当前项目",
        content="当前任务是完善 bot 的记忆系统和 skill 系统。",
        kind=MEMORY_TASK,
        tags=["task-memory"],
        source="tester",
    )

    context = store.read_context("记住我现在这个项目和回答风格")
    assert "偏好记忆:" in context
    assert "任务记忆:" in context


def test_memory_read_overview_lists_recent_entries(tmp_path: Path) -> None:
    memory_file = tmp_path / "MEMORY.md"
    store = MemoryStore(memory_file)
    store.append_entry(title="偏好1", content="用户喜欢简洁回答。", kind=MEMORY_PREFERENCE, source="tester")
    store.append_entry(title="任务1", content="当前在调试 QQ 机器人。", kind=MEMORY_TASK, source="tester")

    overview = store.read_overview()

    assert "当前长期记忆共 2 条" in overview
    assert "偏好1" in overview
    assert "任务1" in overview


def test_memory_read_relevant_prefers_curated_entry_over_archive(tmp_path: Path) -> None:
    memory_file = tmp_path / "MEMORY.md"
    store = MemoryStore(memory_file)
    store.append_entry(
        title="职业规划",
        content="用户当前长期职业方向聚焦于无人机、机器人运动控制和 Linux 嵌入式开发。",
        kind=MEMORY_TASK,
        tags=["task-memory", "project"],
        source="tester",
    )
    store.append_entry(
        title="原始导入存档",
        content="用户当前长期职业方向聚焦于无人机、机器人运动控制和 Linux 嵌入式开发。\n" + "补充背景。" * 800,
        kind=MEMORY_TASK,
        tags=["task-memory", "project", "raw-import", "archive"],
        source="tester",
    )

    recalled = store.read_relevant("职业方向 机器人 嵌入式", max_sections=1)

    assert "## 职业规划" in recalled
    assert "## 原始导入存档" not in recalled


def test_memory_nested_markdown_headings_do_not_create_fake_entries(tmp_path: Path) -> None:
    memory_file = tmp_path / "MEMORY.md"
    memory_file.write_text(
        """# Long-Term Memory

## 原始导入
- 时间: 2026-03-16 17:00:00
- 类型: 事实记忆
- 标签: fact-memory, archive
- 来源: tester

# Long-term Memory

## User Information

**姓名**: 高子明
""",
        encoding="utf-8",
    )
    store = MemoryStore(memory_file)

    overview = store.read_overview()

    assert "当前长期记忆共 1 条" in overview
    assert "原始导入" in overview
    assert "- User Information |" not in overview


def test_memory_overview_hides_bootstrap_and_archive_when_better_entries_exist(tmp_path: Path) -> None:
    memory_file = tmp_path / "MEMORY.md"
    store = MemoryStore(memory_file)
    store.append_entry(title="常规记忆", content="用户喜欢简洁回答。", kind=MEMORY_PREFERENCE, source="tester")
    store.append_entry(
        title="原始导入",
        content="旧版导入内容。",
        kind=MEMORY_FACT,
        tags=["fact-memory", "archive"],
        source="tester",
    )

    overview = store.read_overview()

    assert "当前长期记忆共 2 条" in overview
    assert "常规记忆" in overview
    assert "原始导入" not in overview


def test_memory_append_writes_structured_item_file(tmp_path: Path) -> None:
    memory_file = tmp_path / "MEMORY.md"
    store = MemoryStore(memory_file)

    store.append_entry(
        title="回答风格",
        content="用户喜欢简洁直接的回答。",
        kind=MEMORY_PREFERENCE,
        tags=["preference-memory", "profile"],
        source="tester",
    )

    preferences_dir = tmp_path / "preferences"
    files = list(preferences_dir.glob("*.md"))

    assert len(files) == 1
    text = files[0].read_text(encoding="utf-8")
    assert "# 回答风格" in text
    assert "- 类型: 偏好记忆" in text
    assert "用户喜欢简洁直接的回答。" in text


def test_memory_reads_structured_entries_as_primary_source(tmp_path: Path) -> None:
    memory_file = tmp_path / "MEMORY.md"
    store = MemoryStore(memory_file)
    memory_file.write_text("# Long-Term Memory\n", encoding="utf-8")

    structured = tmp_path / "tasks" / "20260316-180000-robot-plan.md"
    structured.write_text(
        """# 机器人学习计划

- 时间: 2026-03-16 18:00:00
- 类型: 任务记忆
- 标签: task-memory, project
- 来源: tester

本月重点是机器人控制和 Linux 嵌入式。
""",
        encoding="utf-8",
    )

    overview = store.read_overview()

    assert "当前长期记忆共 1 条" in overview
    assert "机器人学习计划" in overview


def test_memory_vector_rerank_breaks_lexical_tie(tmp_path: Path) -> None:
    memory_file = tmp_path / "MEMORY.md"
    store = MemoryStore(memory_file)
    store.append_entry(
        title="候选B",
        content="机器人 控制 控制 控制",
        kind=MEMORY_TASK,
        tags=["task-memory"],
        source="tester",
    )
    store.append_entry(
        title="候选A",
        content="机器人 机器人 机器人 控制",
        kind=MEMORY_TASK,
        tags=["task-memory"],
        source="tester",
    )

    recalled = store.read_relevant("机器人 机器人 机器人 控制", max_sections=1)

    assert "## 候选A" in recalled
    assert "## 候选B" not in recalled


def test_memory_reads_legacy_single_markdown_file(tmp_path: Path) -> None:
    memory_file = tmp_path / "MEMORY.md"
    store = MemoryStore(memory_file)

    legacy_file = tmp_path / "legacy-notes.md"
    legacy_file.write_text(
        """## 旧版偏好\n我希望你回答时先给结论再给步骤。\n\n## 旧版任务\n我要把搜索与生图链路做稳定。\n""",
        encoding="utf-8",
    )

    overview = store.read_overview()

    assert "旧版偏好" in overview
    assert "旧版任务" in overview

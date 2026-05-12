from datetime import datetime

from mybot.bot import BotApplication
from mybot.config import BotConfig, ChannelConfig, ModelConfig, PathsConfig, SearchConfig
from mybot.models import UnifiedMessage


def _build_app(tmp_path) -> BotApplication:
    paths = PathsConfig.from_root(tmp_path)
    config = BotConfig(
        system_prompt="test prompt",
        channel=ChannelConfig(type="console"),
        model=ModelConfig(provider="mock"),
        search=SearchConfig(enabled=False),
        paths=paths,
    )
    return BotApplication(config)


def test_file_commands_are_limited_to_managed_dir(tmp_path) -> None:
    app = _build_app(tmp_path)

    write_reply = app.handle_message(
        UnifiedMessage(
            channel="console",
            sender_id="user-1",
            chat_id="chat-1",
            session_id="session-1",
            content="文件写入 notes/a.txt ::: hello",
            timestamp=datetime.now(),
        )
    )
    assert "写入完成" in write_reply

    read_reply = app.handle_message(
        UnifiedMessage(
            channel="console",
            sender_id="user-1",
            chat_id="chat-1",
            session_id="session-1",
            content="文件读取 notes/a.txt",
            timestamp=datetime.now(),
        )
    )
    assert read_reply == "hello"

    blocked_reply = app.handle_message(
        UnifiedMessage(
            channel="console",
            sender_id="user-1",
            chat_id="chat-1",
            session_id="session-1",
            content="文件读取 ../config/config.json",
            timestamp=datetime.now(),
        )
    )
    assert "路径越界" in blocked_reply


def test_skill_approval_command_enables_pending_skill(tmp_path) -> None:
    app = _build_app(tmp_path)
    downloaded = app.config.paths.downloaded_skills_dir
    downloaded.mkdir(parents=True, exist_ok=True)
    (downloaded / "remote-skill.md").write_text(
        "---\nname: remote-skill\nroutes: chat\ntasks: chat\ntriggers: 你好\nrisk: high\ncapabilities: exec\nsource: github\n---\n远程技能",
        encoding="utf-8",
    )

    pending_reply = app.handle_message(
        UnifiedMessage(
            channel="console",
            sender_id="user-1",
            chat_id="chat-1",
            session_id="session-1",
            content="技能待审批",
            timestamp=datetime.now(),
        )
    )
    assert "remote-skill" in pending_reply

    approve_reply = app.handle_message(
        UnifiedMessage(
            channel="console",
            sender_id="user-1",
            chat_id="chat-1",
            session_id="session-1",
            content="技能审批通过 remote-skill",
            timestamp=datetime.now(),
        )
    )
    assert "已审批通过" in approve_reply
    assert app.skill_registry.is_approved("remote-skill") is True


def test_control_command_understands_natural_language_file_list(tmp_path) -> None:
    app = _build_app(tmp_path)

    reply = app.handle_message(
        UnifiedMessage(
            channel="console",
            sender_id="user-1",
            chat_id="chat-1",
            session_id="session-1",
            content="帮我看一下文件夹里有哪些文件",
            timestamp=datetime.now(),
        )
    )

    assert "受控目录" in reply


def test_control_command_understands_natural_language_skill_list(tmp_path) -> None:
    app = _build_app(tmp_path)

    reply = app.handle_message(
        UnifiedMessage(
            channel="console",
            sender_id="user-1",
            chat_id="chat-1",
            session_id="session-1",
            content="我想看一下技能列表",
            timestamp=datetime.now(),
        )
    )

    assert "当前没有已加载的技能文件" in reply

from datetime import datetime

from mybot.bot import BotApplication
from mybot.config import BotConfig, ChannelConfig, ModelConfig, ModelPresetConfig, PathsConfig, SearchConfig, TaskModelsConfig
from mybot.models import UnifiedMessage


class _StubTaskModelClient:
    def __init__(self, task_type: str, captured: dict[str, str]) -> None:
        self.task_type = task_type
        self.captured = captured

    def chat(self, messages: list[dict[str, str]]) -> str:
        self.captured["task_type"] = self.task_type
        return "stub-reply"


def test_search_uses_chat_task_model(tmp_path) -> None:
    paths = PathsConfig.from_root(tmp_path)
    config = BotConfig(
        system_prompt="test prompt",
        channel=ChannelConfig(type="console"),
        model=ModelConfig(provider="mock"),
        search=SearchConfig(enabled=False),
        paths=paths,
        task_models=TaskModelsConfig(
            defaults={"reasoning": "reasoning_model"},
            presets={
                "reasoning_model": ModelPresetConfig(
                    provider="siliconflow",
                    base_url="https://api.siliconflow.cn/v1",
                    api_key="demo-key",
                    model="Pro/deepseek-ai/DeepSeek-V3.2",
                )
            },
        ),
    )
    app = BotApplication(config)
    captured: dict[str, str] = {}
    app._get_chat_model_client = lambda task_type: _StubTaskModelClient(task_type, captured)

    reply = app.handle_message(
        UnifiedMessage(
            channel="console",
            sender_id="user-1",
            chat_id="chat-1",
            session_id="session-1",
            content="搜索 北京景点",
            timestamp=datetime.now(),
        )
    )

    assert reply == "stub-reply"
    assert captured["task_type"] == "chat"


def test_coding_request_uses_coding_task_model(tmp_path) -> None:
    paths = PathsConfig.from_root(tmp_path)
    config = BotConfig(
        system_prompt="test prompt",
        channel=ChannelConfig(type="console"),
        model=ModelConfig(provider="mock"),
        search=SearchConfig(enabled=False),
        paths=paths,
        task_models=TaskModelsConfig(
            defaults={"coding": "coding_model"},
            presets={
                "coding_model": ModelPresetConfig(
                    provider="siliconflow",
                    base_url="https://api.siliconflow.cn/v1",
                    api_key="demo-key",
                    model="Pro/MiniMaxAI/MiniMax-M2.5",
                )
            },
        ),
    )
    app = BotApplication(config)
    captured: dict[str, str] = {}
    app._get_chat_model_client = lambda task_type: _StubTaskModelClient(task_type, captured)

    reply = app.handle_message(
        UnifiedMessage(
            channel="console",
            sender_id="user-1",
            chat_id="chat-1",
            session_id="session-1",
            content="帮我写个 python 函数，顺便解释 traceback 报错原因",
            timestamp=datetime.now(),
        )
    )

    assert reply == "stub-reply"
    assert captured["task_type"] == "coding"
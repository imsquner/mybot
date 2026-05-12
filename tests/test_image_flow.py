from datetime import datetime

from mybot.bot import BotApplication
from mybot.config import BotConfig, ChannelConfig, ModelConfig, ModelPresetConfig, PathsConfig, SearchConfig, TaskModelsConfig
from mybot.models import UnifiedMessage


class _StubMediaClient:
    def generate_image(self, prompt: str, image_urls: list[str] | None = None) -> list[str]:
        return ["https://example.com/generated/trump-whitehouse-sing.png"]


def test_image_route_with_natural_phrase_returns_image_links(tmp_path) -> None:
    paths = PathsConfig.from_root(tmp_path)
    config = BotConfig(
        system_prompt="test prompt",
        channel=ChannelConfig(type="console"),
        model=ModelConfig(provider="mock"),
        search=SearchConfig(enabled=False),
        paths=paths,
        task_models=TaskModelsConfig(
            defaults={"image_generate": "image_model"},
            presets={
                "image_model": ModelPresetConfig(
                    provider="siliconflow",
                    base_url="https://api.siliconflow.cn/v1",
                    api_key="demo-key",
                    model="Qwen/Qwen-Image-Edit-2509",
                    endpoint="/images/generations",
                )
            },
        ),
    )
    app = BotApplication(config)
    app._get_media_client = lambda preset: _StubMediaClient()  # type: ignore[method-assign]

    reply = app.handle_message(
        UnifiedMessage(
            channel="qq_official",
            sender_id="user-1",
            chat_id="chat-1",
            session_id="session-1",
            content="给我发送图片：特朗普在白宫外唱歌的画面",
            timestamp=datetime.now(),
        )
    )

    assert "任务类型: 图片生成" in reply
    assert "结果链接:" in reply
    assert "https://example.com/generated/trump-whitehouse-sing.png" in reply

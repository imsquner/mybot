from datetime import datetime
import pytest
from mybot.bot import BotApplication
from mybot.config import BotConfig, ChannelConfig, ModelConfig, PathsConfig, SearchConfig
from mybot.models import SearchResult
from mybot.tools.search import WebSearchTool
from mybot.models import UnifiedMessage

class _TimeoutSearchTool:
    def search(self, query: str):
        raise RuntimeError("百度 AI 搜索超时")

    @staticmethod
    def format_results(results):
        return ""


def test_search_timeout_reply(tmp_path):
    paths = PathsConfig.from_root(tmp_path)
    config = BotConfig(
        system_prompt="test prompt",
        channel=ChannelConfig(type="console"),
        model=ModelConfig(provider="openai_compatible"),
        search=SearchConfig(enabled=True, provider="baidu_ai_search"),
        paths=paths,
    )
    app = BotApplication(config)
    app.search_tool = _TimeoutSearchTool()
    # 触发 search 路由
    reply = app.handle_message(
        UnifiedMessage(
            channel="console",
            sender_id="user-1",
            chat_id="chat-1",
            session_id="session-1",
            content="帮我搜索 北京天气",
            timestamp=datetime.now(),
        )
    )
    assert "搜索超时" in reply


def test_web_search_tool_exposes_format_results() -> None:
    tool = WebSearchTool()
    text = tool.format_results(
        [
            SearchResult(
                title="示例标题",
                snippet="示例摘要",
                url="https://example.com",
                source="example",
            )
        ]
    )
    assert "示例标题" in text
    assert "链接: https://example.com" in text

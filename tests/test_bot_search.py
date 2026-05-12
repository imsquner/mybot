from datetime import datetime
import time

from mybot.bot import BotApplication
from mybot.config import BotConfig, ChannelConfig, ModelConfig, PathsConfig, SearchConfig
from mybot.memory import MEMORY_PREFERENCE
from mybot.models import SearchResult, UnifiedMessage


class _StubSearchTool:
    def search(self, query: str) -> list[SearchResult]:
        return [
            SearchResult(
                title="北京景点总览",
                snippet="包含故宫、天坛、颐和园等景点信息。",
                url="https://example.com/beijing",
                source="示例站点",
                site_name="北京市文旅局",
                authority_score=0.9,
            ),
            SearchResult(
                title="北京景点攻略",
                snippet="补充了开放时间和预约信息。",
                url="https://baijiahao.baidu.com/s?id=demo",
                source="攻略站",
                site_name="百家号",
                authority_score=0.1,
            ),
        ]

    @staticmethod
    def format_results(results: list[SearchResult]) -> str:
        lines: list[str] = []
        for index, item in enumerate(results, start=1):
            trust = "高可信" if item.site_name == "北京市文旅局" else "低优先级"
            lines.append(
                f"[{index}] 标题: {item.title}\n站点: {item.site_name or item.source}\n可信度: {trust}\n搜索摘要: {item.snippet}"
            )
        return "\n\n".join(lines)


class _StubWebFetcher:
    def fetch_text(self, url: str, max_chars: int = 1500) -> str:
        return f"网页摘录: {url}"[:max_chars]


class _FailingWebFetcher:
    def fetch_text(self, url: str, max_chars: int = 1500) -> str:
        raise UnicodeEncodeError("ascii", "中文", 0, 1, "ordinal not in range(128)")


class _StubModelClient:
    def __init__(self) -> None:
        self.last_messages: list[dict[str, str]] = []

    def chat(self, messages: list[dict[str, str]]) -> str:
        self.last_messages = messages
        return "这是整理后的搜索回答。"


class _FailingModelClient:
    def chat(self, messages: list[dict[str, str]]) -> str:
        raise RuntimeError('模型调用失败: HTTP 503 {"message":"System is too busy now"}')


class _TimeoutModelClient:
    def chat(self, messages: list[dict[str, str]], timeout_seconds: int = 60, max_attempts: int = 3) -> str:
        raise RuntimeError("模型调用失败: The read operation timed out")


class _ToolMarkupRecoverModelClient:
    def __init__(self) -> None:
        self.chat_calls = 0

    def chat(self, messages: list[dict[str, str]]) -> str:
        self.chat_calls += 1
        system_text = "\n".join(message["content"] for message in messages if message["role"] == "system")
        if "当前分支: 联网搜索" in system_text:
            return "这是整理后的搜索回答。"
        return (
            "好的，我来帮你搜一下伊朗局势。\n"
            "<minimax:tool_call>\n"
            "<invoke name=\"ddg-search_search\">\n"
            "<parameter name=\"query\">伊朗 局势 2025</parameter>\n"
            "<parameter name=\"max_results\">5</parameter>\n"
            "</invoke>\n"
            "</minimax:tool_call>"
        )


class _ToolMarkupRecoverSingleQuoteModelClient:
    def __init__(self) -> None:
        self.chat_calls = 0

    def chat(self, messages: list[dict[str, str]]) -> str:
        self.chat_calls += 1
        system_text = "\n".join(message["content"] for message in messages if message["role"] == "system")
        if "当前分支: 联网搜索" in system_text:
            return "这是整理后的搜索回答。"
        return (
            "我先调用检索工具。\n"
            "<minimax:tool_call>\n"
            "<invoke name='duck-search_search'>\n"
            "<argument name='query'>伊朗 局势 最新</argument>\n"
            "</invoke>\n"
            "</minimax:tool_call>"
        )


class _FlakySearchTool(_StubSearchTool):
    def __init__(self) -> None:
        self.calls = 0

    def search(self, query: str) -> list[SearchResult]:
        self.calls += 1
        if self.calls == 1:
            raise RuntimeError("HTTP 503: service unavailable")
        return super().search(query)


class _AlwaysFailSearchTool(_StubSearchTool):
    def __init__(self) -> None:
        self.calls = 0

    def search(self, query: str) -> list[SearchResult]:
        self.calls += 1
        raise RuntimeError("HTTP 503: service unavailable")


class _CountingSearchTool(_StubSearchTool):
    def __init__(self) -> None:
        self.calls = 0

    def search(self, query: str) -> list[SearchResult]:
        self.calls += 1
        return super().search(query)


def test_search_reply_appends_references(tmp_path) -> None:
    paths = PathsConfig.from_root(tmp_path)
    config = BotConfig(
        system_prompt="test prompt",
        channel=ChannelConfig(type="console"),
        model=ModelConfig(provider="mock"),
        search=SearchConfig(enabled=True, provider="baidu_ai_search"),
        paths=paths,
    )
    app = BotApplication(config)
    app.search_tool = _StubSearchTool()
    app.web_fetcher = _StubWebFetcher()
    app.model_client = _StubModelClient()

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

    assert "这是整理后的搜索回答。" in reply
    assert "参考来源:" in reply
    assert "优先参考:" in reply
    assert "补充参考:" in reply
    assert "[1] 北京景点总览 | 北京市文旅局 | 高可信" in reply
    assert "https://example.com/beijing" in reply
    assert "[2] 北京景点攻略 | 百家号 | 低优先级" in reply
    system_messages = [message["content"] for message in app.model_client.last_messages if message["role"] == "system"]
    assert any("网页正文摘录" in content for content in system_messages)
    assert any("可信度: 高可信" in content for content in system_messages)


def test_chat_search_status_reply_uses_runtime_config(tmp_path) -> None:
    paths = PathsConfig.from_root(tmp_path)
    config = BotConfig(
        system_prompt="test prompt",
        channel=ChannelConfig(type="console"),
        model=ModelConfig(provider="mock"),
        search=SearchConfig(
            enabled=True,
            provider="baidu_ai_search",
            base_url="https://qianfan.baidubce.com",
            search_path="/v2/ai_search/chat/completions",
        ),
        paths=paths,
    )
    app = BotApplication(config)

    reply = app.handle_message(
        UnifiedMessage(
            channel="console",
            sender_id="user-1",
            chat_id="chat-1",
            session_id="session-1",
            content="不是给你了百度的搜索api吗，你检查一下",
            timestamp=datetime.now(),
        )
    )

    assert "当前联网搜索已经配置好了" in reply
    assert "provider: baidu_ai_search" in reply
    assert "API 密钥已配置，但不会在回复里展示。" in reply


def test_generic_memory_read_returns_overview_without_model(tmp_path) -> None:
    paths = PathsConfig.from_root(tmp_path)
    config = BotConfig(
        system_prompt="test prompt",
        channel=ChannelConfig(type="console"),
        model=ModelConfig(provider="mock"),
        search=SearchConfig(enabled=True, provider="baidu_ai_search"),
        paths=paths,
    )
    app = BotApplication(config)
    app.memory_store.append_entry(
        title="回答风格",
        content="用户喜欢简洁直接的回答。",
        source="tester",
    )

    reply = app.handle_message(
        UnifiedMessage(
            channel="console",
            sender_id="user-1",
            chat_id="chat-1",
            session_id="session-1",
            content="回忆",
            timestamp=datetime.now(),
        )
    )

    assert "当前长期记忆共 1 条" in reply
    assert "回答风格" in reply


def test_natural_memory_read_phrase_returns_overview(tmp_path) -> None:
    paths = PathsConfig.from_root(tmp_path)
    config = BotConfig(
        system_prompt="test prompt",
        channel=ChannelConfig(type="console"),
        model=ModelConfig(provider="mock"),
        search=SearchConfig(enabled=True, provider="baidu_ai_search"),
        paths=paths,
    )
    app = BotApplication(config)
    app.memory_store.append_entry(
        title="回答风格",
        content="用户喜欢简洁直接的回答。",
        source="tester",
    )

    reply = app.handle_message(
        UnifiedMessage(
            channel="console",
            sender_id="user-1",
            chat_id="chat-1",
            session_id="session-1",
            content="回忆一下记忆吧",
            timestamp=datetime.now(),
        )
    )

    assert "当前长期记忆共 1 条" in reply
    assert "回答风格" in reply


def test_background_memory_extractor_writes_preference_entry(tmp_path) -> None:
    paths = PathsConfig.from_root(tmp_path)
    config = BotConfig(
        system_prompt="test prompt",
        channel=ChannelConfig(type="console"),
        model=ModelConfig(provider="mock"),
        search=SearchConfig(enabled=True, provider="baidu_ai_search"),
        paths=paths,
        background_memory_extract_enabled=True,
        background_memory_debounce_seconds=1,
        background_memory_min_chars=8,
    )
    app = BotApplication(config)

    _ = app.handle_message(
        UnifiedMessage(
            channel="console",
            sender_id="user-1",
            chat_id="chat-1",
            session_id="session-1",
            content="我喜欢你回答时先给结论，再给步骤。",
            timestamp=datetime.now(),
        )
    )

    recalled = ""
    for _ in range(12):
        recalled = app.memory_store.read_relevant("先给结论 再给步骤", kinds=[MEMORY_PREFERENCE])
        if recalled:
            break
        time.sleep(0.5)

    assert "先给结论" in recalled


def test_model_http_503_returns_friendly_busy_message(tmp_path) -> None:
    paths = PathsConfig.from_root(tmp_path)
    config = BotConfig(
        system_prompt="test prompt",
        channel=ChannelConfig(type="console"),
        model=ModelConfig(provider="mock"),
        search=SearchConfig(enabled=False),
        paths=paths,
    )
    app = BotApplication(config)
    app.model_client = _FailingModelClient()

    reply = app.handle_message(
        UnifiedMessage(
            channel="console",
            sender_id="user-1",
            chat_id="chat-1",
            session_id="session-1",
            content="你好",
            timestamp=datetime.now(),
        )
    )

    assert "模型服务当前繁忙（503）" in reply


def test_chat_history_compacts_previous_image_task_turns(tmp_path) -> None:
    paths = PathsConfig.from_root(tmp_path)
    config = BotConfig(
        system_prompt="test prompt",
        channel=ChannelConfig(type="console"),
        model=ModelConfig(provider="mock", max_history_messages=8),
        search=SearchConfig(enabled=False),
        paths=paths,
    )
    app = BotApplication(config)
    app.model_client = _StubModelClient()

    app.session_store.append_turn("session-1", "user", "给我发图")
    app.session_store.append_turn(
        "session-1",
        "assistant",
        "已使用模型: Kwai-Kolors/Kolors\n任务类型: 图片生成\n结果链接:\nhttps://example.com/out.png",
    )

    _ = app.handle_message(
        UnifiedMessage(
            channel="console",
            sender_id="user-1",
            chat_id="chat-1",
            session_id="session-1",
            content="继续聊刚才的话题",
            timestamp=datetime.now(),
        )
    )

    assistant_contents = [message["content"] for message in app.model_client.last_messages if message["role"] == "assistant"]
    assert not any("结果链接:" in content for content in assistant_contents)


def test_chat_tool_markup_reply_is_recovered_to_search_flow(tmp_path) -> None:
    paths = PathsConfig.from_root(tmp_path)
    config = BotConfig(
        system_prompt="test prompt",
        channel=ChannelConfig(type="console"),
        model=ModelConfig(provider="mock"),
        search=SearchConfig(enabled=True, provider="baidu_ai_search"),
        paths=paths,
    )
    app = BotApplication(config)
    app.search_tool = _StubSearchTool()
    app.web_fetcher = _StubWebFetcher()
    app.model_client = _ToolMarkupRecoverModelClient()

    reply = app.handle_message(
        UnifiedMessage(
            channel="console",
            sender_id="user-1",
            chat_id="chat-1",
            session_id="session-1",
            content="你能帮我看看伊朗局势吗",
            timestamp=datetime.now(),
        )
    )

    assert "这是整理后的搜索回答。" in reply
    assert "参考来源:" in reply
    assert "<minimax:tool_call>" not in reply


def test_chat_tool_markup_with_single_quote_argument_is_recovered(tmp_path) -> None:
    paths = PathsConfig.from_root(tmp_path)
    config = BotConfig(
        system_prompt="test prompt",
        channel=ChannelConfig(type="console"),
        model=ModelConfig(provider="mock"),
        search=SearchConfig(enabled=True, provider="baidu_ai_search"),
        paths=paths,
    )
    app = BotApplication(config)
    app.search_tool = _StubSearchTool()
    app.web_fetcher = _StubWebFetcher()
    app.model_client = _ToolMarkupRecoverSingleQuoteModelClient()

    reply = app.handle_message(
        UnifiedMessage(
            channel="console",
            sender_id="user-1",
            chat_id="chat-1",
            session_id="session-1",
            content="你能帮我看看伊朗局势吗",
            timestamp=datetime.now(),
        )
    )

    assert "这是整理后的搜索回答。" in reply
    assert "参考来源:" in reply
    assert "<invoke" not in reply


def test_search_retries_after_transient_error(tmp_path) -> None:
    paths = PathsConfig.from_root(tmp_path)
    config = BotConfig(
        system_prompt="test prompt",
        channel=ChannelConfig(type="console"),
        model=ModelConfig(provider="mock"),
        search=SearchConfig(enabled=True, provider="baidu_ai_search"),
        paths=paths,
    )
    app = BotApplication(config)
    app.search_tool = _FlakySearchTool()
    app.web_fetcher = _StubWebFetcher()
    app.model_client = _StubModelClient()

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

    assert app.search_tool.calls == 2
    assert app._search_consecutive_failures == 0
    assert "这是整理后的搜索回答。" in reply
    assert "参考来源:" in reply


def test_search_circuit_breaker_blocks_after_repeated_failures(tmp_path) -> None:
    paths = PathsConfig.from_root(tmp_path)
    config = BotConfig(
        system_prompt="test prompt",
        channel=ChannelConfig(type="console"),
        model=ModelConfig(provider="mock"),
        search=SearchConfig(enabled=True, provider="baidu_ai_search"),
        paths=paths,
    )
    app = BotApplication(config)
    app.search_tool = _AlwaysFailSearchTool()
    app.model_client = _StubModelClient()

    for index in range(3):
        _ = app.handle_message(
            UnifiedMessage(
                channel="console",
                sender_id="user-1",
                chat_id="chat-1",
                session_id=f"session-{index}",
                content="搜索 北京景点",
                timestamp=datetime.now(),
            )
        )

    protected_reply = app.handle_message(
        UnifiedMessage(
            channel="console",
            sender_id="user-1",
            chat_id="chat-1",
            session_id="session-4",
            content="搜索 北京景点",
            timestamp=datetime.now(),
        )
    )

    assert app.search_tool.calls == 6
    assert "搜索服务当前处于保护模式" in protected_reply


def test_search_cache_reuses_recent_results(tmp_path) -> None:
    paths = PathsConfig.from_root(tmp_path)
    config = BotConfig(
        system_prompt="test prompt",
        channel=ChannelConfig(type="console"),
        model=ModelConfig(provider="mock"),
        search=SearchConfig(enabled=True, provider="baidu_ai_search", cache_enabled=True, cache_ttl_seconds=60, cache_max_entries=8),
        paths=paths,
    )
    app = BotApplication(config)
    app.search_tool = _CountingSearchTool()
    app.web_fetcher = _StubWebFetcher()
    app.model_client = _StubModelClient()

    first_reply = app.handle_message(
        UnifiedMessage(
            channel="console",
            sender_id="user-1",
            chat_id="chat-1",
            session_id="session-1",
            content="搜索 北京景点",
            timestamp=datetime.now(),
        )
    )
    second_reply = app.handle_message(
        UnifiedMessage(
            channel="console",
            sender_id="user-1",
            chat_id="chat-1",
            session_id="session-2",
            content="搜索 北京景点",
            timestamp=datetime.now(),
        )
    )

    assert app.search_tool.calls == 1
    assert "参考来源:" in first_reply
    assert "参考来源:" in second_reply


def test_search_cache_expires_after_ttl(tmp_path) -> None:
    paths = PathsConfig.from_root(tmp_path)
    config = BotConfig(
        system_prompt="test prompt",
        channel=ChannelConfig(type="console"),
        model=ModelConfig(provider="mock"),
        search=SearchConfig(enabled=True, provider="baidu_ai_search", cache_enabled=True, cache_ttl_seconds=1, cache_max_entries=8),
        paths=paths,
    )
    app = BotApplication(config)
    app.search_tool = _CountingSearchTool()
    app.web_fetcher = _StubWebFetcher()
    app.model_client = _StubModelClient()

    _ = app.handle_message(
        UnifiedMessage(
            channel="console",
            sender_id="user-1",
            chat_id="chat-1",
            session_id="session-1",
            content="搜索 北京景点",
            timestamp=datetime.now(),
        )
    )
    time.sleep(1.2)
    _ = app.handle_message(
        UnifiedMessage(
            channel="console",
            sender_id="user-1",
            chat_id="chat-1",
            session_id="session-2",
            content="搜索 北京景点",
            timestamp=datetime.now(),
        )
    )

    assert app.search_tool.calls == 2


def test_search_reply_still_works_when_web_fetcher_raises_encoding_error(tmp_path) -> None:
    paths = PathsConfig.from_root(tmp_path)
    config = BotConfig(
        system_prompt="test prompt",
        channel=ChannelConfig(type="console"),
        model=ModelConfig(provider="mock"),
        search=SearchConfig(enabled=True, provider="baidu_ai_search"),
        paths=paths,
    )
    app = BotApplication(config)
    app.search_tool = _StubSearchTool()
    app.web_fetcher = _FailingWebFetcher()
    app.model_client = _StubModelClient()

    reply = app.handle_message(
        UnifiedMessage(
            channel="console",
            sender_id="user-1",
            chat_id="chat-1",
            session_id="session-1",
            content="搜索 伊朗局势",
            timestamp=datetime.now(),
        )
    )

    assert "这是整理后的搜索回答。" in reply
    assert "参考来源:" in reply


def test_search_model_timeout_falls_back_to_raw_search_results(tmp_path) -> None:
    paths = PathsConfig.from_root(tmp_path)
    config = BotConfig(
        system_prompt="test prompt",
        channel=ChannelConfig(type="console"),
        model=ModelConfig(provider="mock"),
        search=SearchConfig(enabled=True, provider="baidu_ai_search"),
        paths=paths,
    )
    app = BotApplication(config)
    app.search_tool = _StubSearchTool()
    app.web_fetcher = _StubWebFetcher()
    app.model_client = _TimeoutModelClient()

    reply = app.handle_message(
        UnifiedMessage(
            channel="console",
            sender_id="user-1",
            chat_id="chat-1",
            session_id="session-1",
            content="搜索 伊朗局势",
            timestamp=datetime.now(),
        )
    )

    assert "我已完成联网检索，但总结模型超时" in reply
    assert "北京景点总览" in reply
    assert "参考来源:" in reply
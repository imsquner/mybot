import asyncio
from types import SimpleNamespace
from urllib import error

import mybot.channels.qq_official as qq_official_module
from mybot.channels.qq_official import QQOfficialChannel
from mybot.config import ChannelConfig


def test_qq_official_builds_c2c_message() -> None:
    channel = QQOfficialChannel(ChannelConfig(type="qq_official"), lambda message: "ok")
    raw_message = SimpleNamespace(
        content="你好",
        id="msg-1",
        author=SimpleNamespace(user_openid="user-openid"),
    )

    unified = channel._to_unified_message(raw_message, "c2c")

    assert unified is not None
    assert unified.channel == "qq_official"
    assert unified.sender_id == "user-openid"
    assert unified.chat_id == "user-openid"
    assert unified.session_id == "qq_c2c:user-openid"
    assert unified.content == "你好"


def test_qq_official_filters_disallowed_sender() -> None:
    channel = QQOfficialChannel(ChannelConfig(type="qq_official", allow_from=["allowed-openid"]), lambda message: "ok")
    raw_message = SimpleNamespace(
        content="hello",
        id="msg-1",
        author=SimpleNamespace(user_openid="blocked-openid"),
    )

    assert channel._to_unified_message(raw_message, "c2c") is None


def test_qq_official_strips_mentions_from_guild_message() -> None:
    channel = QQOfficialChannel(ChannelConfig(type="qq_official"), lambda message: "ok")
    raw_message = SimpleNamespace(
        content="<@!102921472>   搜索 Python dataclass",
        id="msg-2",
        channel_id="channel-1",
        author=SimpleNamespace(id="guild-user"),
    )

    unified = channel._to_unified_message(raw_message, "guild")

    assert unified is not None
    assert unified.content == "搜索 Python dataclass"
    assert unified.session_id == "qq_guild:channel-1"


def test_qq_official_startup_notify_supports_c2c_group_and_channel_targets() -> None:
    channel = QQOfficialChannel(
        ChannelConfig(
            type="qq_official",
            startup_notify_enabled=True,
            startup_notify_to=["user-openid", "group:group-openid", "channel:channel-id"],
            startup_message="上线了",
        ),
        lambda message: "ok",
    )

    class FakeApi:
        def __init__(self) -> None:
            self.calls: list[tuple[str, str, str]] = []

        async def post_c2c_message(self, openid: str, content: str) -> None:
            self.calls.append(("c2c", openid, content))

        async def post_group_message(self, group_openid: str, content: str) -> None:
            self.calls.append(("group", group_openid, content))

        async def post_message(self, channel_id: str, content: str) -> None:
            self.calls.append(("channel", channel_id, content))

    api = FakeApi()
    asyncio.run(channel.send_startup_notifications(api))

    assert api.calls == [
        ("c2c", "user-openid", "上线了"),
        ("group", "group-openid", "上线了"),
        ("channel", "channel-id", "上线了"),
    ]


def test_qq_official_handles_sdk_message_and_replies() -> None:
    replies: list[str] = []
    channel = QQOfficialChannel(ChannelConfig(type="qq_official"), lambda message: f"收到:{message.content}")

    class FakeMessage:
        def __init__(self) -> None:
            self.content = "你好"
            self.id = "msg-3"
            self.author = SimpleNamespace(user_openid="user-openid")

        async def reply(self, *, content: str) -> None:
            replies.append(content)

    asyncio.run(channel.handle_sdk_message(FakeMessage(), "c2c"))

    assert replies == ["收到:你好"]


def test_qq_official_remembers_recent_target(tmp_path) -> None:
    state_file = tmp_path / "qq_official_targets.json"
    channel = QQOfficialChannel(ChannelConfig(type="qq_official"), lambda message: "ok", state_file=state_file)
    raw_message = SimpleNamespace(
        content="你好",
        id="msg-4",
        author=SimpleNamespace(user_openid="user-openid"),
    )

    channel._remember_recent_target(raw_message, "c2c")

    assert channel._load_recent_targets() == ["c2c:user-openid"]


def test_qq_official_startup_notify_falls_back_to_recent_target(tmp_path) -> None:
    state_file = tmp_path / "qq_official_targets.json"
    state_file.write_text('["c2c:user-openid"]', encoding="utf-8")
    channel = QQOfficialChannel(
        ChannelConfig(type="qq_official", startup_notify_enabled=True, startup_message="上线了"),
        lambda message: "ok",
        state_file=state_file,
    )

    class FakeApi:
        def __init__(self) -> None:
            self.calls: list[tuple[str, str, str]] = []

        async def post_c2c_message(self, openid: str, content: str) -> None:
            self.calls.append(("c2c", openid, content))

    api = FakeApi()
    asyncio.run(channel.send_startup_notifications(api))

    assert api.calls == [("c2c", "user-openid", "上线了")]


def test_qq_official_startup_notify_respects_cooldown(tmp_path) -> None:
    state_file = tmp_path / "qq_official_targets.json"
    startup_state_file = tmp_path / "qq_official_startup_notify_state.json"
    channel = QQOfficialChannel(
        ChannelConfig(
            type="qq_official",
            startup_notify_enabled=True,
            startup_notify_to=["c2c:user-openid"],
            startup_message="上线了",
        ),
        lambda message: "ok",
        state_file=state_file,
        startup_state_file=startup_state_file,
    )

    class FakeApi:
        def __init__(self) -> None:
            self.calls: list[tuple[str, str, str]] = []

        async def post_c2c_message(self, openid: str, content: str) -> None:
            self.calls.append(("c2c", openid, content))

    api = FakeApi()
    asyncio.run(channel.send_startup_notifications(api))
    asyncio.run(channel.send_startup_notifications(api))

    assert api.calls == [("c2c", "user-openid", "上线了")]


def test_qq_official_serve_forever_handles_keyboard_interrupt(monkeypatch) -> None:
    channel = QQOfficialChannel(ChannelConfig(type="qq_official", qq_app_id="app-id", qq_secret="secret"), lambda message: "ok")
    events: list[str] = []

    class FakeClient:
        def __init__(self, current_channel: QQOfficialChannel) -> None:
            events.append("init")

        def run(self, *, appid: str, secret: str) -> None:
            events.append(f"run:{appid}:{secret}")
            raise KeyboardInterrupt

    monkeypatch.setattr(qq_official_module, "_QQOfficialBotClient", FakeClient)
    monkeypatch.setattr(channel, "_shutdown_executor", lambda: events.append("shutdown"))

    channel.serve_forever()

    assert events == ["init", "run:app-id:secret", "shutdown"]


def test_qq_official_network_check_detects_captive_portal(monkeypatch) -> None:
    channel = QQOfficialChannel(ChannelConfig(type="qq_official", qq_app_id="app-id", qq_secret="secret"), lambda message: "ok")

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def geturl(self) -> str:
            return "http://172.30.21.100/tpl/whut/login.html"

    monkeypatch.setattr(qq_official_module.request, "urlopen", lambda req, timeout: FakeResponse())

    result = channel.check_gateway_connectivity()

    assert "校园网" in result or "认证网关" in result


def test_qq_official_network_check_detects_timeout(monkeypatch) -> None:
    channel = QQOfficialChannel(ChannelConfig(type="qq_official", qq_app_id="app-id", qq_secret="secret"), lambda message: "ok")

    def raise_timeout(req, timeout):
        raise error.URLError("timed out")

    monkeypatch.setattr(qq_official_module.request, "urlopen", raise_timeout)

    result = channel.check_gateway_connectivity()

    assert "无法连接" in result


def test_qq_official_sends_image_via_media_api_when_reply_contains_image_url(tmp_path) -> None:
    channel = QQOfficialChannel(ChannelConfig(type="qq_official"), lambda message: "ok", managed_files_dir=tmp_path / "managed")

    class FakeApi:
        def __init__(self) -> None:
            self.calls: list[tuple[str, int, str, bool]] = []

        async def post_c2c_file(self, openid: str, file_type: int, url: str, srv_send_msg: bool = False) -> None:
            self.calls.append((openid, file_type, url, srv_send_msg))

    class FakeMessage:
        def __init__(self) -> None:
            self.id = "msg-x"
            self.author = SimpleNamespace(user_openid="user-openid")
            self._api = FakeApi()
            self.replies: list[str] = []

        async def reply(self, *, content: str) -> None:
            self.replies.append(content)

    async def _noop_archive(image_url: str) -> None:
        return None

    message = FakeMessage()
    channel._archive_image = _noop_archive  # type: ignore[method-assign]

    sent = asyncio.run(
        channel._send_image_reply_if_needed(
            message,
            "c2c",
            "已使用模型: Kwai-Kolors/Kolors\n任务类型: 图片生成\n结果链接:\nhttps://example.com/out.png",
        )
    )

    assert sent is True
    assert message.replies == ["已使用模型: Kwai-Kolors/Kolors\n任务类型: 图片生成\n结果链接:"]
    assert message._api.calls == [("user-openid", 1, "https://example.com/out.png", True)]


def test_qq_official_does_not_send_image_for_normal_chat_url(tmp_path) -> None:
    channel = QQOfficialChannel(ChannelConfig(type="qq_official"), lambda message: "ok", managed_files_dir=tmp_path / "managed")

    class FakeApi:
        def __init__(self) -> None:
            self.calls: list[tuple[str, int, str, bool]] = []

        async def post_c2c_file(self, openid: str, file_type: int, url: str, srv_send_msg: bool = False) -> None:
            self.calls.append((openid, file_type, url, srv_send_msg))

    class FakeMessage:
        def __init__(self) -> None:
            self.id = "msg-y"
            self.author = SimpleNamespace(user_openid="user-openid")
            self._api = FakeApi()
            self.replies: list[str] = []

        async def reply(self, *, content: str) -> None:
            self.replies.append(content)

    message = FakeMessage()
    sent = asyncio.run(
        channel._send_image_reply_if_needed(
            message,
            "c2c",
            "这是普通聊天回复，顺便提到链接 https://example.com/out.png",
        )
    )

    assert sent is False
    assert message.replies == []
    assert message._api.calls == []


def test_qq_official_image_upload_failure_keeps_single_caption_reply(tmp_path) -> None:
    channel = QQOfficialChannel(
        ChannelConfig(type="qq_official"),
        lambda message: "已使用模型: Kwai-Kolors/Kolors\n任务类型: 图片生成\n结果链接:\nhttps://example.com/out.png",
        managed_files_dir=tmp_path / "managed",
    )

    class FailingApi:
        async def post_c2c_file(self, openid: str, file_type: int, url: str, srv_send_msg: bool = False) -> None:
            raise RuntimeError("系统繁忙，请稍后重试")

    class FakeMessage:
        def __init__(self) -> None:
            self.content = "生成图片：测试"
            self.id = "msg-z"
            self.author = SimpleNamespace(user_openid="user-openid")
            self._api = FailingApi()
            self.replies: list[str] = []

        async def reply(self, *, content: str) -> None:
            self.replies.append(content)

    # 上传失败时保留一次文案回复，不再重复回退整段文本。
    message = FakeMessage()
    asyncio.run(channel.handle_sdk_message(message, "c2c"))
    assert len(message.replies) == 1
    assert "结果链接:" in message.replies[0]
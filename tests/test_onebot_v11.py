from urllib import error

import pytest

import mybot.channels.onebot_v11 as onebot_module
from mybot.channels.onebot_v11 import OneBotV11Channel
from mybot.config import ChannelConfig


def test_onebot_filters_disallowed_sender() -> None:
    config = ChannelConfig(type="onebot_v11", allow_from=["allowed-user"])
    channel = OneBotV11Channel(config, lambda message: "ok")

    event = {
        "post_type": "message",
        "message_type": "private",
        "user_id": "blocked-user",
        "raw_message": "hello",
    }

    assert channel._event_to_message(event) is None


def test_onebot_accepts_allowed_sender() -> None:
    config = ChannelConfig(type="onebot_v11", allow_from=["allowed-user"])
    channel = OneBotV11Channel(config, lambda message: "ok")

    event = {
        "post_type": "message",
        "message_type": "private",
        "user_id": "allowed-user",
        "raw_message": "hello",
    }

    message = channel._event_to_message(event)
    assert message is not None
    assert message.sender_id == "allowed-user"
    assert message.content == "hello"


def test_onebot_startup_notify_uses_explicit_target(monkeypatch: pytest.MonkeyPatch) -> None:
    config = ChannelConfig(
        type="onebot_v11",
        api_base="http://127.0.0.1:3000",
        allow_from=["fallback-user"],
        startup_notify_enabled=True,
        startup_notify_to=["notify-user"],
        startup_message="启动完成",
    )
    channel = OneBotV11Channel(config, lambda message: "ok")
    sent: list[tuple[str, str]] = []

    def fake_send_private_message(user_id: str, text: str) -> None:
        sent.append((user_id, text))

    monkeypatch.setattr(channel, "send_private_message", fake_send_private_message)

    channel._send_startup_notifications()

    assert sent == [("notify-user", "启动完成")]


def test_onebot_startup_notify_falls_back_to_allowed_sender(monkeypatch: pytest.MonkeyPatch) -> None:
    config = ChannelConfig(
        type="onebot_v11",
        api_base="http://127.0.0.1:3000",
        allow_from=["allowed-user", "other-user"],
        startup_notify_enabled=True,
    )
    channel = OneBotV11Channel(config, lambda message: "ok")
    sent: list[tuple[str, str]] = []

    def fake_send_private_message(user_id: str, text: str) -> None:
        sent.append((user_id, text))

    monkeypatch.setattr(channel, "send_private_message", fake_send_private_message)

    channel._send_startup_notifications()

    assert sent == [("allowed-user", channel._default_startup_message())]


def test_onebot_startup_notify_swallow_network_error(monkeypatch: pytest.MonkeyPatch) -> None:
    config = ChannelConfig(
        type="onebot_v11",
        api_base="http://127.0.0.1:3000",
        startup_notify_enabled=True,
        startup_notify_to=["notify-user"],
    )
    channel = OneBotV11Channel(config, lambda message: "ok")

    def fake_send_private_message(user_id: str, text: str) -> None:
        raise error.URLError("offline")

    monkeypatch.setattr(channel, "send_private_message", fake_send_private_message)

    channel._send_startup_notifications()


def test_onebot_serve_forever_handles_keyboard_interrupt(monkeypatch: pytest.MonkeyPatch) -> None:
    config = ChannelConfig(type="onebot_v11", host="127.0.0.1", port=18790)
    channel = OneBotV11Channel(config, lambda message: "ok")
    events: list[str] = []

    class FakeServer:
        def serve_forever(self) -> None:
            events.append("serve")
            raise KeyboardInterrupt

        def server_close(self) -> None:
            events.append("close")

    monkeypatch.setattr(onebot_module, "ThreadingHTTPServer", lambda address, handler: FakeServer())
    monkeypatch.setattr(channel, "_send_startup_notifications", lambda: events.append("notify"))

    channel.serve_forever()

    assert events == ["notify", "serve", "close"]
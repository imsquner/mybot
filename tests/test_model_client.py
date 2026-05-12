import io
import json
from urllib import error

import pytest

from mybot.model_client import ChatModelClient


class _FakeResponse:
    def __init__(self, body: str) -> None:
        self._body = body.encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        return None

    def read(self) -> bytes:
        return self._body


def _build_client() -> ChatModelClient:
    return ChatModelClient(
        provider="openai_compatible",
        base_url="https://example.com/v1",
        api_key="demo-key",
        model="demo-model",
        temperature=0.7,
    )


def test_chat_retries_on_http_503_then_succeeds(monkeypatch) -> None:
    client = _build_client()
    calls = {"count": 0}

    def _fake_urlopen(req, timeout):
        calls["count"] += 1
        if calls["count"] == 1:
            raise error.HTTPError(
                req.full_url,
                503,
                "Service Unavailable",
                hdrs=None,
                fp=io.BytesIO(b'{"message":"busy"}'),
            )
        return _FakeResponse(
            json.dumps(
                {
                    "choices": [
                        {
                            "message": {
                                "content": "ok",
                            }
                        }
                    ]
                }
            )
        )

    monkeypatch.setattr("mybot.model_client.request.urlopen", _fake_urlopen)
    monkeypatch.setattr("mybot.model_client.time.sleep", lambda _: None)

    reply = client.chat([{"role": "user", "content": "hello"}])

    assert reply == "ok"
    assert calls["count"] == 2


def test_chat_does_not_retry_on_http_400(monkeypatch) -> None:
    client = _build_client()
    calls = {"count": 0}

    def _fake_urlopen(req, timeout):
        calls["count"] += 1
        raise error.HTTPError(
            req.full_url,
            400,
            "Bad Request",
            hdrs=None,
            fp=io.BytesIO(b'{"message":"bad input"}'),
        )

    monkeypatch.setattr("mybot.model_client.request.urlopen", _fake_urlopen)
    monkeypatch.setattr("mybot.model_client.time.sleep", lambda _: None)

    with pytest.raises(RuntimeError) as excinfo:
        client.chat([{"role": "user", "content": "hello"}])

    assert "HTTP 400" in str(excinfo.value)
    assert calls["count"] == 1
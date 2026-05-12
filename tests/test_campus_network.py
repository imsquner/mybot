from urllib import parse

import mybot.campus_network as campus_module
from mybot.campus_network import WHUTCampusNetworkClient


def test_campus_payload_maps_whut_query_fields() -> None:
    client = WHUTCampusNetworkClient(
        "http://172.30.21.100/tpl/whut/login.html?acip=172.30.1.223&nasId=52&userip=10.79.95.82"
    )

    payload = client.build_login_payload("123456", "secret")

    assert payload["switchip"] == "172.30.1.223"
    assert payload["nasId"] == 52
    assert payload["userIpv4"] == "10.79.95.82"
    assert payload["userMac"] == ""


def test_campus_login_posts_form_with_csrf(monkeypatch) -> None:
    captured = {"csrf": None, "body": "", "urls": []}

    class FakeResponse:
        def __init__(self, body: str) -> None:
            self.body = body.encode("utf-8")

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def read(self) -> bytes:
            return self.body

    class FakeOpener:
        def open(self, req, timeout):
            captured["urls"].append(req.full_url)
            if req.full_url.endswith("/tpl/whut/login.html?nasId=52"):
                return FakeResponse("<html></html>")
            if req.full_url.endswith("/csrf-token"):
                return FakeResponse('{"csrf_token": "csrf-123"}')
            captured["csrf"] = req.headers.get("X-csrf-token")
            captured["body"] = req.data.decode("utf-8")
            return FakeResponse('{"code": 0, "msg": "ok", "token": "token-1"}')

    def fake_build_opener(*handlers):
        assert handlers
        return FakeOpener()

    monkeypatch.setattr(campus_module.request, "build_opener", fake_build_opener)

    client = WHUTCampusNetworkClient("http://172.30.21.100/tpl/whut/login.html?nasId=52")

    result = client.login("123456", "secret")
    body = parse.parse_qs(captured["body"])

    assert result.code == 0
    assert result.token == "token-1"
    assert captured["csrf"] == "csrf-123"
    assert captured["urls"] == [
        "http://172.30.21.100/tpl/whut/login.html?nasId=52",
        "http://172.30.21.100/api/csrf-token",
        "http://172.30.21.100/api/account/login",
    ]
    assert body["username"] == ["123456"]
    assert body["password"] == ["secret"]

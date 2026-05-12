from pathlib import Path
from types import SimpleNamespace
import json

import mybot.cli as cli_module
from mybot.cli import build_parser, run_doctor


def test_cli_gateway_subcommand() -> None:
    parser = build_parser()
    args = parser.parse_args(["gateway", "--config", "config/config.json", "--port", "18791"])

    assert args.command == "gateway"
    assert args.config == "config/config.json"
    assert args.port == 18791


def test_cli_agent_subcommand_message() -> None:
    parser = build_parser()
    args = parser.parse_args(["agent", "-m", "hello"])

    assert args.command == "agent"
    assert args.message == "hello"


def test_cli_doctor_subcommand() -> None:
    parser = build_parser()
    args = parser.parse_args(["doctor", "--config", "config/config.json"])

    assert args.command == "doctor"
    assert args.config == "config/config.json"


def test_cli_campus_login_subcommand() -> None:
    parser = build_parser()
    args = parser.parse_args(["campus-login", "--portal-url", "http://172.30.21.100/tpl/whut/login.html"])

    assert args.command == "campus-login"
    assert args.portal_url == "http://172.30.21.100/tpl/whut/login.html"


def test_run_doctor_reports_network_ok(monkeypatch, tmp_path, capsys) -> None:
    fake_config = SimpleNamespace(
        channel=SimpleNamespace(type="qq_official"),
        paths=SimpleNamespace(logs_dir=Path(tmp_path)),
    )

    class FakeChannel:
        def __init__(self, config, handler, state_file=None) -> None:
            self.state_file = state_file

        def check_gateway_connectivity(self) -> str:
            return ""

    monkeypatch.setattr(cli_module, "load_config", lambda path: fake_config)
    monkeypatch.setattr(cli_module, "configure_logging", lambda path: None)
    monkeypatch.setattr(cli_module, "QQOfficialChannel", FakeChannel)

    result = run_doctor("config/config.json")
    output = capsys.readouterr().out

    assert result == 0
    assert "network_check: ok" in output
    assert "当前可以连到 QQ 官方网关" in output


def test_run_doctor_reports_network_issue(monkeypatch, tmp_path, capsys) -> None:
    fake_config = SimpleNamespace(
        channel=SimpleNamespace(type="qq_official"),
        paths=SimpleNamespace(logs_dir=Path(tmp_path)),
    )

    class FakeChannel:
        def __init__(self, config, handler, state_file=None) -> None:
            self.state_file = state_file

        def check_gateway_connectivity(self) -> str:
            return "网络请求被重定向到校园网登录页"

    monkeypatch.setattr(cli_module, "load_config", lambda path: fake_config)
    monkeypatch.setattr(cli_module, "configure_logging", lambda path: None)
    monkeypatch.setattr(cli_module, "QQOfficialChannel", FakeChannel)

    result = run_doctor("config/config.json")
    output = capsys.readouterr().out

    assert result == 2
    assert "network_check: failed" in output
    assert "校园网登录页" in output


def test_run_doctor_reports_search_health_snapshot(monkeypatch, tmp_path, capsys) -> None:
    logs_dir = Path(tmp_path)
    health_file = logs_dir / "search_health.json"
    health_file.write_text(
        json.dumps(
            {
                "cache": {
                    "enabled": True,
                    "size": 2,
                    "capacity": 16,
                    "ttl_seconds": 60,
                    "hits": 8,
                    "misses": 2,
                    "hit_rate": 0.8,
                },
                "resilience": {
                    "retry_limit": 2,
                    "consecutive_failures": 0,
                    "circuit_state": "closed",
                    "circuit_remaining_seconds": 0,
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    fake_config = SimpleNamespace(
        channel=SimpleNamespace(type="qq_official"),
        paths=SimpleNamespace(logs_dir=logs_dir),
    )

    class FakeChannel:
        def __init__(self, config, handler, state_file=None) -> None:
            self.state_file = state_file

        def check_gateway_connectivity(self) -> str:
            return ""

    monkeypatch.setattr(cli_module, "load_config", lambda path: fake_config)
    monkeypatch.setattr(cli_module, "configure_logging", lambda path: None)
    monkeypatch.setattr(cli_module, "QQOfficialChannel", FakeChannel)

    result = run_doctor("config/config.json")
    output = capsys.readouterr().out

    assert result == 0
    assert "search_cache: size=2/16 ttl=60s hit_rate=80%" in output
    assert "search_resilience: circuit=closed failures=0 retry_limit=2" in output


def test_run_campus_login_uses_env_password(monkeypatch, capsys) -> None:
    class FakeClient:
        def __init__(self, portal_url: str) -> None:
            self.portal_url = portal_url
            self.api_base = "http://172.30.21.100/api"

        def login(self, username: str, password: str):
            assert username == "123456"
            assert password == "secret"
            return SimpleNamespace(code=0, message="ok", token="token-1")

    monkeypatch.setattr(cli_module, "WHUTCampusNetworkClient", FakeClient)
    monkeypatch.setattr(cli_module.os, "getenv", lambda key, default="": {"MYBOT_CAMPUS_PASSWORD": "secret"}.get(key, default))

    result = cli_module.run_campus_login(
        "http://172.30.21.100/tpl/whut/login.html",
        username="123456",
        password_env="MYBOT_CAMPUS_PASSWORD",
    )
    output = capsys.readouterr().out

    assert result == 0
    assert "campus_login: ok" in output


def test_run_agent_oneshot_uses_isolated_session_id(monkeypatch, tmp_path, capsys) -> None:
    fake_config = SimpleNamespace(paths=SimpleNamespace(logs_dir=Path(tmp_path)))
    captured: dict[str, str] = {}

    class FakeApp:
        def __init__(self, config) -> None:
            self.config = config

        def handle_message(self, message) -> str:
            captured["session_id"] = message.session_id
            return "ok"

    monkeypatch.setattr(cli_module, "load_config", lambda path: fake_config)
    monkeypatch.setattr(cli_module, "configure_logging", lambda path: None)
    monkeypatch.setattr(cli_module, "BotApplication", FakeApp)

    result = cli_module.run_agent("config/config.json", message="hello")
    output = capsys.readouterr().out

    assert result == 0
    assert captured["session_id"].startswith("console-oneshot-")
    assert "ok" in output


def test_run_agent_interactive_uses_isolated_session_id(monkeypatch, tmp_path) -> None:
    fake_config = SimpleNamespace(paths=SimpleNamespace(logs_dir=Path(tmp_path)))
    captured: dict[str, str] = {}

    class FakeApp:
        def __init__(self, config) -> None:
            self.config = config

        def handle_message(self, message) -> str:
            return "ok"

    class FakeConsoleChannel:
        def __init__(self, handler, session_id: str = "") -> None:
            self.handler = handler
            captured["session_id"] = session_id

        def serve_forever(self) -> None:
            return None

    monkeypatch.setattr(cli_module, "load_config", lambda path: fake_config)
    monkeypatch.setattr(cli_module, "configure_logging", lambda path: None)
    monkeypatch.setattr(cli_module, "BotApplication", FakeApp)
    monkeypatch.setattr(cli_module, "ConsoleChannel", FakeConsoleChannel)

    result = cli_module.run_agent("config/config.json", message="")

    assert result == 0
    assert captured["session_id"].startswith("console-session-")
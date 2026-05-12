import builtins

from mybot.channels.console import ConsoleChannel


def test_console_channel_gracefully_exits_on_keyboard_interrupt_in_handler(capsys, monkeypatch) -> None:
    prompts = iter(["总览"])

    def fake_input(prompt: str) -> str:
        return next(prompts)

    monkeypatch.setattr(builtins, "input", fake_input)

    def interrupting_handler(_message):
        raise KeyboardInterrupt()

    channel = ConsoleChannel(interrupting_handler, session_id="console-test")
    channel.serve_forever()

    output = capsys.readouterr().out
    assert "Console channel started" in output
    assert "已中断，正在退出控制台" in output

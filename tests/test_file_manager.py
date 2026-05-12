from pathlib import Path

import pytest

from mybot.file_manager import SafeFileManager


def test_safe_file_manager_blocks_path_traversal(tmp_path: Path) -> None:
    manager = SafeFileManager(tmp_path / "managed")

    with pytest.raises(RuntimeError):
        manager.write_text("../escape.txt", "bad")


def test_safe_file_manager_write_read_and_list(tmp_path: Path) -> None:
    manager = SafeFileManager(tmp_path / "managed")
    manager.write_text("notes/today.txt", "hello")

    text = manager.read_text("notes/today.txt")
    entries = manager.list_files("notes")

    assert text == "hello"
    assert entries == ["notes/today.txt"]

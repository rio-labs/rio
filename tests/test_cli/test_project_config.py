from pathlib import Path

import pytest

from rio.project_config import RioProjectConfig


class NonInteractiveStdin:
    """Stand-in for a stdin that isn't connected to a terminal."""

    def isatty(self) -> bool:
        return False


def test_load_or_create_interactively_fails_without_tty(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.stdin", NonInteractiveStdin())

    # Without a terminal the function must not prompt, but exit with an error
    with pytest.raises(SystemExit) as exc_info:
        RioProjectConfig.load_or_create_interactively()

    assert exc_info.value.code == 1

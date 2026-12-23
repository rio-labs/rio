import sys
import threading
import types

import pytest

import rio


@pytest.mark.parametrize("crashing_method", ["__init__", "_on_start"])
def test_server_startup_error_is_raised(
    monkeypatch: pytest.MonkeyPatch, crashing_method: str
) -> None:
    def crash(*_, **__) -> None:
        raise RuntimeError("boom")

    monkeypatch.setattr(rio.app_server.FastapiServer, crashing_method, crash)

    # The `window` extra may not be installed
    monkeypatch.setitem(sys.modules, "rio.webview_shim", types.ModuleType(""))

    errors: list[BaseException] = []

    def run() -> None:
        try:
            rio.App(build=rio.Spacer)._run_in_window()
        except BaseException as error:
            errors.append(error)

    # Daemon threads can't keep pytest from exiting if there is a deadlock
    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    thread.join(timeout=10)

    assert not thread.is_alive(), "`run_in_window` is deadlocked"

    # Newer uvicorn versions call `sys.exit` if the startup fails
    assert isinstance(errors[0], (RuntimeError, SystemExit))

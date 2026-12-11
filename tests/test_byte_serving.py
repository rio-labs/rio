"""
Tests for serving files with range requests.

A file that is streamed - a playing video, for example - stays open for as
long as the client reads from it. These tests make sure it is also closed
again when the client disconnects, instead of lingering until garbage
collection.
"""

from __future__ import annotations

import asyncio
import typing as t
from pathlib import Path

import fastapi
import pytest

from rio import byte_serving


def _request(scope: dict[str, t.Any], receive: t.Callable) -> fastapi.Request:
    return fastapi.Request(scope, receive)


async def test_closes_the_file_when_the_client_disconnects(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Checks that a streamed file is closed as soon as the client goes away.

    A video is streamed while it plays, so its file stays open for a long
    time. When the client disconnects, the file must be closed right away
    rather than whenever the streamed response happens to be garbage
    collected. On Windows, an open file can't be renamed or deleted in the
    meantime, so a delayed close makes renaming the video fail.
    """
    path = tmp_path / "video.mp4"
    path.write_bytes(b"x" * (4 * 1024 * 1024))

    opened_files = list[t.BinaryIO]()
    original_open = Path.open

    def recording_open(self: Path, *args: t.Any, **kwargs: t.Any) -> t.BinaryIO:
        file_obj = original_open(self, *args, **kwargs)
        if self == path:
            opened_files.append(file_obj)
        return file_obj

    monkeypatch.setattr(Path, "open", recording_open)

    disconnected = asyncio.Event()
    bytes_sent = 0

    async def receive() -> dict[str, t.Any]:
        await disconnected.wait()
        return {"type": "http.disconnect"}

    async def send(message: t.MutableMapping[str, t.Any]) -> None:
        nonlocal bytes_sent
        if message["type"] == "http.response.body":
            bytes_sent += len(message.get("body", b""))
            if bytes_sent:
                # The client stops reading and disconnects after a moment
                await disconnected.wait()

    scope = {
        "type": "http",
        "method": "GET",
        "headers": [],
        "asgi": {"version": "3.0", "spec_version": "2.3"},
    }
    response = byte_serving.range_requests_response(
        _request(scope, receive), path
    )

    response_task = asyncio.create_task(response(scope, receive, send))
    while not bytes_sent:
        await asyncio.sleep(0.01)

    disconnected.set()
    await response_task

    assert opened_files
    assert all(file_obj.closed for file_obj in opened_files)


async def test_serves_the_requested_range(tmp_path: Path) -> None:
    """
    Checks that a range request still gets exactly the requested bytes.

    Closing the file must not come at the cost of the response itself, so
    this checks the content of a partial response.
    """
    path = tmp_path / "file.bin"
    content = bytes(range(256)) * 100
    path.write_bytes(content)

    body = bytearray()
    never = asyncio.Event()

    async def receive() -> dict[str, t.Any]:
        # Never disconnects. Older Starlette versions listen for one even when
        # the response finishes on its own, and cancel this wait then.
        await never.wait()
        return {"type": "http.disconnect"}

    async def send(message: t.MutableMapping[str, t.Any]) -> None:
        if message["type"] == "http.response.body":
            body.extend(message.get("body", b""))

    scope = {
        "type": "http",
        "method": "GET",
        "headers": [(b"range", b"bytes=10-20")],
        # 2.4 makes `send` raise on a disconnect instead of listening for one
        "asgi": {"version": "3.0", "spec_version": "2.4"},
    }
    response = byte_serving.range_requests_response(
        _request(scope, receive), path
    )

    await response(scope, receive, send)

    assert body == content[10:21]

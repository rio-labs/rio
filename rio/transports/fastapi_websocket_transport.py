import asyncio
import contextlib

import fastapi
import typing_extensions as te

from . import abstract_transport

__all__ = ["FastapiWebsocketTransport"]


class FastapiWebsocketTransport(abstract_transport.AbstractTransport):
    def __init__(self, websocket: fastapi.WebSocket):
        super().__init__()

        self._websocket = websocket
        self._closed_intentionally = False

    @contextlib.contextmanager
    def _catch_exceptions(self):
        try:
            yield
            return
        except RuntimeError:
            pass  # Socket is already closed
        except fastapi.WebSocketDisconnect as err:
            self._closed_intentionally = err.code == 1001
        except asyncio.CancelledError:
            # I think `_closed_intentionally = True` expresses the semantics of
            # `CancelledError` best - this isn't a temporary interruption, we're
            # closing down for good.
            self._closed_intentionally = True
            self.closed_event.set()
            raise
        except BaseException:
            self._closed_intentionally = False

        self.closed_event.set()

    @te.override
    async def send_if_possible(self, msg: str) -> None:
        with self._catch_exceptions():
            await self._websocket.send_text(msg)

    @te.override
    async def receive(self) -> str:
        with self._catch_exceptions():
            return await self._websocket.receive_text()

        if self._closed_intentionally:
            raise abstract_transport.TransportClosedIntentionally()
        else:
            raise abstract_transport.TransportInterrupted()

    async def close(self) -> None:
        self._closed_intentionally = True

        # Close the websocket, unless the connection is already gone. That is
        # common, since a client which reconnects has usually lost its previous
        # connection. Depending on the uvicorn version and on which side ended
        # the connection, closing it again can raise either of these errors.
        try:
            await self._websocket.close()
        except (RuntimeError, fastapi.WebSocketDisconnect):
            pass

        self.closed_event.set()

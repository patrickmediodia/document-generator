"""Report the live converter count after real handshakes for the burst probe."""

import uvicorn
from app.processing.pdf import dispatcher

join = dispatcher.Dispatcher.join
leave = dispatcher.Dispatcher.leave


def connected(self: dispatcher.Dispatcher, converter: object) -> None:
    join(self, converter)
    print("PEERS", len(self._connected), flush=True)


def disconnected(self: dispatcher.Dispatcher, converter: object) -> None:
    leave(self, converter)
    print("PEERS", len(self._connected), flush=True)


dispatcher.Dispatcher.join = connected
dispatcher.Dispatcher.leave = disconnected
uvicorn.run(
    "app.main:app",
    host="0.0.0.0",
    port=8000,
    access_log=False,
    limit_concurrency=400,
)

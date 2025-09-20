import socketio
from litestar import asgi
from litestar.types import Scope, Receive, Send

sio = socketio.AsyncServer(async_mode="asgi", cors_allowed_origins="*")
_socketio_asgi = socketio.ASGIApp(sio)

@asgi(path="/socket.io")
async def socketio_entrypoint(scope: Scope, receive: Receive, send: Send) -> None:
    await _socketio_asgi(scope, receive, send)

@sio.event
async def connect(sid, environ):
    pass

@sio.event
async def disconnect(sid):
    pass
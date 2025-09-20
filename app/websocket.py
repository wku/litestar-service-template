from typing import Set
from litestar import WebSocket, websocket
from litestar.exceptions import WebSocketDisconnect

clients: Set[WebSocket] = set()

@websocket(path="/ws")
async def ws(socket: WebSocket) -> None:
    try:
        await socket.accept()
        clients.add(socket)
        while True:
            try:
                message = await socket.receive_text()
            except WebSocketDisconnect:
                break
            except Exception:
                break
            try:
                await socket.send_text(message)
            except Exception:
                break
    except Exception:
        pass
    finally:
        clients.discard(socket)
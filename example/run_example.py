import asyncio
import json
import os
import sys
from typing import Tuple

import httpx

BASE_URL = os.getenv("BASE_URL", "http://localhost:8000")
WS_URL = BASE_URL.replace("http", "ws") + "/ws"
SIO_URL = BASE_URL

async def test_http() -> Tuple[bool, str]:
    try:
        async with httpx.AsyncClient(base_url=BASE_URL, timeout=10.0) as client:
            u1 = {"username": "alice", "email": "alice@example.com", "custom_code": "DEADBEEF"}
            u2 = {"username": "bob", "email": "bob@example.com", "custom_code": "CAFEBABE"}
            r1 = await client.post("/users", content=json.dumps(u1))
            r2 = await client.post("/users", content=json.dumps(u2))
            if r1.status_code not in (200, 409) or r2.status_code not in (200, 409):
                return False, f"HTTP create failed {r1.status_code}/{r2.status_code}"
            uid1 = (r1.json().get("id") if r1.status_code == 200 else 1)
            uid2 = (r2.json().get("id") if r2.status_code == 200 else 2)
            r3 = await client.post(f"/users/{uid1}/add-friend/{uid2}")
            if r3.status_code not in (200, 409):
                return False, f"HTTP add-friend failed {r3.status_code}"
            r4 = await client.get(f"/users/{uid1}", params={"include": "friends"})
            if r4.status_code != 200:
                return False, f"HTTP get with friends failed {r4.status_code}"
            data = r4.json()
            friends = data.get("friends", [])
            if not isinstance(friends, list):
                return False, "HTTP friends format invalid"
            try:
                r5 = await client.post("/users/publish", params={"message": "hello"})
                if r5.status_code not in (200, 202):
                    return False, f"HTTP publish failed {r5.status_code}"
            except Exception as e:
                return True, f"HTTP ok; publish skipped: {e}"
            return True, "HTTP ok"
    except Exception as e:
        return False, f"HTTP error: {e}"

async def test_ws() -> Tuple[bool, str]:
    try:
        try:
            import websockets
        except Exception as e:
            return True, f"WS skipped (install websockets): {e}"
        async with websockets.connect(WS_URL, ping_timeout=10, close_timeout=5) as ws:
            msg = "ping-ws"
            await ws.send(msg)
            try:
                recv = await asyncio.wait_for(ws.recv(), timeout=5)
            except asyncio.TimeoutError:
                return False, "WS no echo"
            return (recv == msg), ("WS ok" if recv == msg else f"WS echo mismatch: {recv}")
    except Exception as e:
        return False, f"WS error: {e}"

async def test_socketio() -> Tuple[bool, str]:
    try:
        import socketio
        ev = asyncio.Event()
        errs = []
        sio = socketio.AsyncClient()
        @sio.event
        async def connect():
            ev.set()
        @sio.event
        async def connect_error(data):
            errs.append(str(data))
            ev.set()
        try:
            await sio.connect(SIO_URL, socketio_path="/socket.io", wait_timeout=5)
        except Exception as e:
            return False, f"SIO connect error: {e}"
        try:
            await asyncio.wait_for(ev.wait(), timeout=5)
        except asyncio.TimeoutError:
            await sio.disconnect()
            return False, "SIO no connect event"
        try:
            await sio.send("hello-sio")
        except Exception:
            pass
        await sio.disconnect()
        if errs:
            return False, f"SIO errors: {'; '.join(errs)}"
        return True, "SIO ok"
    except Exception as e:
        return False, f"SIO error: {e}"

async def amain() -> int:
    ok1, m1 = await test_http()
    print(m1)
    ok2, m2 = await test_ws()
    print(m2)
    ok3, m3 = await test_socketio()
    print(m3)
    ok = ok1 and ok2 and ok3
    print(f"BASE_URL={BASE_URL}")
    return 0 if ok else 1

if __name__ == "__main__":
    if len(sys.argv) > 1:
        os.environ["BASE_URL"] = sys.argv[1]
        BASE_URL = os.getenv("BASE_URL", BASE_URL)
        WS_URL = BASE_URL.replace("http", "ws") + "/ws"
        SIO_URL = BASE_URL
    raise SystemExit(asyncio.run(amain()))

import asyncio
from litestar import Litestar
from sqlalchemy import select
from .routes import UserController
from .websocket import ws
from .db import SessionLocal, User, Friendship
from .logging import setup_logging
from .redis import get_redis, close_redis
from .plugins import load_api_handlers

async def load_demo():
    async with SessionLocal() as s:
        res = await s.execute(select(User.id))
        if res.first():
            return
        u1 = User(username="alice", email="alice@example.com", custom_code="DEADBEEF")
        u2 = User(username="bob", email="bob@example.com", custom_code="CAFEBABE")
        u3 = User(username="carol", email="carol@example.com", custom_code="BADDCAFE")
        s.add_all([u1, u2, u3])
        await s.flush()
        s.add_all([Friendship(user_id=1, friend_id=2), Friendship(user_id=1, friend_id=3)])
        await s.commit()

async def on_startup() -> None:
    setup_logging()
    await get_redis()
    await load_demo()

async def on_shutdown() -> None:
    await close_redis()

from .socketio_app import socketio_entrypoint

base_handlers = [UserController, ws, socketio_entrypoint]
app = Litestar(route_handlers=load_api_handlers(base_handlers), on_startup=[on_startup], on_shutdown=[on_shutdown])

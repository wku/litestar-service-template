from typing import Optional
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from litestar import Controller, get, post, Request
from litestar.response import Response
from litestar.params import Parameter
from .db import SessionLocal, User, Friendship
from .schemas import UserIn, UserOut, UserWithFriends, FriendDTO
from .rabbit import publish
import msgspec

encoder = msgspec.json.Encoder()
decoder = msgspec.json.Decoder(UserIn)

def to_user_out(u: User) -> UserOut:
    return UserOut(id=u.id, username=u.username, email=u.email, custom_code=u.custom_code)

class UserController(Controller):
    path = "/users"

    @post()
    async def create_user(self, request: Request) -> Response[bytes]:
        try:
            payload = await request.body()
            data: UserIn = decoder.decode(payload)
            await data.validate()
        except (msgspec.DecodeError, ValueError) as e:
            return Response(encoder.encode({"error": str(e)}), status_code=400, media_type="application/json")
        async with SessionLocal() as s:
            try:
                u = User(username=data.username, email=data.email, custom_code=data.custom_code.upper())
                s.add(u)
                await s.flush()
                await s.commit()
                return Response(encoder.encode(to_user_out(u)), media_type="application/json")
            except IntegrityError as e:
                await s.rollback()
                return Response(encoder.encode({"error": "user exists or constraint violation"}), status_code=409, media_type="application/json")

    @get(path="/{user_id:int}")
    async def get_user(self, user_id: int, include: Optional[str] = Parameter(None)) -> Response[bytes]:
        async with SessionLocal() as s:
            res = await s.execute(select(User).where(User.id == user_id))
            u = res.scalar_one_or_none()
            if not u:
                return Response(b"{}", status_code=404, media_type="application/json")
            if include == "friends":
                res2 = await s.execute(select(Friendship.friend_id).where(Friendship.user_id == u.id))
                ids = [row[0] for row in res2]
                friends: list[FriendDTO] = []
                if ids:
                    res3 = await s.execute(select(User).where(User.id.in_(ids)))
                    friends = [FriendDTO(id=f.id, username=f.username) for f in res3.scalars().all()]
                dto = UserWithFriends(id=u.id, username=u.username, email=u.email, custom_code=u.custom_code, friends=friends)
                return Response(encoder.encode(dto), media_type="application/json")
            return Response(encoder.encode(to_user_out(u)), media_type="application/json")

    @post(path="/{user_id:int}/add-friend/{friend_id:int}")
    async def add_friend(self, user_id: int, friend_id: int) -> Response[bytes]:
        async with SessionLocal() as s:
            try:
                s.add(Friendship(user_id=user_id, friend_id=friend_id))
                await s.commit()
                return Response(encoder.encode({"ok": True}), media_type="application/json")
            except IntegrityError:
                await s.rollback()
                return Response(encoder.encode({"error": "friendship already exists"}), status_code=409, media_type="application/json")

    @post(path="/publish")
    async def publish_msg(self, message: str = Parameter(title="message")) -> Response[bytes]:
        try:
            await publish("app.start", message)
            return Response(encoder.encode({"queued": True}), media_type="application/json")
        except Exception as e:
            return Response(encoder.encode({"queued": False, "error": str(e)}), status_code=202, media_type="application/json")
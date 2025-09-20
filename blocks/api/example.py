from litestar import get
from litestar.response import Response
import msgspec
from app.redis import get_redis

encoder = msgspec.json.Encoder()

@get(path="/cache/ping")
async def ping() -> Response[bytes]:
    r = await get_redis()
    await r.set("ping", "pong")
    v = await r.get("ping")
    return Response(encoder.encode({"ping": v}), media_type="application/json")

ROUTE_HANDLERS = [ping]

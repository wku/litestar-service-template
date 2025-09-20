import asyncio
import logging
from datetime import datetime
from app.redis import get_redis

logger = logging.getLogger(__name__)

async def heartbeat_task():
    r = await get_redis()
    while True:
        ts = datetime.utcnow().isoformat()
        await r.set("worker:heartbeat", ts)
        logger.info("worker heartbeat %s", ts)
        await asyncio.sleep(30)

WORKER_TASKS = [heartbeat_task]

import asyncio
import logging
from .rabbit import consume, default_handler
from .logging import setup_logging
from .plugins import load_worker_tasks, load_consumers
from .redis import get_redis, close_redis

logger = logging.getLogger(__name__)

async def periodic():
    while True:
        logger.info("tick")
        await asyncio.sleep(60)

async def main():
    setup_logging()
    await get_redis()
    tasks = []
    # base consumers and tasks
    base_consumers = [("app.start", default_handler)]
    consumers = load_consumers(base_consumers)
    for q, h in consumers:
        tasks.append(asyncio.create_task(consume(q, h)))
    base_tasks = [periodic]
    for t in load_worker_tasks(base_tasks):
        tasks.append(asyncio.create_task(t()))
    try:
        await asyncio.gather(*tasks)
    finally:
        await close_redis()

if __name__ == "__main__":
    asyncio.run(main())

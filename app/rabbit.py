import asyncio
import logging
from typing import Awaitable, Callable, Dict
from .tasks import dispatch_message

logger = logging.getLogger(__name__)

# Registry of queue -> handler used by Taskiq dispatch task
HANDLERS: Dict[str, Callable[[str], Awaitable[None]]] = {}

async def publish(queue: str, message: str) -> None:
    # Enqueue message handling via Taskiq + RabbitMQ
    await dispatch_message.kiq(queue, message)
    logger.info("Published to %s", queue)

async def consume(queue: str, handler: Callable[[str], Awaitable[None]]):
    # Register handler and keep task running to mimic previous long-lived consumer behaviour
    HANDLERS[queue] = handler
    logger.info("Registered consumer for %s", queue)
    # Sleep forever to keep background task running similar to previous consume loop
    while True:
        await asyncio.sleep(3600)

async def default_handler(msg: str):
    logger.info("rabbit message %s", msg)

if __name__ == "__main__":
    asyncio.run(consume("app.start", default_handler))

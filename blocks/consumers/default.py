import logging
from app.rabbit import consume, default_handler

logger = logging.getLogger(__name__)

async def start_default_consumer():
    await consume("app.start", default_handler)

CONSUMERS = [("app.start", default_handler)]

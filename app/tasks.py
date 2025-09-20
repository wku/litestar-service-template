import asyncio
from datetime import datetime, timedelta
from taskiq_aio_pika import AioPikaBroker
from taskiq.schedule_sources import LabelScheduleSource
from .config import settings

broker = AioPikaBroker(settings.rabbit_url)
scheduler = LabelScheduleSource(broker)

@broker.task(schedule=[{"cron": "*/1 * * * *"}])
async def periodic_heartbeat() -> str:
    await asyncio.sleep(0)
    return f"heartbeat {datetime.utcnow().isoformat()}"

@broker.task
async def dispatch_message(queue: str, message: str) -> None:
    from . import rabbit as rabbit_mod
    handler = rabbit_mod.HANDLERS.get(queue)
    if handler:
        await handler(message)

if __name__ == "__main__":
    from taskiq.cli import run_worker
    run_worker(broker)
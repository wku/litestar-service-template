import os
from dataclasses import dataclass
from dotenv import load_dotenv

# Load environment variables from a local .env file if present.
# OS-level variables take precedence over .env (override=False by default).
load_dotenv()

@dataclass(frozen=True)
class Settings:
    db_url: str = os.getenv("DATABASE_URL", "postgresql+asyncpg://app:app@localhost:5432/app")
    rabbit_url: str = os.getenv("RABBIT_URL", "amqp://guest:guest@localhost/")
    taskiq_broker: str = os.getenv("TASKIQ_BROKER", "memory://")
    redis_url: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    log_level: str = os.getenv("LOG_LEVEL", "INFO")

settings = Settings()

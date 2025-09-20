import importlib
import logging
import pkgutil
from typing import List, Callable, Awaitable, Tuple, Any

logger = logging.getLogger(__name__)

# Discovery helpers

def _iter_modules(package_name: str):
    try:
        pkg = importlib.import_module(package_name)
    except ModuleNotFoundError:
        return []
    return [m.name for m in pkgutil.iter_modules(pkg.__path__, package_name + ".")]

# API routers discovery: modules may expose ROUTE_HANDLERS: list[Any]

def load_api_handlers(base_handlers: List[Any] | None = None) -> List[Any]:
    handlers: List[Any] = list(base_handlers or [])
    for mod_name in _iter_modules("blocks.api"):
        try:
            mod = importlib.import_module(mod_name)
            rh = getattr(mod, "ROUTE_HANDLERS", None)
            if rh:
                handlers.extend(rh)
                logger.info("Registered API handlers from %s", mod_name)
        except Exception as e:
            logger.exception("Failed to load API handlers from %s: %s", mod_name, e)
    return handlers

# Worker tasks discovery: modules may expose WORKER_TASKS: list[Callable[[], Awaitable[Any]]]

def load_worker_tasks(base_tasks: List[Callable[[], Awaitable[Any]]] | None = None) -> List[Callable[[], Awaitable[Any]]]:
    tasks: List[Callable[[], Awaitable[Any]]] = list(base_tasks or [])
    for mod_name in _iter_modules("blocks.workers"):
        try:
            mod = importlib.import_module(mod_name)
            wt = getattr(mod, "WORKER_TASKS", None)
            if wt:
                tasks.extend(wt)
                logger.info("Registered worker tasks from %s", mod_name)
        except Exception as e:
            logger.exception("Failed to load worker tasks from %s: %s", mod_name, e)
    return tasks

# Rabbit consumers discovery: modules may expose CONSUMERS: list[tuple[str, Callable[[str], Awaitable[None]]]]

def load_consumers(base: List[Tuple[str, Callable[[str], Awaitable[None]]]] | None = None) -> List[Tuple[str, Callable[[str], Awaitable[None]]]]:
    consumers: List[Tuple[str, Callable[[str], Awaitable[None]]]] = list(base or [])
    for mod_name in _iter_modules("blocks.consumers"):
        try:
            mod = importlib.import_module(mod_name)
            c = getattr(mod, "CONSUMERS", None)
            if c:
                consumers.extend(c)
                logger.info("Registered consumers from %s", mod_name)
        except Exception as e:
            logger.exception("Failed to load consumers from %s: %s", mod_name, e)
    return consumers

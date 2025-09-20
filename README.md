# Service Template on Litestar: architecture, libraries and launch

## litestar-service-template

Project — this is a modular backend-service template on Litestar with
- HTTP API and validation via msgspec
- PostgreSQL DB (SQLAlchemy Async)
- Cache/kv via Redis
- Queues/background tasks via Taskiq and RabbitMQ
- Two types of realtime-channels: native WebSocket and Socket.IO (WS with fallback to polling)
- Plugin system for extending API, workers and consumers without modifying core
- Migrations via Atlas

Below is detailed description "how it works", structure, used libraries, launch and examples

## Stack and key dependencies

- Litestar (>=2.17) — web-framework/ASGI server layer
- Uvicorn — ASGI server
- SQLAlchemy[asyncio] (>=2.x) + asyncpg — access to PostgreSQL
- msgspec (>=0.19) — fast structures and JSON-codecs, validation of input DTO
- Redis (>=5.x) — client for Redis (asynchronous)
- Taskiq[reload] — background tasks dispatcher
- taskiq-aio-pika — Taskiq broker on top of RabbitMQ (instead of direct aio-pika)
- python-socketio — Socket.IO server with fallback to polling
- httpx — modern HTTP client (sync/async) — ready for integrations
- PyJWT — work with JWT — ready for authentication/authorization
- SQLAlchemy-Utils — utilities and types (UUID, Email etc.) — optionally as needed
- tenacity — retry/backoff for external calls — optionally as needed
- Atlas — DB migrations management

List of dependencies is set in pyproject.toml

## Project structure

- app/
  - main.py — creating Litestar-application, lifecycle-hooks, registering handlers and Socket.IO
  - routes.py — controllers/endpoints HTTP API (users and example with queue)
  - websocket.py — native WebSocket endpoint /ws (echo/relay)
  - socketio_app.py — ASGI-wrapper for python-socketio, mounted on /socket.io
  - db.py — SQLAlchemy Async Engine/Session setup and models User, Friendship
  - schemas.py — DTO on msgspec: UserIn, UserOut, UserWithFriends, FriendDTO
  - redis.py — lazy-initialization and closing Redis-client
  - rabbit.py — compatible layer "publish/consume" on top of Taskiq: publish()/consume()
  - tasks.py — Taskiq broker configuration (RabbitMQ), scheduler and task dispatch_message()
  - plugins.py — plugins mechanics (dynamic loading API/workers/consumers from blocks/*)
  - worker.py — launch of background tasks and queue "subscribers"
  - logging.py — formatted logging setup by level
  - config.py — env-settings (DATABASE_URL, RABBIT_URL, REDIS_URL, TASKIQ_BROKER, LOG_LEVEL)
- blocks/
  - api/example.py — example of plugin with HTTP route (/cache/ping), uses Redis
  - workers/heartbeat.py — example of background task, writes heartbeat to Redis
  - consumers/default.py — example of registering consumer for queue "app.start"
- migrations/ — SQL-migrations for Atlas
- atlas.hcl — Atlas configuration (local environment)
- Dockerfile — application image (prod/dev)
- docker-compose.yml — services stack: postgres, rabbitmq, redis, atlas; api and worker are commented by default (they can be enabled by removing comments in file)
- CHECKLIST.md — completed checklist on dependencies update and integrations

## Architecture and how it works

1) HTTP API (Litestar)
- Entry point: app/main.py
  - Creates Litestar(...) application, registers
    - UserController (app/routes.py)
    - ws — native WebSocket endpoint (app/websocket.py)
    - socketio_entrypoint — Socket.IO ASGI-application (app/socketio_app.py)
  - on_startup: setup_logging(), Redis initialization, loading demo-data to DB
  - on_shutdown: correct Redis closing
- Users controller (app/routes.py, class UserController)
  - POST /users — user creation (validation via msgspec, upper() for custom_code)
  - GET /users/{id}[?include=friends] — getting user and (optionally) their friends
  - POST /users/{id}/add-friend/{friend_id} — adding friendship
  - POST /users/publish?message=... — sending message to queue (see queues below)
- Serializers/deserializers: msgspec.json.Encoder/Decoder

2) Database (SQLAlchemy Async)
- app/db.py creates Async Engine/Session from env DATABASE_URL
- Models
  - User(id, username, email, custom_code)
  - Friendship(id, user_id, friend_id) with UniqueConstraint(user_id, friend_id)
- In on_startup demo-data is loaded if DB is empty
- Migrations are managed by Atlas (see below)

3) Cache and Redis infrastructure
- app/redis.py encapsulates Redis client creation (redis.asyncio.Redis) and its closing
- Used by plugin /cache/ping and workers (heartbeat)

4) Queues/background tasks (Taskiq + RabbitMQ)
- In app/tasks.py broker Taskiq — AioPikaBroker(settings.rabbit_url), task scheduling via cron in decorator @broker.task (uses LabelScheduleSource)
- Task periodic_heartbeat() — example job, scheduled by cron
- Task dispatch_message(queue, message) — called by publish() and routes messages to registered handlers
- app/rabbit.py
  - HANDLERS — registry "queue name" -> "async-handler"
  - publish(queue, message) — puts task dispatch_message into Taskiq broker (via RabbitMQ)
  - consume(queue, handler) — registers handler in HANDLERS and keeps task alive
- app/worker.py
  - Loads base consumers and tasks, plus dynamically connected from blocks/* (see plugin system)
  - Runs as separate process (worker service in docker-compose)

Why so: instead of direct aio-pika, taskiq-aio-pika is used, which unifies queue and task processing

5) Realtime: WebSocket and Socket.IO
- Native WebSocket (app/websocket.py, route /ws)
  - Accepts text messages and relays to all connected clients (simple echo-lobby)
- Socket.IO (app/socketio_app.py, route /socket.io)
  - Server python-socketio (AsyncServer) wrapped by ASGIApp and mounted in Litestar via asgi decorator
  - Supports WebSocket and fallback to polling
  - Added basic events connect/disconnect (can be extended with own event handlers @sio.event)

6) Plugin system (blocks/*)
- app/plugins.py dynamically scans packages blocks.api, blocks.workers, blocks.consumers
- To connect functionality need to export in module predefined symbols
  - API: ROUTE_HANDLERS = [<litestar handlers>]
  - Workers: WORKER_TASKS = [<async callables without arguments>]
  - Consumers: CONSUMERS = [("queue", async_handler), ...]
- Examples are in blocks/api/example.py, blocks/workers/heartbeat.py, blocks/consumers/default.py

## DB Migrations (Atlas)
- atlas.hcl specifies migrations source: file://migrations
- In docker-compose there is atlas service, which applies migrations on start
  - atlas migrate apply --dir file:///migrations --url postgres://app:app@postgres:5432/app?sslmode=disable
- For local development can run same atlas container manually or use make/script to taste

Note: In dependencies there is also Alembic, but current migrations flow is configured via Atlas

## Environment variables
- DATABASE_URL — PostgreSQL URL (default postgresql+asyncpg://app:app@localhost:5432/app)
- RABBIT_URL — RabbitMQ URL (default amqp://guest:guest@localhost/)
- TASKIQ_BROKER — Taskiq broker type (default memory://, but in code broker=RabbitMQ)
- REDIS_URL — Redis URL (default redis://localhost:6379/0)
- LOG_LEVEL — logging level (INFO by default)

In docker-compose variables for api and worker are set, but these services are commented by default

Local development (.env)
- Project has python-dotenv support. When running locally .env file (in root) will be automatically loaded before reading variables
- Copy .env.example -> .env and change values if necessary
- Variables from system environment have priority over values from .env

## Quick start (locally via Docker Compose)
1. Install Docker and Docker Compose
2. In project root execute
   - docker-compose up --build
3. By default will be raised
   - PostgreSQL: localhost:5432 (user/pass/db: app/app/app)
   - RabbitMQ Management: http://localhost:15672 (guest/guest)
   - Redis: localhost:6379
   - Atlas (applies migrations on start)
4. To run API and worker via Compose, uncomment corresponding sections in docker-compose.yml and repeat launch

Applying migrations: atlas service will execute migrations automatically on start

## Usage examples

HTTP API (users)
- Create user
  - POST http://localhost:8000/users
  - Body (JSON): {"username":"alice","email":"alice@example.com","custom_code":"DEADBEEF"}
- Get user
  - GET http://localhost:8000/users/1
- Get with friends
  - GET http://localhost:8000/users/1?include=friends
- Add friend
  - POST http://localhost:8000/users/1/add-friend/2
- Send message to queue
  - POST http://localhost:8000/users/publish?message=hello
  - Handler for queue "app.start" is registered in blocks/consumers/default.py -> app.rabbit.default_handler

WebSocket
- Connection to ws://localhost:8000/ws
- Any sent message will be received by all connected clients

Socket.IO
- Connection to http://localhost:8000/socket.io (via Socket.IO client)
- Example (JS)
  - const socket = io("http://localhost:8000", { path: "/socket.io" });
  - socket.on("connect", () => console.log("connected", socket.id));

## Development
- Running application locally (without Docker)
  - pip install -e .
  - Run PostgreSQL, Redis, RabbitMQ locally, adjust DATABASE_URL/RABBIT_URL/REDIS_URL
  - uvicorn app.main:app --reload
  - Workers: python -m app.worker
- Hot reload for background tasks: taskiq[reload] is connected

## Using additional libraries
- httpx — use for integrations with external services (async with context managers)
- PyJWT — create/verify tokens for authentication (in current template not included in middleware, but ready for addition)
- SQLAlchemy-Utils — add types/helpers in models (for example, UUIDType)
- tenacity — wrap external calls with retry-logic with backoff

## Testing and debugging
- Logging is managed by variable LOG_LEVEL
- Redis check: GET/SET in /cache/ping
- Queues check: POST /users/publish and worker service logs
- Realtime check: WebSocket /ws and Socket.IO /socket.io

## FAQ
- Messages are not processed
  - Make sure that worker service is running and RabbitMQ is healthy
- Socket.IO connections don't work via WebSocket
  - Client will automatically switch to polling; check if proxy blocks WS
- Migrations are not applied
  - Check atlas service logs and PostgreSQL availability
  - curl -sSf https://atlasgo.sh | sh

---
This template is intended as base for quick start of services with queues, websocket and modular architecture. Extend via blocks/* catalog, without modifying application core
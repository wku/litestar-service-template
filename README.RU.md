# Шаблон сервиса на Litestar: архитектура, библиотеки и запуск

## litestar-service-template

Проект — это модульный шаблон backend‑сервиса на Litestar с:
- HTTP API и валидацией через msgspec
- БД PostgreSQL (SQLAlchemy Async)
- Кэш/kv через Redis
- Очередями/фоновыми задачами через Taskiq и RabbitMQ
- Двух видами realtime‑каналов: нативный WebSocket и Socket.IO (WS с fallback на polling)
- Плагинной системой для расширения API, воркеров и консюмеров без изменения ядра
- Миграциями через Atlas

Ниже подробно описано «как это работает», структура, используемые библиотеки, запуск и примеры.

## Стек и ключевые зависимости

- Litestar (>=2.17) — веб‑фреймворк/ASGI серверный слой.
- Uvicorn — ASGI сервер.
- SQLAlchemy[asyncio] (>=2.x) + asyncpg — доступ к PostgreSQL.
- msgspec (>=0.19) — быстрые структуры и JSON‑кодеки, валидация входных DTO.
- Redis (>=5.x) — клиент для Redis (асинхронный).
- Taskiq[reload] — диспетчер фоновых задач.
- taskiq-aio-pika — брокер Taskiq поверх RabbitMQ (вместо прямого aio-pika).
- python-socketio — Socket.IO сервер с fallback на polling.
- httpx — современный HTTP клиент (sync/async) — готов для интеграций.
- PyJWT — работа с JWT — готово для аутентификации/авторизации.
- SQLAlchemy-Utils — утилиты и типы (UUID, Email и пр.) — опционально по потребности.
- tenacity — retry/backoff для внешних вызовов — опционально по потребности.
- Atlas — управление миграциями БД.

Список зависимостей задаётся в pyproject.toml.

## Структура проекта

- app/
  - main.py — создание Litestar‑приложения, lifecycle‑хуки, регистрация хендлеров и Socket.IO.
  - routes.py — контроллеры/эндпоинты HTTP API (пользователи и пример с очередью).
  - websocket.py — нативный WebSocket endpoint /ws (эхо/ретрансляция).
  - socketio_app.py — ASGI‑обёртка для python-socketio, примонтированная на /socket.io.
  - db.py — настройка SQLAlchemy Async Engine/Session и модели User, Friendship.
  - schemas.py — DTO на msgspec: UserIn, UserOut, UserWithFriends, FriendDTO.
  - redis.py — lazy‑инициализация и закрытие Redis‑клиента.
  - rabbit.py — совместимый слой «паблиш/консюм» поверх Taskiq: publish()/consume().
  - tasks.py — конфигурация Taskiq брокера (RabbitMQ), планировщик и задача dispatch_message().
  - plugins.py — механика плагинов (динамическая загрузка API/воркеров/консюмеров из blocks/*).
  - worker.py — запуск фоновых задач и «подписчиков» очередей.
  - logging.py — настройка форматированного логирования по уровню.
  - config.py — env‑настройки (DATABASE_URL, RABBIT_URL, REDIS_URL, TASKIQ_BROKER, LOG_LEVEL).
- blocks/
  - api/example.py — пример плагина с HTTP маршрутом (/cache/ping), использует Redis.
  - workers/heartbeat.py — пример фоновой задачи, пишет heartbeat в Redis.
  - consumers/default.py — пример регистрации консюмера для очереди "app.start".
- migrations/ — SQL‑миграции для Atlas.
- atlas.hcl — конфигурация Atlas (окружение local).
- Dockerfile — образ приложения (prod/dev).
- docker-compose.yml — стек сервисов: postgres, rabbitmq, redis, atlas; api и worker закомментированы по умолчанию (их можно включить, сняв комментарии в файле).
- CHECKLIST.md — выполненный чеклист по обновлению зависимостей и интеграциям.

## Архитектура и как это работает

1) HTTP API (Litestar)
- Точка входа: app/main.py
  - Создаёт приложение Litestar(...), регистрирует:
    - UserController (app/routes.py)
    - ws — нативный WebSocket endpoint (app/websocket.py)
    - socketio_entrypoint — ASGI‑приложение Socket.IO (app/socketio_app.py)
  - on_startup: setup_logging(), инициализация Redis, загрузка demo‑данных в БД.
  - on_shutdown: корректное закрытие Redis.
- Контроллер пользователей (app/routes.py, класс UserController):
  - POST /users — создание пользователя (валидация через msgspec, upper() для custom_code).
  - GET /users/{id}[?include=friends] — получение пользователя и (опционально) его друзей.
  - POST /users/{id}/add-friend/{friend_id} — добавление дружбы.
  - POST /users/publish?message=... — отправка сообщения в очередь (см. очереди ниже).
- Серилизаторы/десериализаторы: msgspec.json.Encoder/Decoder.

2) База данных (SQLAlchemy Async)
- app/db.py создаёт Async Engine/Session из env DATABASE_URL.
- Модели:
  - User(id, username, email, custom_code)
  - Friendship(id, user_id, friend_id) с UniqueConstraint(user_id, friend_id)
- В on_startup загружаются demo‑данные, если БД пуста.
- Миграции управляются Atlas (см. ниже).

3) Кэш и инфраструктура Redis
- app/redis.py инкапсулирует создание клиента Redis (redis.asyncio.Redis) и его закрытие.
- Используется плагином /cache/ping и работниками (heartbeat).

4) Очереди/фоновые задачи (Taskiq + RabbitMQ)
- В app/tasks.py брокер Taskiq — AioPikaBroker(settings.rabbit_url), планирование заданий через cron в декораторе @broker.task (используется LabelScheduleSource).
- Задача periodic_heartbeat() — пример job, планируемый по cron.
- Задача dispatch_message(queue, message) — вызывается publish() и роутит сообщения к зарегистрированным хендлерам.
- app/rabbit.py:
  - HANDLERS — реестр "имя очереди" -> "async‑обработчик".
  - publish(queue, message) — ставит задачу dispatch_message в брокер Taskiq (через RabbitMQ).
  - consume(queue, handler) — регистрирует handler в HANDLERS и держит задачу живой.
- app/worker.py:
  - Загружает базовые консюмеры и задачи, плюс динамически подключаемые из blocks/* (см. плагинную систему).
  - Запускается отдельным процессом (сервис worker в docker-compose).

Почему так: вместо прямого aio-pika используется taskiq-aio-pika, что унифицирует очередь и обработку задач.

5) Realtime: WebSocket и Socket.IO
- Нативный WebSocket (app/websocket.py, маршрут /ws):
  - Принимает текстовые сообщения и ретранслирует всем подключённым клиентам (простое эхо‑лобби).
- Socket.IO (app/socketio_app.py, маршрут /socket.io):
  - Сервер python-socketio (AsyncServer) обёрнут ASGIApp и смонтирован в Litestar через декоратор asgi.
  - Поддерживает WebSocket и fallback на polling.
  - Добавлены базовые события connect/disconnect (можно расширять своими обработчиками событий @sio.event).

6) Плагинная система (blocks/*)
- app/plugins.py динамически сканирует пакеты blocks.api, blocks.workers, blocks.consumers.
- Для подключения функциональности нужно экспортировать в модуле предопределённые символы:
  - API: ROUTE_HANDLERS = [<литестаровские хендлеры>]
  - Workers: WORKER_TASKS = [<async callables без аргументов>]
  - Consumers: CONSUMERS = [("queue", async_handler), ...]
- Примеры находятся в blocks/api/example.py, blocks/workers/heartbeat.py, blocks/consumers/default.py

## Миграции БД (Atlas)
- atlas.hcl указывает источник миграций: file://migrations
- В docker-compose есть сервис atlas, который применяет миграции при старте:
  - atlas migrate apply --dir file:///migrations --url postgres://app:app@postgres:5432/app?sslmode=disable
- Для локальной разработки можно запускать тот же контейнер atlas вручную или использовать make/скрипт по вкусу.

Примечание: В зависимостях также есть Alembic, но текущий поток миграций настроен через Atlas.

## Переменные окружения
- DATABASE_URL — URL PostgreSQL (по умолчанию postgresql+asyncpg://app:app@localhost:5432/app)
- RABBIT_URL — URL RabbitMQ (по умолчанию amqp://guest:guest@localhost/)
- TASKIQ_BROKER — тип брокера Taskiq (по умолчанию memory://, но в коде broker=RabbitMQ)
- REDIS_URL — URL Redis (по умолчанию redis://localhost:6379/0)
- LOG_LEVEL — уровень логирования (INFO по умолчанию)

В docker-compose переменные для api и worker заданы, но эти сервисы закомментированы по умолчанию.

Локальная разработка (.env):
- В проекте есть поддержка python-dotenv. При запуске локально файл .env (в корне) будет автоматически загружен до чтения переменных.
- Скопируйте .env.example -> .env и при необходимости измените значения.
- Переменные из окружения системы имеют приоритет над значениями из .env.

## Быстрый старт (локально через Docker Compose)
1. Установите Docker и Docker Compose.
2. В корне проекта выполните:
   - docker-compose up --build
3. По умолчанию будут подняты:
   - PostgreSQL: localhost:5432 (user/pass/db: app/app/app)
   - RabbitMQ Management: http://localhost:15672 (guest/guest)
   - Redis: localhost:6379
   - Atlas (применяет миграции при старте)
4. Чтобы запустить API и worker через Compose, раскомментируйте соответствующие секции в docker-compose.yml и повторите запуск.

Применение миграций: сервис atlas выполнит миграции автоматически при старте.

## Примеры использования

HTTP API (пользователи):
- Создать пользователя:
  - POST http://localhost:8000/users
  - Тело (JSON): {"username":"alice","email":"alice@example.com","custom_code":"DEADBEEF"}
- Получить пользователя:
  - GET http://localhost:8000/users/1
- Получить с друзьями:
  - GET http://localhost:8000/users/1?include=friends
- Добавить друга:
  - POST http://localhost:8000/users/1/add-friend/2
- Отправить сообщение в очередь:
  - POST http://localhost:8000/users/publish?message=hello
  - Обработчик для очереди "app.start" зарегистрирован в blocks/consumers/default.py -> app.rabbit.default_handler

WebSocket:
- Подключение к ws://localhost:8000/ws
- Любое отправленное сообщение будет получено всеми подключёнными клиентами.

Socket.IO:
- Подключение к http://localhost:8000/socket.io (через клиент Socket.IO)
- Пример (JS):
  - const socket = io("http://localhost:8000", { path: "/socket.io" });
  - socket.on("connect", () => console.log("connected", socket.id));

## Разработка
- Запуск приложения локально (без Docker):
  - pip install -e .
  - Запустить PostgreSQL, Redis, RabbitMQ локально, скорректировать DATABASE_URL/RABBIT_URL/REDIS_URL.
  - uvicorn app.main:app --reload
  - Воркеры: python -m app.worker
- Горячая перезагрузка для фоновых задач: taskiq[reload] подключён.

## Использование дополнительных библиотек
- httpx — используйте для интеграций с внешними сервисами (async с контекстными менеджерами).
- PyJWT — создавайте/проверяйте токены для аутентификации (в текущем шаблоне не включено в middleware, но готово к добавлению).
- SQLAlchemy-Utils — добавляйте типы/помощники в моделях (например, UUIDType).
- tenacity — оборачивайте внешние вызовы retry‑логикой с backoff.

## Тестирование и отладка
- Логирование управляется переменной LOG_LEVEL.
- Проверка Redis: GET/SET в /cache/ping.
- Проверка очередей: POST /users/publish и логи worker сервиса.
- Проверка realtime: WebSocket /ws и Socket.IO /socket.io.

## FAQ
- Сообщения не обрабатываются:
  - Убедитесь, что запущен сервис worker и RabbitMQ здоров.
- Подключения Socket.IO не работают по WebSocket:
  - Клиент автоматически переключится на polling; проверьте, не блокирует ли прокси WS.
- Миграции не применяются:
  - Проверьте логи сервиса atlas и доступность PostgreSQL.
  - curl -sSf https://atlasgo.sh | sh

---
Этот шаблон предназначен как база для быстрого старта сервисов с очередями, websocket и модульной архитектурой. Расширяйте через каталог blocks/*, не модифицируя ядро приложения.
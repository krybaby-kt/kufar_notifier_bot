# Kufar Notifier Bot

Telegram-бот, который мониторит [kufar.by](https://www.kufar.by) и присылает в Telegram свежие объявления по сохранённым пользовательским запросам.

Каждый пользователь настраивает запросы прямо в боте — текст поиска, категория, цена, область, «искать в названии / везде» — и получает уведомления о новых объявлениях с фото-альбомом, ценой, локацией и ссылкой на оригинал.

[![Python](https://img.shields.io/badge/python-3.12+-blue.svg)](https://www.python.org/)
[![PostgreSQL](https://img.shields.io/badge/postgres-18-blue.svg)](https://www.postgresql.org/)
[![Redis](https://img.shields.io/badge/redis-7-red.svg)](https://redis.io/)
[![Docker](https://img.shields.io/badge/docker-compose-blue.svg)](https://docs.docker.com/compose/)

## Возможности

- **Гибкие запросы** — текст + категория Kufar + диапазон цены в BYN + регион (6 областей или вся Беларусь) + опция «искать только в названии».
- **Тарифы** — VIP / VIP+ / PRO / PRO+ с разной частотой парсинга (60→15 сек) и разным лимитом активных запросов (1→10). Триал-период на 1 день для новых пользователей.
- **Per-user воркеры** — каждый пользователь обслуживается отдельным asyncio-таском со своим интервалом, медленный ответ Kufar для одного юзера не блокирует других.
- **Кэш Redis** — описания и `phone_hidden` дедуплицируются между запросами разных юзеров с пересекающимися поисками. Сильно снижает нагрузку на Kufar.
- **Анти-стампид** — глобальный семафор на 100 параллельных HTTP-запросов к Kufar + jitter на старт воркеров.
- **Уведомления** — мульти-фото альбомы (до 10 фото), цена с «торг/обмен», локация, статус доступности телефона, время в Минске.
- **Админ-меню** — выдача/отзыв подписок, редактирование тарифов, просмотр подписчиков и всех запросов.
- **Пауза парсинга** — пользователь может временно отключить отдельный запрос без потери истории.

## Архитектура

Слоистая (clean architecture):

```
domain/          ←  чистая бизнес-логика, без зависимостей
application/     ←  use cases, DTO, protocols
infrastructure/  ←  SQLAlchemy, Redis, curl_cffi HTTP-клиент
presentation/    ←  aiogram handlers, FSM, форматтеры
config/          ←  pydantic-settings, dishka DI providers
```

**Стек:** Python 3.12 · aiogram 3 · SQLAlchemy 2 async · asyncpg · Alembic · dishka · pydantic-settings · curl-cffi · redis-py · structlog · pytest.

**Парсер Kufar:** один общий fingerprint Chrome 110 (через `curl_cffi.impersonate`) обходит TLS-блок, `/search/rendered-paginated` забирает топ-200 объявлений за запрос, `/item/{id}/rendered` подгружает описание + `phone_hidden` для топ-30. Описания и флаги доступности телефона кэшируются в Redis на 1 час.

## Быстрый старт

### Требования

- Docker + docker-compose
- `make` (опционально, но удобно)
- Токен Telegram-бота от [@BotFather](https://t.me/BotFather)

### Запуск

```bash
git clone <repo-url> kufar_notifier_bot
cd kufar_notifier_bot

cp env.template .env
# Открой .env и впиши BOT_TOKEN от BotFather.

make docker-up         # поднимает postgres, redis, bot
make docker-migrate    # применяет схему БД (Alembic)
```

Бот сразу подхватит `/start` от любого пользователя в Telegram и создаст ему профиль с триал-периодом на 1 день (тариф VIP).

### Дать себе админ-права

После первого `/start` своему боту:

```bash
docker compose exec postgres psql -U kufar_notifier_bot_user -d kufar_notifier_bot \
  -c "UPDATE users SET status='admin' WHERE id=<твой_telegram_id>;"
```

В меню бота появится «🛠 Админ меню» с действиями: выдать/забрать подписку, редактировать тарифы, посмотреть подписчиков и все запросы.

## Конфигурация

Все настройки — через `.env`. Ключевое:

| Переменная | Назначение |
|---|---|
| `BOT_TOKEN` | Токен от [@BotFather](https://t.me/BotFather). **Обязательно** |
| `SUPPORT_CONTACT` | Telegram-handle (`@username`) куда идут пользователи за подпиской |
| `PARSER_INTERVAL_SECONDS` | Минимальный интервал воркера (по умолчанию 15с — для PRO+) |
| `KUFAR_AD_CACHE_TTL` | TTL Redis-кэша описаний в секундах (3600 = 1 час) |
| `POSTGRES_*` | Креды БД (использовать дефолтные значения нормально для dev) |
| `REDIS_URL` | URL Redis (default `redis://redis:6379/0` — внутри docker-сети) |

## Тарифы

Сидятся миграцией `0005_tiers.py`. Дефолтные значения:

| Тариф | Лимит запросов | Интервал парсинга | Цена (BYN) |
|---|---|---|---|
| VIP   | 1  | 60 с | 10 |
| VIP+  | 3  | 60 с | 15 |
| PRO   | 5  | 30 с | 30 |
| PRO+  | 10 | 15 с | 50 |

Длительность подписки: 30 дней. Триал: 1 день на VIP. Админ может редактировать `query_limit`, `parse_interval_seconds`, `price_byn` через меню бота.

## Разработка

```bash
make test           # запустить тесты (pytest)
make test-cov       # тесты + покрытие (HTML в htmlcov/)
make lint           # ruff check
make check          # lint + format-check + mypy
make ci             # check + test (то, что гонится в CI)
```

89 unit-тестов на чистые функции (domain entities, форматтеры) + интеграционные на use cases с моками. БД-тестов нет — все тесты pure Python, не требуют запущенного postgres/redis.

### Структура

```
src/kufar_notifier_bot/
├── domain/                  # UserEntity, QueryEntity, KufarItemEntity, TierEntity
├── application/
│   ├── interfaces/          # Protocols: repos, UoW, kufar_api, cache, notifier
│   ├── dtos/                # DTO для пересечения слоёв
│   └── use_cases/           # CreateQuery, ParseQuery, RunUserParserCycle, …
├── infrastructures/
│   ├── db/                  # SQLAlchemy + Alembic + repos + UoW
│   ├── cache/               # Redis-кэш ad-details
│   └── http/                # KufarApiClient (curl_cffi)
├── presentation/
│   └── bot/                 # aiogram dispatcher, handlers, FSM, notifier, parser orchestrator
└── config/
    ├── ioc/                 # dishka providers
    └── settings.py          # pydantic-settings
```

### Миграции

```bash
make migration msg="add foo"   # создать новую миграцию (autogenerate)
make migrate                   # применить все pending
make migrate-current           # текущая версия
make migrate-history           # список всех
```

Миграции — простые SQL-операции через `op.add_column` / `op.create_index` / etc., без autogenerate-магии (надёжнее на проде).

## Лицензия

Личный pet-проект. Используй как хочешь.

# Трекер привычек — backend

Backend-часть SPA для трекера полезных привычек. Реализованы регистрация и JWT-авторизация, CRUD привычек,
публичные привычки, пагинация, отметка выполнения и напоминания в Telegram
по расписанию через Celery.

## Возможности

- Регистрация и авторизация по email (JWT: access + refresh).
- CRUD привычек: пользователь видит и меняет только свои привычки.
- Публичные привычки — доступны всем авторизованным пользователям только для чтения.
- Пагинация `limit`/`offset`, по 5 привычек на страницу по умолчанию.
- Валидация бизнес-правил привычек (см. раздел «Правила привычек»).
- Отметка выполнения привычки на текущую дату (одна запись в день).
- Напоминания в Telegram по расписанию: Celery Beat каждую минуту запускает
  диспетчер, Celery Worker отправляет сообщения.
- Документация API: Swagger UI и OpenAPI-схема.

## Стек

| Компонент | Технология |
|---|---|
| Язык | Python 3.14 |
| Web | Django 6.1, Django REST Framework 3.18 |
| БД | PostgreSQL |
| Очереди | Celery 5.7 + Redis |
| Авторизация | djangorestframework-simplejwt |
| Документация | drf-spectacular |
| Тесты | pytest, pytest-django, pytest-cov |
| Линтер | ruff |

## Структура проекта

```
config/          настройки, urls, celery
users/           кастомный User (email + telegram_id), регистрация, JWT
habits/          Habit, HabitCompletion, валидаторы, CRUD, пагинация
notifications/   Telegram-клиент и Celery-задачи
```

## Установка

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.template .env
```

Заполни `.env` (см. таблицу переменных ниже). Создание базы данных:

```bash
psql -U postgres -c "CREATE ROLE coursework4 LOGIN PASSWORD 'coursework4' CREATEDB;"
psql -U postgres -c "CREATE DATABASE coursework4 OWNER coursework4;"
```

Примени миграции и создай администратора:

```bash
python manage.py migrate
python manage.py createsuperuser
```

## Быстрый запуск через Docker

Вся инфраструктура описана в `docker-compose.yml`: PostgreSQL, Redis, Django
(Gunicorn), Celery Worker, Celery Beat и Nginx. Нужен только Docker с плагином
Compose — Python и базы локально не требуются.

```bash
cp .env.template .env
# при необходимости отредактируй .env
docker compose up --build
```

Сервис будет доступен на <http://localhost:8080>, Swagger —
<http://localhost:8080/api/docs/>, health-check — <http://localhost:8080/health/>.
Миграции и сборка статики выполняются автоматически при старте контейнера `web`.

Полезные команды:

```bash
docker compose logs -f web          # логи Django
docker compose exec web python manage.py createsuperuser
docker compose exec web python manage.py shell
docker compose down                 # остановить
docker compose down -v              # остановить и удалить данные БД/Redis
```

## Переменные окружения

| Переменная | Назначение |
|---|---|
| `SECRET_KEY` | секретный ключ Django (обязателен) |
| `DEBUG` | режим отладки (`True`/`False`) |
| `ALLOWED_HOSTS` | список хостов через запятую |
| `CSRF_TRUSTED_ORIGINS` | доверенные origin для CSRF (`http://153.51.162.200`) |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | подключение к PostgreSQL |
| `CELERY_BROKER_URL` | брокер Celery (Redis, например `redis://localhost:6379/0`) |
| `CELERY_RESULT_BACKEND` | backend результатов (`redis://localhost:6379/1`) |
| `TELEGRAM_BOT_TOKEN` | токен бота от @BotFather |
| `CORS_ALLOWED_ORIGINS` | origins фронтенда через запятую |
| `GUNICORN_WORKERS` | число процессов Gunicorn (для VPS с 2 ГБ RAM — 2) |

Шаблон со всеми переменными — `.env.template`.

## Запуск

```bash
redis-server                 # или: brew services start redis
python manage.py runserver
```

Celery (в отдельных терминалах):

```bash
celery -A config worker -l info
celery -A config beat -l info
```

## Telegram

1. Создай бота у **@BotFather** (`/newbot`) и получи токен.
2. Пропиши токен в `.env` → `TELEGRAM_BOT_TOKEN`.
3. Нажми **Start** в чате с ботом (бот не может писать первым).
4. Узнай `chat_id`: `https://api.telegram.org/bot<TOKEN>/getUpdates`.
5. Сохрани `chat_id` в профиле пользователя (`telegram_id`) — через API, админку
   или shell:

```bash
python manage.py shell -c "from users.models import User; u=User.objects.get(email='user@example.com'); u.telegram_id=<CHAT_ID>; u.save()"
```

Проверка отправки без Celery:

```bash
python manage.py shell -c "from notifications.telegram import send_message; print(send_message(<CHAT_ID>, 'Тест'))"
```

Дальше Beat раз в минуту запускает `dispatch_habit_reminders`: выбирает полезные
привычки, время которых совпало с текущей минутой и у которых подошёл срок по
`periodicity`, и ставит в очередь `send_habit_reminder`. При успешной отправке
обновляется `last_reminded_at`.

## API

Базовый URL: `/api/`. Для защищённых эндпоинтов нужен заголовок
`Authorization: Bearer <access>`.

| Метод | URL | Доступ | Описание |
|---|---|---|---|
| POST | `/api/users/register/` | без авторизации | регистрация |
| POST | `/api/users/token/` | без авторизации | получить access + refresh |
| POST | `/api/users/token/refresh/` | без авторизации | обновить access |
| GET | `/api/habits/` | только свои | список привычек (пагинация) |
| POST | `/api/habits/` | авторизован | создать привычку |
| GET | `/api/habits/{id}/` | только свои | получить привычку |
| PUT/PATCH | `/api/habits/{id}/` | только свои | изменить привычку |
| DELETE | `/api/habits/{id}/` | только свои | удалить привычку |
| GET | `/api/habits/public/` | авторизован | публичные привычки (read-only) |
| POST | `/api/habits/{id}/complete/` | только свои | отметить выполнение на сегодня |

Чужие привычки недоступны: возвращается `404`.

**Пагинация:** `?limit=5&offset=0`; ответ содержит `count`, `next`, `previous`,
`results`. По умолчанию 5 записей на страницу.

**Отметка выполнения:** первый вызов за день возвращает `201`, повторный — `200`
(запись не дублируется).

### Правила привычек

- нельзя одновременно указать `reward` и `linked_habit`;
- `duration` — от 1 до 120 секунд;
- `linked_habit` — только приятная привычка того же пользователя;
- у приятной привычки (`is_pleasant=true`) нет `reward` и `linked_habit`;
- `periodicity` — от 1 до 7 дней;
- привычку нельзя связать с самой собой.

## Документация

- Swagger UI: <http://localhost:8000/api/docs/>
- OpenAPI-схема: <http://localhost:8000/api/schema/>

## Тесты и покрытие

```bash
pytest --cov=. --cov-report=term-missing
```

Порог покрытия — 80% (`fail_under` в `pyproject.toml`); миграции, тесты и
служебные файлы в расчёт не входят.

## Качество кода

```bash
ruff check .
```

Настройки линтера — в `pyproject.toml` (PEP 8).

## CI/CD

В репозитории два workflow GitHub Actions:

| Workflow | Триггер | Шаги |
|---|---|---|
| `CI` (`.github/workflows/ci.yml`) | pull request в `main`/`develop`, push в feature-ветки | тесты и покрытие → ruff и `manage.py check` → сборка образа (без push) |
| `CD` (`.github/workflows/cd.yml`) | push в `main`/`develop`, ручной запуск | тесты и покрытие → ruff → сборка и push образа в GHCR → деплой на VPS |

Тесты запускаются на PostgreSQL 16 и Redis 7 (service-контейнеры). Образ
публикуется в `ghcr.io/alexcherch/coursework_4` с тегами `latest` и SHA коммита.

Порядок работы: изменения разрабатываются в feature-ветке, CI проверяет её при
push и в pull request в `develop`. После merge в `develop` (или `main`) CD
собирает образ, публикует его в GHCR и автоматически деплоит проект на сервер.

Для деплоя в настройках репозитория (Settings → Secrets and variables → Actions)
должны быть заданы секреты:

| Секрет | Назначение |
|---|---|
| `SSH_HOST` | IP или домен сервера (`153.51.162.200`) |
| `SSH_USER` | пользователь SSH (`cherch37`) |
| `SSH_PORT` | порт SSH (обычно `22`) |
| `SSH_PRIVATE_KEY` | приватный ключ деплоя (целиком, с BEGIN/END) |
| `PROD_ENV_FILE` | полное содержимое production `.env` |
| `GHCR_TOKEN` | GitHub PAT со scope `read:packages` для скачивания образа на сервере |

Публичный ключ деплоя добавляется в `~/.ssh/authorized_keys` пользователя на
сервере. Приватные ключи и пароли в репозиторий не коммитятся.

## Подготовка сервера

Сервер с Ubuntu/Debian, на котором деплой выполняется впервые:

```bash
# 1. Установить Docker и плагин Compose
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker "$USER"
# перелогиниться, чтобы применилась группа docker
docker --version && docker compose version

# 2. Открыть SSH и HTTP (443 — на случай перехода на HTTPS)
sudo ufw allow 22/tcp
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp

# 3. Создать каталог приложения
sudo mkdir -p /opt/coursework4/deploy
sudo chown -R "$USER":"$USER" /opt/coursework4
```

Доступ GitHub Actions по SSH:

```bash
# локально: добавить публичный ключ деплоя на сервер
ssh-copy-id -i ~/.ssh/coursework4_deploy.pub cherch37@153.51.162.200

# проверить вход
ssh -i ~/.ssh/coursework4_deploy cherch37@153.51.162.200 'docker ps'
```

Приватный ключ `~/.ssh/coursework4_deploy` целиком копируется в секрет
`SSH_PRIVATE_KEY`, пароль в чат и репозиторий не добавляется.

## Деплой на сервер

На сервере достаточно Docker и плагина Compose. Каталог приложения —
`/opt/coursework4`; CD сам копирует туда `docker-compose.prod.yml`,
`deploy/nginx.conf` и `.env`.

Production `.env` (`PROD_ENV_FILE`) должен содержать как минимум:

```dotenv
SECRET_KEY=<длинный случайный ключ>
DEBUG=False
# 127.0.0.1 нужен для healthcheck внутри контейнера
ALLOWED_HOSTS=153.51.162.200,127.0.0.1
CSRF_TRUSTED_ORIGINS=http://153.51.162.200

DB_NAME=coursework4
DB_USER=coursework4
DB_PASSWORD=<пароль БД>
DB_HOST=db
DB_PORT=5432

CELERY_BROKER_URL=redis://redis:6379/0
CELERY_RESULT_BACKEND=redis://redis:6379/1
TELEGRAM_BOT_TOKEN=<токен бота>
CORS_ALLOWED_ORIGINS=
GUNICORN_WORKERS=2
```

После каждого деплоя CD применяет миграции, перезапускает стек и проверяет
`/health/` и `/api/docs/`. Приложение доступно по адресу
<http://153.51.162.200>. Nginx слушает порт 80 и проксирует запросы в Gunicorn.

Проверка после деплоя:

```bash
curl -fsS http://153.51.162.200/health/          # {"status": "ok"}
curl -I http://153.51.162.200/api/docs/          # HTTP/1.1 200 OK
curl -I http://153.51.162.200/static/admin/css/base.css
# на сервере: все 6 сервисов должны быть Up/healthy
ssh -i ~/.ssh/coursework4_deploy cherch37@153.51.162.200 \
  'cd /opt/coursework4 && docker compose -f docker-compose.prod.yml ps'
```

Ручной перезапуск на сервере:

```bash
cd /opt/coursework4
docker compose -f docker-compose.prod.yml ps
docker compose -f docker-compose.prod.yml logs -f web
docker compose -f docker-compose.prod.yml up -d --remove-orphans
```

Откат на предыдущий образ:

```bash
cd /opt/coursework4
IMAGE_TAG=<предыдущий SHA> docker compose -f docker-compose.prod.yml up -d --remove-orphans
```

## Пример запроса

```bash
curl -X POST http://localhost:8000/api/users/register/ \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com", "password": "StrongPass123"}'

curl -X POST http://localhost:8000/api/habits/ \
  -H "Authorization: Bearer <ACCESS_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"place": "Дом", "time": "09:00", "action": "Зарядка", "duration": 60, "reward": "Кофе"}'
```

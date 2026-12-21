# Развёртывание Open_Ru_bot на Ubuntu 22.04/24.04

Практическое руководство по самостоятельному (self-hosted) развёртыванию Open_Ru_bot на
собственном VPS/VDS: сервер работает 24/7 без Electron, с HTTPS, аутентификацией,
резервным копированием, проверенным восстановлением и обновлением с откатом.
Подписка, лицензионный ключ и облако upstream не требуются.

## Три режима работы

| Режим | Что где работает | Как подключиться |
| --- | --- | --- |
| **Windows Desktop** | Приложение Electron и локальный сервер на компьютере | Обычный запуск приложения |
| **Standalone Ubuntu server** | Только сервер на Ubuntu 22.04/24.04 (Docker Compose или systemd), 24/7 без Electron | Браузер по `https://ваш.домен` |
| **Hybrid** | Сервер на Ubuntu, настольное приложение Windows — клиент | **＋ → Connect to another computer** или ссылка сопряжения |

Hybrid не требует отдельной установки: сервер выдаёт ссылку сопряжения
(`https://bot.example.ru/pair#code=…`), её вставляют в настольное приложение
(**＋ → Connect to another computer**) или открывают в браузере. Телефон
подключается по QR из той же ссылки. Данные и боты живут на сервере, приложение
Windows — только окно.

## Что понадобится

- VPS/VDS с Ubuntu **22.04** или **24.04** (x86-64 или arm64), 2 CPU, 4 ГБ ОЗУ
  (8 ГБ для сборки), 20+ ГБ диска.
- Публичный IPv4 и домен, A-запись которого указывает на этот адрес.
- Открытые порты **22**, **80**, **443**. Порты **8799** (веб-интерфейс, API,
  SSE/WebSocket) и **8800** (вебхуки) слушают только `127.0.0.1` — наружу их
  публиковать нельзя.
- Node 24+ и Python 3.12+ (для встроенных MCP-коннекторов). В Docker-варианте
  всё уже внутри образа, на хосте ставить не нужно.
- Российские хостинги — **HOSTKEY**, **Timeweb Cloud**, **Selectel**, **REG.RU**
  и другие: подойдёт обычный образ Ubuntu 22.04/24.04. Специальных агентов или
  привязки к провайдеру нет, все файлы развёртывания лежат в репозитории
  (`deploy/docker-compose.yml`, `deploy/Caddyfile`, `deploy/ubuntu/`).

Перед выбором варианта откройте 80/443 в панели хостинга и настройте A-запись
домена. Проверка: `getent hosts bot.example.ru` должен вернуть IP сервера.

## Вариант A. Docker Compose + Caddy (HTTPS автоматически)

Caddy в отдельном контейнере сам получает сертификат Let's Encrypt и проксирует
запросы к серверу через Unix-сокеты. Образ собирается из этого репозитория
(`Dockerfile`, стадия `server`): Node 24, веб-интерфейс, сервер и Python 3.12 с
MCP-коннекторами. Чужой образ из реестра не скачивается.

```sh
sudo apt-get update && sudo apt-get install -y git curl ca-certificates
# Docker Engine + плагин Compose (официальный скрипт Docker):
curl -fsSL https://get.docker.com | sudo sh
sudo docker compose version

sudo git clone https://github.com/pavelvladimirovich258614-sys/Open_Ru_bot.git /opt/open-ru-bot-src
cd /opt/open-ru-bot-src/deploy
cp .env.example .env
nano .env          # DOMAIN=bot.example.ru, при желании ENGINES, OMB_OFF_THE_GRID=1, OMB_SIGNIN_*
sudo docker compose up -d --build
sudo docker compose ps          # omb: healthy, caddy: running
```

Сертификат Caddy запрашивает сам, дайте ему минуту. Проверка:

```sh
curl -fsS https://bot.example.ru/api/health          # {"app":"openmausbot"}
curl -fsS https://bot.example.ru/.well-known/openmausbot/environment
```

`openmausbot` в ответе — внутренний идентификатор приложения (совместимость
протокола), видимое имя продукта — Open_Ru_bot.

Первое устройство (администратор):

```sh
cd /opt/open-ru-bot-src/deploy
sudo docker compose exec omb openmausbot pair --label "First admin"
```

Откройте напечатанную ссылку в браузере или вставьте её в настольное
приложение (**＋ → Connect to another computer**). Вход — только по коду
сопряжения; пароля нет.

Проверка MCP-коннекторов внутри контейнера (Python 3.12 и зависимости уже в
образе, переменные `OMB_MCP_CONNECTORS_SRC=/app/packages/mcp-connectors/src` и
`OMB_MCP_PYTHON=python3` заданы в образе):

```sh
sudo docker compose exec omb python3 -c "import fastmcp, httpx, mcp, pydantic, openrubot_mcp.runtime; print('MCP ok')"
sudo docker compose exec omb python3 --version       # Python 3.12.x
```

В интерфейсе коннекторы подключаются в **Плагины → MCP → Российские сервисы
(MCP)**: укажите токен в карточке сервиса (Telegram, MAX, VK, Битрикс24,
МойСклад, amoCRM, Яндекс Трекер/Диск/Метрика, ЮKassa, YCLIENTS).

Данные: том `openrubot_data` (имя проекта — `openrubot`, меняется через
`COMPOSE_PROJECT_NAME`), смонтирован в `/data`; `HOME=/data`, каталог данных —
`/data/.openrubot`. Настройки — в `deploy/.env`, сертификаты — в томе
`openrubot_caddy_data`.

Локальный вариант без домена — корневой `compose.yaml` (Caddy на
`http://localhost:8080`, для локальной проверки или LAN):

```sh
cd /opt/open-ru-bot-src && cp .env.example .env && sudo docker compose up -d --build
```

В Compose-варианте HTTPS терминирует именно Caddy из compose-файла: сервер
внутри контейнера слушает только loopback контейнера, поэтому публиковать его
порт для отдельного Nginx на хосте не нужно и не следует. Если нужен Nginx на
хосте — используйте systemd-вариант (раздел B) с
`deploy/ubuntu/nginx-open-ru-bot.conf`.

Обновление Docker-варианта: `git pull`, затем `sudo docker compose up -d --build`
(том данных сохраняется; перед обновлением сделайте резервную копию, см. ниже).
Откат: вернуть предыдущий коммит (`git checkout <commit>`) и пересобрать.

## Вариант B. systemd + Nginx (без Docker)

Сервер запускается от непривилегированного пользователя `openrubot`, код лежит в
неизменяемых релизах `/opt/open-rubot/releases/<id>` с симлинком
`/opt/open-rubot/current`, данные — в `/var/lib/open-ru-bot/data`
(`HOME=/var/lib/open-ru-bot`). Nginx терминирует HTTPS на 443 и проксирует на
`127.0.0.1:8799` и `127.0.0.1:8800`.

### 1. Подготовка Python 3.12 и Nginx

```sh
# Ubuntu 24.04:
sudo apt-get update
sudo apt-get install -y git curl ca-certificates nginx python3.12 python3.12-venv

# Ubuntu 22.04 (в системе Python 3.10, для MCP-коннекторов нужен 3.12):
sudo apt-get update
sudo apt-get install -y git curl ca-certificates nginx software-properties-common
sudo add-apt-repository -y ppa:deadsnakes/ppa
sudo apt-get update
sudo apt-get install -y python3.12 python3.12-venv
```

Скрипт установки сам поставит Node.js 24 (NodeSource), если его нет или версия
старше 24, и `pnpm`; Python 3.12 он не устанавливает — команды выше даны заранее.

### 2. Установка сервиса

```sh
sudo git clone https://github.com/pavelvladimirovich258614-sys/Open_Ru_bot.git /opt/open-ru-bot-src
cd /opt/open-ru-bot-src
sudo bash deploy/ubuntu/install-systemd.sh
```

`bash` перед именем скрипта не зависит от бита выполнения после копирования
репозитория; установленные в `/opt/open-rubot/bin/` скрипты уже исполняемые.

Что делает `install-systemd.sh`:

- собирает `dist/` (веб-интерфейс) и `dist-server/` (сервер) из репозитория
  (`pnpm install --frozen-lockfile && pnpm build && pnpm build:server`);
- создаёт релиз в `/opt/open-rubot/releases/<UTC-время>-<commit>`: `dist/`,
  `dist-server/`, `skills/`, `packages/mcp-connectors/` и виртуальное окружение
  `.venv` с Python 3.12 и зависимостями из `packages/mcp-connectors/pyproject.toml`
  (fastmcp, httpx, mcp, pydantic);
- создаёт системного пользователя `openrubot`, каталоги `/var/lib/open-ru-bot`
  (HOME) и `/var/lib/open-ru-bot/data` (права 700);
- ставит `/etc/systemd/system/open-ru-bot.service`, `/etc/open-rubot/server.env`
  (640 root:openrubot, только если файла ещё нет) и скрипты в
  `/opt/open-rubot/bin/`;
- переключает симлинк `/opt/open-rubot/current`, включает и запускает
  `open-ru-bot.service`, ждёт `http://127.0.0.1:8799/api/health`.

Повторный запуск создаёт новый релиз и переключает на него (данные и
`/etc/open-rubot/server.env` не трогаются; перед переключением снимается
резервная копия).

### 3. Настройки сервера

Отредактируйте `/etc/open-rubot/server.env` (пример —
`deploy/ubuntu/server.env.example`):

```ini
OMB_PUBLIC_URL=https://bot.example.ru
OMB_WEBHOOK_PUBLIC_URL=https://bot.example.ru
OMB_SERVER_NAME=open-ru-bot
OMB_OFF_THE_GRID=1
```

```sh
sudo systemctl restart open-ru-bot
sudo systemctl status open-ru-bot
sudo journalctl -u open-ru-bot -f
```

Переменные окружения юнита (значения по умолчанию):

| Переменная | Значение | Назначение |
| --- | --- | --- |
| `HOME` | `/var/lib/open-ru-bot` | домашний каталог службы (логины движков) |
| `OMB_DATA_DIR` | `/var/lib/open-ru-bot/data` | данные Open_Ru_bot (`~/.openrubot` в Docker: `/data/.openrubot`) |
| `OMB_STATIC_DIR` | `/opt/open-rubot/current/dist` | веб-интерфейс |
| `OMB_SKILLS_DIR` | `/opt/open-rubot/current/skills` | встроенные навыки |
| `OMB_PORT` | `8799` | HTTP/API/SSE/WebSocket, только `127.0.0.1` |
| `OMB_WEBHOOK_PORT` | `8800` | приём вебхуков, только `127.0.0.1` |
| `OMB_MCP_CONNECTORS_SRC` | `/opt/open-rubot/current/packages/mcp-connectors/src` | исходники встроенных MCP-коннекторов |
| `OMB_MCP_PYTHON` | `/opt/open-rubot/current/.venv/bin/python` | интерпретатор Python 3.12 для коннекторов |
| `OMB_PUBLIC_URL` | задаётся в `server.env` | публичный HTTPS-адрес для ссылок сопряжения и вебхуков |
| `OMB_WEBHOOK_PUBLIC_URL` | задаётся в `server.env` | базовый адрес вебхуков (обычно совпадает с публичным) |
| `OMB_SERVER_NAME` | `open-ru-bot` | имя сервера в приложении |
| `OMB_OFF_THE_GRID` | `1` (рекомендуется) | запрет телеметрии, аналитики и check-in |
| `OMB_SIGNIN_EMAILS` / `OMB_SIGNIN_MEMBER_EMAILS` | пусто | списки входа по e-mail (администраторы / только чат) |
| `OMB_SIGNIN_SMTP_URL` / `OMB_SIGNIN_SMTP_FROM` | пусто | свой SMTP для кодов входа |
| `OMB_MAX_WORKSPACE_BOTS` | 100 | максимум ботов в рабочем пространстве (до 10000) |
| `OMB_LOOPBACK_TRUST` | `owner` | `service` — не считать локальные shell-вызовы владельцем (общий сервер) |

Проверка MCP-коннекторов в systemd-варианте:

```sh
sudo -u openrubot /opt/open-rubot/current/.venv/bin/python -c \
  "import fastmcp, httpx, mcp, pydantic, openrubot_mcp.runtime; print('MCP ok')"
ls /opt/open-rubot/current/packages/mcp-connectors/src/openrubot_mcp
```

### 4. Nginx и HTTPS (certbot)

Сначала получите сертификат (порт 80 обслуживает стандартная страница nginx):

```sh
sudo apt-get install -y certbot
sudo certbot certonly --webroot -w /var/www/html -d bot.example.ru \
  --email you@example.ru --agree-tos --no-eff-email \
  --deploy-hook "systemctl reload nginx"
```

Затем установите конфиг из репозитория (замените домен на свой):

```sh
sudo cp /opt/open-ru-bot-src/deploy/ubuntu/nginx-open-ru-bot.conf /etc/nginx/sites-available/open-ru-bot
sudo sed -i 's/bot\.example\.ru/ВАШ_ДОМЕН/g' /etc/nginx/sites-available/open-ru-bot
sudo ln -sf /etc/nginx/sites-available/open-ru-bot /etc/nginx/sites-enabled/open-ru-bot
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t && sudo systemctl reload nginx
```

Конфиг уже учитывает обязательные правила для обратного прокси: передаёт
настоящий `Host`, `X-Forwarded-Proto`, перезаписывает `X-Forwarded-For`
(клиент не может подменить адрес для блокировки перебора кодов), отключает
буферизацию SSE (`proxy_buffering off`) и поддерживает WebSocket-обновления,
разрешает вложения до 100 МБ (`client_max_body_size 110m`), отправляет
`/hooks/*` на `127.0.0.1:8800`, остальное — на `127.0.0.1:8799`. Никогда не
переписывайте `Host` на `127.0.0.1`.

Альтернатива — Caddy на хосте (сам получает сертификат):

```sh
sudo cp /opt/open-ru-bot-src/deploy/ubuntu/Caddyfile /etc/caddy/Caddyfile
sudo sed -i 's/bot\.example\.ru/ВАШ_ДОМЕН/g' /etc/caddy/Caddyfile
sudo systemctl reload caddy
```

Проверка после настройки прокси:

```sh
curl -fsS https://bot.example.ru/api/health
curl -fsS https://bot.example.ru/.well-known/openmausbot/environment
```

### 5. Первое сопряжение и вход

```sh
sudo -u openrubot env HOME=/var/lib/open-ru-bot OMB_DATA_DIR=/var/lib/open-ru-bot/data \
  node /opt/open-rubot/current/dist-server/openmausbot.js pair --label "First admin"
```

Скопируйте ссылку `https://bot.example.ru/pair#code=…` в браузер или в
настольное приложение (**＋ → Connect to another computer**). Код одноразовый,
живёт 10 минут (`--ttl 24h` — до суток), после пяти ошибок подряд адрес
блокируется на 5 минут. Для телефона: `pair --phone` (только чат и
подтверждения). Управление устройствами: `openmausbot devices`,
`openmausbot devices revoke ID` (запускать так же через `sudo -u openrubot env …`).

Движки (Claude, Codex и др.) входа требуют один раз от имени службы, например:

```sh
sudo -u openrubot -H env HOME=/var/lib/open-ru-bot PATH=/usr/local/bin:/usr/bin:/bin codex login --device-auth
```

Либо установите движок из **Настройки → AI → Провайдеры** в интерфейсе; логины
движков сохраняются в `/var/lib/open-ru-bot`.

### 6. Управление службой

```sh
sudo systemctl status open-ru-bot
sudo systemctl restart open-ru-bot
sudo journalctl -u open-ru-bot -f
```

Код выхода `78` означает, что сервер просит выбрать восстановление данных; юнит
не перезапускается по кругу (`RestartPreventExitStatus=78`), команду выбора
печатает журнал.

## Аутентификация и HTTPS

- **Сопряжение — это вход.** Пароля нет; устройство один раз сопрягается по
  одноразовому коду и получает сессию на 30 дней (продлевается при
  использовании, максимум 180 дней, отзывается в любой момент). Cookie сессии
  помечается `Secure` — не публикуйте сервер по открытому HTTP.
- **Вход по e-mail** (для команды): `OMB_SIGNIN_EMAILS` (администраторы) и
  `OMB_SIGNIN_MEMBER_EMAILS` (только чат). Чтобы коды не ходили через внешний
  сервис аккаунтов, задайте собственный SMTP: `OMB_SIGNIN_SMTP_URL` и
  `OMB_SIGNIN_SMTP_FROM`. Без SMTP вход по коду сопряжения работает полностью
  автономно.
- **Loopback-доверие.** Сервер слушает только `127.0.0.1` и считает локальные
  запросы владельцем компьютера. Любой запрос с заголовками прокси
  (`X-Forwarded-*`) считается удалённым и требует сессии. Боты выполняются от
  того же пользователя `openrubot`, поэтому их shell — тоже локальный вызов.
  Для общего сервера с несколькими людьми включите `OMB_LOOPBACK_TRUST=service`
  (подробнее — `docs/self-hosting.md`, раздел «Loopback trust»).
- **HTTPS обязателен** для публичного адреса: Let's Encrypt через certbot или
  Caddy (автоматически), либо собственный сертификат — замените пути
  `ssl_certificate`/`ssl_certificate_key` в конфиге Nginx.
- **Файрвол** (`ufw`):

  ```sh
  sudo ufw allow OpenSSH
  sudo ufw allow 80/tcp
  sudo ufw allow 443/tcp
  sudo ufw enable
  sudo ufw status verbose
  ```

  Те же правила — в панели хостинга. Порты 8799 и 8800 наружу не открывайте.
- **Песочница ботов (по желанию).** Для systemd-варианта: установите
  `bubblewrap` и `socat`, добавьте `OMB_BOT_BOX=1` в `/etc/open-rubot/server.env`
  и перезапустите службу — команды ботов будут выполняться в отдельных
  пространствах имён. В Docker-образе (`OMB_SERVER_IMAGE=1`) сервер пробует
  песочницу сам.

## Публикация без домена / за другим прокси

Если сервер стоит за балансировщиком или CDN, передавайте настоящий `Host` и
`X-Forwarded-Proto`, перезаписывайте `X-Forwarded-For`, не буферизуйте SSE, а в
`OMB_PUBLIC_URL` укажите внешний HTTPS-адрес. Правила те же, что в
`docs/self-hosting.md` («Putting a proxy in front»). Пути к сертификатам в
примерах — стандартные пути Let's Encrypt; при использовании своего
сертификата укажите свои.

## Данные: где что лежит

| | Docker Compose | systemd |
| --- | --- | --- |
| Код | образ `openrubot:local` (сборка из репозитория) | `/opt/open-rubot/releases/<id>`, ссылка `/opt/open-rubot/current` |
| Данные | том `openrubot_data` → `/data/.openrubot` | `/var/lib/open-ru-bot/data` |
| HOME (логины движков) | `/data` (тот же том) | `/var/lib/open-ru-bot` |
| Настройки | `deploy/.env` | `/etc/open-rubot/server.env` |
| Сертификаты | том `deploy_caddy_data` | `/etc/letsencrypt/live/ВАШ_ДОМЕН` |
| Резервные копии | каталог `deploy/backups/` (вручную) | `/var/backups/open-ru-bot/` |
| Скрипты | `deploy/` репозитория | `/opt/open-rubot/bin/` |

В каталоге данных лежат `messages.db` (SQLite), `config.json`, `sessions.json`,
`attachments/`, `bots/`, `workspaces/` и другие файлы. Копируйте их только при
остановленной службе (или используйте `backup.sh`) — так копия SQLite
согласована.

## Резервное копирование и проверенное восстановление

### systemd

```sh
sudo /opt/open-rubot/bin/backup.sh
# или из репозитория: sudo bash /opt/open-ru-bot-src/deploy/ubuntu/backup.sh
```

`backup.sh` останавливает `open-ru-bot` на время архивации, сразу запускает его
снова, затем проверяет архив: `gzip -t`, список `tar`, наличие каталога
`data/`, `sha256`-сумму и `PRAGMA integrity_check` для `messages.db`. Архив
`/var/backups/open-ru-bot/open-rubot-data-<UTC>.tar.gz` (права 600, каталог 700)
и файл `.sha256` создаются рядом; последняя строка вывода —
`ARCHIVE=/путь/к/архиву` (её удобно забирать в скриптах). Старые копии
ротируются (`--keep 14` по умолчанию). Копия содержит чаты, ключи и сессии —
храните её приватно и увозите за пределы сервера.

Восстановление:

```sh
sudo /opt/open-rubot/bin/restore.sh /var/backups/open-ru-bot/open-rubot-data-20261221T030000Z.tar.gz
# без вопросов: --yes ; без запуска службы: --no-start ; другой каталог: --data-dir DIR
```

`restore.sh` до изменения живых данных проверяет `.sha256` (если есть),
целостность gzip/tar, наличие `data/` и SQLite; затем останавливает службу,
переименовывает текущие данные в `data.before-restore-<UTC>` (страховочная
копия), ставит данные из архива, запускает службу и ждёт `/api/health`. Если
сервер не поднялся, страховая копия возвращается на место автоматически. После
успешной проверки старую копию можно удалить вручную
(`sudo rm -rf /var/lib/open-ru-bot/data.before-restore-…`).

Ручная проверка архива без восстановления:

```sh
gzip -t open-rubot-data-….tar.gz
tar -tzf open-rubot-data-….tar.gz | head
(cd /var/backups/open-ru-bot && sha256sum -c open-rubot-data-….tar.gz.sha256)
mkdir /tmp/check && tar -xzf open-rubot-data-….tar.gz -C /tmp/check
python3 -c "import sqlite3;print(sqlite3.connect('/tmp/check/data/messages.db').execute('PRAGMA integrity_check').fetchone()[0])"
```

### Docker Compose

Том данных по умолчанию — `openrubot_data` (проверьте:
`sudo docker volume ls | grep openrubot`). Копия при остановленном проекте:

```sh
cd /opt/open-ru-bot-src/deploy
sudo docker compose stop
sudo sh -c 'umask 077; mkdir -p backups; f="backups/open-rubot-data-$(date -u +%Y%m%dT%H%M%SZ).tar.gz"; docker run --rm -v openrubot_data:/data:ro -v "$PWD/backups":/backup alpine tar czf "/backup/$(basename "$f")" -C /data . && chmod 600 "$f" && sha256sum "$f" > "$f.sha256"'
sudo docker compose start
```

Проверенная распаковка (в отдельный каталог) и восстановление:

```sh
cd /opt/open-ru-bot-src/deploy
mkdir -p /tmp/open-rubot-verify && tar -xzf backups/open-rubot-data-….tar.gz -C /tmp/open-rubot-verify
python3 - <<'PY'
import sqlite3
db = sqlite3.connect("/tmp/open-rubot-verify/.openrubot/messages.db")
print(db.execute("PRAGMA integrity_check").fetchone()[0])
PY
rm -rf /tmp/open-rubot-verify

sudo docker compose stop
sudo sh -c 'set -e; rm -rf data.before-restore; docker run --rm -v openrubot_data:/data -v "$PWD/backups":/backup:ro alpine sh -c "rm -rf /data/.openrubot.before-restore && mv /data/.openrubot /data/.openrubot.before-restore && tar -xzf /backup/open-rubot-data-….tar.gz -C /data"'
sudo docker compose start
```

В контейнере данные лежат в `/data/.openrubot`, поэтому перенос тома — это
резервное копирование и восстановление всего `/data`. После успешного старта
удалите `/data/.openrubot.before-restore` внутри тома.

## Обновление и откат

### systemd (рекомендуется)

```sh
cd /opt/open-ru-bot-src
sudo git pull --ff-only
sudo bash deploy/ubuntu/update.sh            # или /opt/open-rubot/bin/update.sh --source /opt/open-ru-bot-src
sudo /opt/open-rubot/bin/update.sh --status  # текущий релиз, состояние, /api/health
```

`update.sh`:

1. собирает `dist/` и `dist-server/` (`--skip-build` — использовать уже
   собранные);
2. создаёт новый релиз в `/opt/open-rubot/releases/<id>` с собственным `.venv`;
3. вызывает `backup.sh` и проверяет контрольную сумму резервной копии;
4. останавливает службу, атомарно переключает симлинк `/opt/open-rubot/current`
   и запускает её;
5. ждёт `/api/health` и активный статус службы (`HEALTH_TIMEOUT`, по умолчанию
   120 с);
6. **если новая версия не здорова** — автоматически возвращает предыдущий релиз
   и данные из резервной копии, запускает службу и завершается с ошибкой.
   Данные неудачной версии сохраняются в
   `data.before-failed-update-<UTC>`.

Состояние последнего обновления (предыдущий релиз, путь к копии, дата) хранится
в `/var/lib/open-rubot-update/update-state.env` (владелец root, 600 — служба не
может его подменить).

Откат вручную (если новая версия прошла health-check, но позже выявилась
проблема):

```sh
sudo /opt/open-rubot/bin/update.sh --rollback          # спросит подтверждение
sudo /opt/open-rubot/bin/update.sh --rollback --yes    # без вопроса
```

Откат возвращает предыдущий релиз **и** данные из копии, снятой перед
обновлением; текущие данные сохраняются в `data.before-rollback-<UTC>`.
Старые релизы (текущий, предыдущий и два более старых) не удаляются.

### Docker

```sh
cd /opt/open-ru-bot-src && sudo git pull --ff-only && cd deploy
sudo docker compose up -d --build
```

Перед обновлением сделайте резервную копию (раздел выше). Откат — вернуть
предыдущий коммит (`git checkout <commit>`) и пересобрать. Не откатывайте код на
более старую версию, если данные уже записаны новой: формы данных совместимы в
пределах 90 дней (см. `docs/deploy-vps.md`, «How far behind»); при сомнениях
восстанавливайте данные из копии.

Скрипты upstream `deploy/install.sh`, `deploy/update.sh`, `deploy/update-runner.sh`
в этой редакции не используются: они рассчитаны на облако и реестр upstream
(`ghcr.io/milind-soni/openmausbot`). Используйте `deploy/ubuntu/` или
`deploy/docker-compose.yml`.

## Российские хостинги

| Хостинг | Что выбрать | Примечания |
| --- | --- | --- |
| **HOSTKEY** | VPS/VDS, Ubuntu 24.04 (или 22.04) | A-запись домена, порты 80/443 в панели |
| **Timeweb Cloud** | облачный сервер, Ubuntu 24.04 | публичный IPv4, группа правил файрвола 22/80/443 |
| **Selectel** | облачный сервер, Ubuntu 24.04 | публичный IP, security group 22/80/443 |
| **REG.RU** | VPS, Ubuntu 24.04 | A-запись через DNS-панель REG.RU |

Общий порядок для любого провайдера: создать сервер с Ubuntu 22.04/24.04
(x86-64), добавить SSH-ключ, направить A-запись домена на публичный IP, открыть
в файрволе хостинга только 22, 80, 443, затем выполнить раздел «Вариант A» или
«Вариант B». Let's Encrypt проверяет домен по HTTP (порт 80) — если провайдер
закрывает 80, используйте DNS-проверку certbot или Caddy с DNS-плагином.
Никаких фирменных агентов хостинга не требуется; перенос на другого
провайдера — это копия данных (backup/restore) и повторный запуск установки.

## Известные ограничения

- В среде разработки, где готовилось это руководство, **Docker-демон не
  запущен**, а доступа к реальному VPS нет: `Dockerfile` и compose-файлы
  проверены статически (`docker compose config`, тесты `scripts/docker-image.test.ts`,
  `scripts/deploy-ubuntu.test.ts`), `backup.sh`/`restore.sh` проверялись только ручным прогоном на временных синтетических данных (автоматизированного теста backup/restore нет). Сборка образа, запуск контейнеров, HTTPS через
  certbot/Caddy и работа systemd-юнита на живой Ubuntu 22.04/24.04 **не
  проверялись**; выполните проверку на тестовом VPS до переноса рабочих данных.
- Движки (Claude, Codex и др.) требуют входа от имени пользователя службы
  (`openrubot`); без входа бот отвечает, что движок не авторизован.
- Встроенные MCP-коннекторы требуют Python 3.12+: на Ubuntu 22.04 его нужно
  поставить заранее (PPA deadsnakes, см. выше). Без него `install-systemd.sh`
  остановится с подсказкой.
- В Docker-варианте сборка образа требует ~6 ГБ памяти; на сервере с 4 ГБ
  добавьте swap или собирайте образ на машине с большей памятью.
- systemd-юнит рассчитан на путь `/opt/open-rubot` и пользователя `openrubot`;
  при изменении путей поправьте юнит и передавайте `DATA_DIR=…` скриптам
  `backup.sh`, `restore.sh`, `update.sh`.
- Вход по e-mail без собственного SMTP использует внешний сервис аккаунтов;
  для полной автономности задайте `OMB_SIGNIN_SMTP_URL` или пользуйтесь только
  кодами сопряжения.
- `deploy/install.sh`, `deploy/update.sh`, `deploy/podman/`, `deploy/fly/`
  относятся к upstream-развёртыванию и в этой редакции не сопровождаются.

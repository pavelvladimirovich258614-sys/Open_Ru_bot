# Развёртывание на сервере

Полное руководство с точными командами: [`docs/deployment-ubuntu.md`](../docs/deployment-ubuntu.md).

## Три режима работы

1. **Windows Desktop** — приложение Electron с локальным сервером на компьютере.
2. **Standalone Ubuntu server (24/7 без Electron)** — Ubuntu 22.04/24.04, свой домен,
   HTTPS, аутентификация, бэкапы и обновления. Два равноценных варианта:
   - **Docker Compose + Caddy** — `deploy/docker-compose.yml` и `deploy/Caddyfile`
     (Caddy сам получает сертификат; образ собирается из этого репозитория,
     `Dockerfile` → стадия `server`, без чужих образов из реестра);
   - **systemd + Nginx (или Caddy)** — `deploy/ubuntu/`: `install-systemd.sh`,
     `open-ru-bot.service`, `nginx-open-ru-bot.conf`/`Caddyfile`, `backup.sh`,
     `restore.sh`, `update.sh`.
3. **Hybrid** — сервер на Ubuntu, настольное приложение Windows подключается к нему
   как клиент: **＋ → Connect to another computer** или ссылка сопряжения
   `https://bot.example.ru/pair#code=…`.

Лицензионный ключ, подписка и облако upstream не нужны. Локальная проверка без
домена — корневой `compose.yaml` (Caddy на `http://localhost:8080`).

## Что важно знать

- **Прежде чем заявлять, что изменение сервера или беседы работает, следуйте
  [`docs/verification/README.md`](../docs/verification/README.md).** Всегда
  запускайте изолированную фикстуру; никогда не проверяйте мутации на рабочем
  приложении или данных пользователя.
- Сервер слушает только `127.0.0.1:8799` (веб/API/SSE/WebSocket) и
  `127.0.0.1:8800` (вебхуки). Наружу открывайте только 22, 80 и 443 (Nginx/Caddy).
- Данные: `~/.openrubot`; в Docker — том данных в `/data/.openrubot`
  (`HOME=/data`); в systemd — `/var/lib/open-ru-bot/data`
  (`HOME=/var/lib/open-ru-bot`). Миграция со старого каталога безопасна и
  обратима (см. «Установка и запуск»).
- Встроенные MCP-коннекторы (Telegram, MAX, VK, Битрикс24, МойСклад, amoCRM,
  Яндекс Трекер/Диск/Метрика, ЮKassa, YCLIENTS) работают и на сервере: в
  Docker-образе есть Python 3.12 и зависимости, в systemd — `.venv` релиза;
  серверу передаются `OMB_MCP_CONNECTORS_SRC` и `OMB_MCP_PYTHON`.
- Аутентификация — сопряжение устройств (одноразовый код, сессия 30 дней) или
  вход по e-mail со своим SMTP (`OMB_SIGNIN_EMAILS`, `OMB_SIGNIN_SMTP_URL`).
  Cookie сессии `Secure`: публичный HTTP не используется.
- Бэкап: `sudo /opt/open-rubot/bin/backup.sh` — архив с проверкой SHA-256, tar и
  `PRAGMA integrity_check`. Восстановление: `sudo /opt/open-rubot/bin/restore.sh
  АРХИВ` — проверка архива до записи, страховая копия текущих данных,
  автозапуск и откат при неудачном старте.
- Обновление: `sudo /opt/open-rubot/bin/update.sh` (или из репозитория
  `sudo bash deploy/ubuntu/update.sh`) — сборка, бэкап, атомарное переключение
  релиза, проверка `/api/health` и автоматический откат кода и данных при
  ошибке. Ручной откат: `--rollback`.
- Российские хостинги: **HOSTKEY**, **Timeweb Cloud**, **Selectel**, **REG.RU** и
  другие — обычный образ Ubuntu 22.04/24.04, без привязки к провайдеру.

## Известные ограничения

- В среде подготовки Docker-демон не запущен, доступа к VPS нет: Dockerfile и
  compose проверены статически (`docker compose config`, тесты), скрипты
  `backup.sh`/`restore.sh` — на синтетических данных; сборка контейнеров,
  HTTPS через certbot/Caddy и systemd на живой Ubuntu 22.04/24.04 не проверялись.
- На Ubuntu 22.04 для MCP-коннекторов нужен Python 3.12 (PPA deadsnakes).
- Скрипты upstream `deploy/install.sh`, `deploy/update.sh`, `deploy/update-runner.sh`
  и `deploy/podman/`, `deploy/fly/` относятся к upstream-облаку и в этой
  редакции не сопровождаются.

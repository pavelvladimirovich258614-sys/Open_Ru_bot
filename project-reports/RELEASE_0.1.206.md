# Релизный кандидат Open_Ru_bot 0.1.206 (pre-release, без публикации)

Дата: 2026-12-21. Ветка `main`. Актуальный код: см. `project-reports/SESSION_2026-12-21.md` (продолжение).
Статус: **артефакты собраны и проверены локально; НЕ опубликованы** — публикация только после команды владельца.

## Артефакты (`D:\AI\OpenMausBot-RU\release`)

| Файл | Размер, байт | SHA-256 |
|---|---:|---|
| `Open_Ru_bot-0.1.206-setup.exe` | 310 098 277 | `97ef8e3fb27da7edb04cc3a82e7e1fe26e77f65df1c2a8e988026923124e3ffe` |
| `Open_Ru_bot-0.1.206-x64.zip` | 421 098 816 | `3e5c089f6b3069a7dd0192a1323c2681a7b69b1feb3f92208ef6f4b79fd76f5d` |
| `Open_Ru_bot-0.1.206-setup.exe.blockmap` | 314 492 | `bf42bcbc15e56c348e2b5e60b2aa445b30a72f85aada583d61fe308150c9fced` |
| `latest.yml` | 357 | `298045eb70a6a68ae845d386ade5aac1754b1bf6514169deb03afa0aed586fb9` |

- Подпись: `Get-AuthenticodeSignature` → `NotSigned` (сертификат не приобретался; отсутствие подписи указано в README).
- Установщик: NSIS assisted per-user (`oneClick: false`, `allowToChangeInstallationDirectory: true`, `perMachine: false`, `deleteAppDataOnUninstall: false`), имя артефакта `Open_Ru_bot-0.1.206-setup.exe`.
- Внутри поставки: `resources/mcp-python/python.exe` (Python 3.12 + fastmcp/mcp/httpx/pydantic), `resources/mcp-connectors/openrubot_mcp` (11 коннекторов), `resources/server`, `resources/browser-engine` (Chromium + agent-browser), `resources/cloudflared`, `resources/duckdb`, `resources/cua-*`, `resources/companion`.
- Лог сборки: `D:\AI\tmp\package-win2.log` (EXIT=0).

## Проверка чистой установки и работы (2026-12-21)

1. Silent install в изолированный каталог на D: `Open_Ru_bot-0.1.206-setup.exe /S /D=D:\AI\tmp\OpenRuBot-install-test` → exit 0, 7 889 файлов (≈70 с из-за распаковки 7z).
2. Встроенный Python в чистом окружении (`env -i`, без PATH/PYTHONPATH на репозиторий, `PYTHONNOUSERSITE=1`): `python.exe -c "import openrubot_mcp.telegram.server, ..."` → успешно, `fastmcp 3.2.0`.
3. Запуск установленного серверного бандла `resources/server/index.js` с `OMB_DATA_DIR=D:\AI\tmp\openrubot-installed-data`, `OMB_RESOURCES_PATH=…\resources`:
   - `GET /api/health` → `{"app":"openmausbot","version":"0.1.206",...}` (внутренний app id сохранён).
   - `POST /api/mcp/connectors {"id":"telegram","env":{"TELEGRAM_BOT_TOKEN":"…"}}` → сервер создал stdio-сервер с командой `…\resources\mcp-python\python.exe -m openrubot_mcp.telegram`, в ответе только `envKeys` (сам токен не возвращается).
   - `POST /api/mcp/servers/openrubot-telegram/test` → `{ok:true, tools:[4 инструмента telegram_*]}` (токен не использовался для сетевых вызовов — клиент ленивый).
   - `PATCH enabled:true`; перезапуск процесса сервера с тем же `OMB_DATA_DIR` → сервер `openrubot-telegram` остался `enabled:true`, повторный `test` → `ok:true` (сохранение настроек подтверждено).
4. Удаление тестовой установки: `Uninstall Open_Ru_bot.exe /S` → exit 0; временный каталог удалён.

## Как установить на диск D

```powershell
# Обычный запуск: в установщике выбрать папку, например D:\Apps\Open_Ru_bot
.\Open_Ru_bot-0.1.206-setup.exe

# Тихая установка в выбранный каталог на D:
.\Open_Ru_bot-0.1.206-setup.exe /S /D=D:\Apps\Open_Ru_bot
```
Данные приложения: `%APPDATA%\Open_Ru_bot` (Electron userData) и `%USERPROFILE%\.openrubot` (серверные данные); при первом запуске выполняется безопасная миграция из `AgentSfera`/`OpenMausBot` и `.agentsfera`/`.openmausbot`.

## Как запустить сервер (после установки / из репозитория)

```powershell
# Сервер из установленного приложения (без GUI):
$env:OMB_DATA_DIR="D:\OpenRuBotData"; $env:OMB_PORT="8799"; $env:OMB_WEBHOOK_PORT="8800"
$env:OMB_RESOURCES_PATH="D:\Apps\Open_Ru_bot\resources"
node "D:\Apps\Open_Ru_bot\resources\server\index.js"
```
Для self-hosted Ubuntu/Docker см. `docs/deployment-ubuntu.md` и `deploy/ubuntu/*` (Docker-демон и VPS в этой среде недоступны — сборка/запуск контейнера и systemd на реальной ОС **не проверены**).

## Что НЕ проверено / ограничения

- Установка через GUI-мастер (выбор папки мышью) не выполнялась — проверена тихая установка с `/D=`; NSIS-параметры выставлены в конфигурации.
- Визуальный запуск Electron-окна и подключение коннектора к реальному сервису — не выполнялись (нет ключей/GUI-прогона).
- Автообновление через `latest.yml` не проверялось; релиз на GitHub не опубликован.
- Docker build/container run, Ubuntu systemd/Nginx/Caddy/HTTPS, backup/restore на реальном хосте — BLOCKED/NOT RUN.
- Живые проверки 8 российских провайдеров и GigaChat — NOT RUN (нет ключей).
- Реальная подпись кода отсутствует; SmartScreen может предупреждать.

## Следующий шаг

1. Владелец: проверить артефакты и дать команду на публикацию релиза (загрузить `setup.exe`, `blockmap`, `latest.yml`, zip в GitHub Release) после GUI-smoke на машине с дисплеем.
2. Отдельно: Docker/VPS smoke, живые ключи провайдеров, перенос остальных upstream-патчей, первая страница Wiki.

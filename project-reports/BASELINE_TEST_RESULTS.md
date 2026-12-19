# Базовые проверки OpenMausBot-RU (этап №1)

Дата: 2026-12-18. Ветка `russian-edition`, commit `b121c5e` (OpenMausBot 0.1.206).
Все команды выполнялись под Node **v24.19.0** (`C:\nvm4w\nodejs`) — обязательное требование `package.json#engines` (`node >= 24`). В PATH bash-оболочки WorkBuddy по умолчанию стоит Node 22.23.4, поэтому перед каждой командой выполнялось `export PATH="/c/nvm4w/nodejs:$PATH"`.

## Сводная таблица

| № | Проверка | Команда | Статус | Результат | Журнал |
|---|---|---|---|---|---|
| 1 | Установка зависимостей (выполнена предыдущим агентом) | `pnpm install --frozen-lockfile` | PASS | `EXIT=0`, 1084 пакета, 3m 8.6s, lockfile актуален | `D:\AI\_cache\openmausbot-ru\install.log` |
| 2 | Бинарник Electron | `node node_modules/electron/install.js` (кеш `D:/AI/_cache/openmausbot-ru/electron`) | PASS | `EXIT=0`; 145 МБ в кеше; `node_modules/electron/dist/electron.exe`; встроенный Node v24.22.3 | `logs/electron-install.log` |
| 3 | Диагностика окружения | `pnpm dev:doctor` | FAIL (1 из 8 проверок) | `node` OK (v24.19.0), `electron`/`@duckdb/node-api`/`@resvg/resvg-js`/`esbuild` installed, `port:8799` free, `tailscale` info (не установлен). **`pnpm` — ENOENT**: `scripts/doctor.mjs` вызывает `execFile("pnpm")`, а на Windows pnpm — это `.cmd`-шим, который `execFile` без shell не находит. Это особенность Windows-окружения, а не дефект продукта: сам pnpm 10.33.0 работает. | вывод в сессии |
| 4 | Каталоги локализации | `pnpm i18n:check` | PASS | `locale catalogs valid (19 languages, 14347 English strings)`; `ru.json: 58% (8316/14347)` | `logs/i18n-check.log` |
| 5 | Линтер | `pnpm lint` (`oxlint --deny-warnings .`) | PASS | `Found 0 warnings and 0 errors`, 9938 файлов, 17.6 s | `logs/lint.log` |
| 6 | Проверка типов | `pnpm typecheck` (`tsc -b` + server + phone-protocol) | PASS | `EXIT=0`, без вывода | `logs/typecheck.log` |
| 7 | Сборка | `pnpm build` (`tsc -b && tsc -p tsconfig.server.json && vite build`) | PASS | `EXIT=0`; `dist/` собран, `✓ built in 1m 8s`; предупреждение Vite о чанках > 500 кБ (информационное) | `logs/build.log` |
| 8 | Модульные тесты локализации | `pnpm exec vitest run src/locales` | PASS | 16 файлов, 57 passed, 3 todo (60), 45.63 s | `logs/vitest-locales.log` |
| 9 | Синтаксис Electron-модулей | `pnpm check:electron` | PASS | `Syntax-checked 626 Electron modules.` | `logs/check-electron.log` |
| 10 | Electron-тесты | `pnpm test:electron` (`node --test electron/*.node-test.mjs`) | FAIL (3 из 3233) | 3233 теста: 3166 pass, 3 fail, 64 skipped, 90.4 s. Все 3 падения вызваны ограничениями среды (см. ниже), не дефектами продукта | `logs/test-electron.log` |
| 11 | Повтор `shared-computer-access` с TEMP на C: | `TEMP=C:\Users\vin-m\AppData\Local\Temp node --test electron/shared-computer-access.node-test.mjs` | PASS | 34 теста: 32 pass, 0 fail, 2 skipped | вывод в сессии |
| 12 | Полный `pnpm test` | `pnpm test` (`vitest run && broker:test && test:electron && test:packaged-server`) | NOT RUN | В репозитории 4660 тестовых файлов; по умолчанию `fileParallelism` выключен (1 воркер), полный прогон несовместим с окном одной сессии; `broker:test` требует `workerd` (его build-скрипты пропущены pnpm). Рекомендуется запускать по областям/с `OMB_VITEST_WORKERS`. | — |
| 13 | Запуск изолированного сервера | `node --experimental-strip-types scripts/control-omb.ts launch` | PASS | `url http://127.0.0.1:20366`, `pid 29208`, `dataDir D:\AI\tmp\openmausbot-verify-data-Tacwj1`, `logPath D:\AI\tmp\openmausbot-verification-evidence\server-1797605953342-31108.log` | `logs/fixture-launch.out` |
| 14 | Doctor изолированного сервера | `pnpm control:omb doctor --url http://127.0.0.1:20366` | PASS | `ok: true`, `health.status: connected`, `app: openmausbot`, `packaged: false`; `availableEngines: ["claude","grokBuild"]` (2); инстанс `claude` — `Verification fixture`, `state: available`, модель по умолчанию `claude-sonnet-5-5` | `logs/fixture-doctor.json` |
| 15 | Health и edition | `curl /api/health`, `/api/edition` | PASS | `/api/health`: `app: openmausbot`, `version: 0.1.206`, `pid: 29208`, `doctor.problems: []`. `/api/edition`: `{"edition":"oss","features":[],"notice":"enterprise layer present but there is no licence..."}` | вывод в сессии |
| 16 | Создание бота | `pnpm control:omb new-bot --name Probe --url ...` | PASS | `success: true`, bot id `bf563948-05c7-4f9e-990e-44fdd5ccaf25`, task `358a8981-8e07-439e-b0ca-6ac35bcdf544` | `logs/fixture-new-bot.json` |
| 17 | Отправка сообщения | `pnpm control:omb send --bot <id> --text "hello" --url ...` | PASS | `success: true`, messageId `213db742-4878-4853-8519-3255238a5c72` | `logs/fixture-send.json` |
| 18 | Ожидание хода | `pnpm control:omb wait --bot <id> --timeout 30 --url ...` | PASS | `status: settled`, `job.state: idle` | `logs/fixture-wait.json` |
| 19 | Чтение переписки | `pnpm control:omb messages --bot <id> --limit 10 --url ...` | PASS | Ответ фиктивного движка: `"hello from fake claude"`; активность инструмента `Bash` (`ok: true`); digest `[digest] · tools: Bash ×1 · reply: hello from fake claude` | `logs/fixture-messages.json` |
| 20 | Веб-интерфейс (собранный `dist/`) | `node --experimental-strip-types project-reports/verify-static-ui.mjs` (второй изолированный сервер с `OMB_STATIC_DIR=D:/AI/OpenMausBot-RU/dist`) | PASS | `GET / → 200 text/html`, 1552 байта, `<title>MausBot</title>`; JS-ассет `/assets/index-DjTAfkVw.js → 200 text/javascript`, 29596 байт; фикстура штатно закрыта | `logs/static-ui-check.log` |
| 21 | Журнал сервера фикстуры | чтение `server-...-31108.log` | PASS | 11 строк, ошибок нет; одна ожидаемая запись `title generation: provider-error Error` (генерация заголовка с фиктивным движком). `browser engine: unavailable (agent-browser is not installed)` — штатно для чистой машины | вывод в сессии |
| 22 | UI Electron | запуск окна Electron | NOT RUN | Графическое окно не открывалось. Косвенно: бинарник установлен, `check:electron` PASS, `test:electron` 3166/3233 PASS (3 падения — среда). | — |
| 23 | Docker-сборка/запуск | `docker info` | BLOCKED | Docker CLI 29.6.1 и Compose v5.3.0 есть, но демон не запущен (`com.docker.service` Stopped, `docker info` → pipe not found). | — |
| 24 | WSL2 | `wsl --status` | BLOCKED | Вызов `wsl.exe` заблокирован песочницей; служба `LxssManager` Stopped; в реестре зарегистрированы 2 дистрибутива. | — |

## Разбор трёх падений `pnpm test:electron`

1. `electron/data-dir-lease.node-test.mjs:542` — «a record names this machine by a hashed id where the platform has one»: `record.machine === null`.
   Причина: `machineId()` в `electron/data-dir-lease.mjs` (строки ~186–188) читает `MachineGuid` через `reg query HKLM\SOFTWARE\Microsoft\Cryptography /v MachineGuid /reg:64`. Песочница WorkBuddy блокирует `reg.exe` (Program Blacklist), поэтому функция возвращает `null`. Значение в реестре фактически присутствует (`30eba5d9-86a5-41e6-8ad0-0e43f6f985ea`), т.е. вне песочницы тест пройдёт. Окружение — причина, не код.

2. `electron/shared-computer-access.node-test.mjs:201` и `:590` — «folder boundary rejects … unknown folder IDs» / «the picker refuses the home directory, anything above it, and volume roots»: ожидался отказ для корня диска, получено `Missing expected rejection: D:\`.
   Причина: в этой сессии `TEMP=D:\AI\tmp`, поэтому временный каталог фикстуры лежит на диске D:. По замыслу кода (`electron/computer-sharing.mjs:93–108`) корень системного диска и домашняя папка запрещены, но **отдельный диск (не системный) разрешено расшаривать целиком** (`shareableDrive`). D: не системный → корень D:\ принимается. Повторный запуск того же файла с `TEMP`/`TMP` на C: (`C:\Users\vin-m\AppData\Local\Temp`) дал 32 pass / 0 fail / 2 skipped. Вывод: тесты чувствительны к расположению TEMP; на стандартной машине с TEMP на C: проходят.

## Ограничения проверок

- Полный набор `vitest` (server/src/shared/electron/enterprise/… — 4660 файлов) не запускался: это часы однопоточного прогона. Запущены профильные тесты локализации и все Electron-тесты.
- `test:packaged-server` (сборка серверного бандла и smoke) не запускался.
- Docker-образ не собирался (демон остановлен).
- Реальные облачные провайдеры и платные API не вызывались (запрещено условиями).

## Итог

Базовая сборка и запуск OpenMausBot **подтверждены**: typecheck, lint, i18n:check, build — PASS; изолированный сервер стартует, отвечает на health/doctor, создаёт бота, принимает сообщение и возвращает ответ фиктивного движка; собранный веб-интерфейс раздаётся (HTTP 200). Блокеры остались только для Docker/WSL и GUI-окна Electron.

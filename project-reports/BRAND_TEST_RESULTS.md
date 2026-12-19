# BRAND_TEST_RESULTS — проверки этапа 4.2 (ребрендинг «АгентСфера»)

Дата: 2026-12-19. Ветка `russian-edition`. `git push` не выполнялся.

Окружение: Windows 10 x64, Git Bash, Node v24.19.0 (`PATH="/c/nvm4w/nodejs:$PATH"`), pnpm 10.x, Python 3.12 (Pillow 12.3) для сборки иконок, `@resvg/resvg-js` из зависимостей проекта. TEMP/TMP на `D:\AI\tmp`.

## 1. Сводка

| Проверка | Команда | Статус | Результат |
|---|---|---|---|
| Каталоги локализации | `pnpm i18n:check` | **PASS** | 19 языков, 14 637 английских строк, `ru.json` 100 % (14637/14637), каталоги валидны |
| Локали + бренд + миграция + приватность | `pnpm exec vitest run src/locales server/brand.test.ts server/data-dir-migration.test.ts server/data-dir.test.ts server/data-dir-entry-points.test.ts server/privacy.test.ts scripts/mascot-bodies/catalog.test.mjs shared/bot-body.test.ts shared/object-bodies.test.ts` | **PASS** (после перезапуска `vocabulary.test.ts` отдельно) | 24 файла; 129 passed, 2 skipped, 3 todo; `vocabulary.test.ts` 6/6 (первый прогон под нагрузкой — таймаут 40 с, известная особенность, одиночный прогон 12,4 с PASS) |
| Тесты миграции каталога данных | `pnpm exec vitest run server/data-dir-migration.test.ts server/data-dir.test.ts server/data-dir-entry-points.test.ts` | **PASS** | 3 файла, 38 passed, 2 skipped |
| Настройки/конфиг сервера | `pnpm exec vitest run server/config.test.ts` | **PASS** | 258 passed, 2 skipped |
| Приватность (подробно) | `pnpm exec vitest run server/privacy.test.ts` | **PASS** | 10 passed (значения по умолчанию OFF, env-переключатели) |
| Маскот/аватар | `pnpm exec vitest run src/components/Avatar.test.ts src/components/BotProfileAvatarCard.test.ts src/components/BotSettingsDialog.simple.test.ts src/components/MausBotWelcome.test.ts src/components/MausBotCustomize.test.ts src/components/onboarding/WelcomeFlow.test.ts src/lib/ready-bots.test.ts src/lib/steel-body.test.ts server/bot-look.test.ts server/phone-activity.test.ts scripts/mascot-bodies/catalog.test.mjs shared/bot-body.test.ts shared/object-bodies.test.ts` | **PASS** | 12 файлов, 262 passed (после обновления ожиданий под новый дефолт `circle`) |
| Electron: миграция userData, companion, Cloud, desktop-prefs | `node --test electron/userdata-migration.node-test.mjs electron/companion-settings.node-test.mjs electron/cloud-account.node-test.mjs electron/desktop-prefs.node-test.mjs` | **PASS** | 101 passed, 0 failed |
| Electron: обновления | `pnpm exec vitest run electron/updater.test.mjs` | **PASS** | 17 passed |
| CLI | `pnpm exec vitest run server/cli.test.ts` | **FAIL (2 среды)** | 32 passed, 4 skipped, 2 failed: `EPERM` удаления временного каталога `D:\AI\tmp\omb-muse-models-*` в `server/drivers/muse-code.ts:349` (Windows, TEMP на диске D). Тест `pairingBlock` (бренд «AgentSfera app») — PASS |
| Линтер | `pnpm lint` | **PASS** | 0 warnings, 0 errors, 9939 файлов |
| Типизация | `pnpm typecheck` | **PASS** | exit 0 (`tsc -b`, server, phone-protocol) |
| Сборка веб-интерфейса | `pnpm build` | **PASS** | exit 0; `dist/index.html`: `<html lang="ru">`, `<title>АгентСфера</title>` |
| Сборка сервера | `pnpm build:server` | **PASS** | exit 0, `dist-server/` собран |
| Electron-модули | `pnpm check:electron` | **PASS** | 629 модулей синтаксически проверены |
| Smoke изолированного сервера | `node --experimental-strip-types scripts/control-omb.ts launch` + `control:omb doctor/new-bot/send/wait/messages` | **PASS** | doctor `ok: true` (engines: claude, grokBuild); бот создан; сообщение обработано; ответ `hello from fake claude` |
| Отсутствие нежелательных сетевых обращений | анализ журнала сервера smoke-фикстуры | **PASS** | в логе только `http://127.0.0.1:21184/21185`; совпадений `posthog|cloud.openmausbot|raw.githubusercontent|announcement|daily checkin|devs report|openmausbot.com` — 0 |
| Создание новых данных (отдельная фикстура) | `fixture-fresh.mjs` с `USERPROFILE/HOME=D:\AI\tmp\omb-fresh-*`, без `OMB_DATA_DIR` | **PASS** | создан `…\.agentsfera` (entries: `events`, `native`), `.openmausbot` не создан |
| Миграция существующих данных + откат | `fixture-migrate.mjs` с legacy `…\.openmausbot` (config.json, bots/a.json) | **PASS** | `…\.openmausbot` скопирован в `…\.agentsfera`; маркер `brand-migration.json` `{from,to,at,mode:"copy",sourceKept:true}`; исходник сохранён; `rollbackDataDir` удалил только копию, исходник жив |
| Git push | — | **NOT RUN** | по ограничению сессии |
| Визуальный GUI-прогон Electron и установщика | — | **BLOCKED** | нет дисплея в среде; установщик Windows не пересобирался (этап №10) |
| Полный `pnpm test` (все ~4660 файлов) | — | **NOT RUN** | объём вне рамок этапа 4.2; запускались целевые наборы |

## 2. Подробности ключевых прогонов

### 2.1. Каталоги локализации

```
ru.json: 100% (14637/14637)
locale catalogs valid (19 languages, 14637 English strings)
```

### 2.2. Целевой набор vitest (локали, бренд, миграция, приватность)

Первый прогон: `1 failed | 23 passed (24)`, `1 failed | 128 passed | 2 skipped | 3 todo (134)` — единственное падение: таймаут 40 с `src/locales/vocabulary.test.ts:128` (сканирование ~10 тыс. файлов под нагрузкой). Одиночный прогон:

```
✓ src/locales/vocabulary.test.ts (6 tests) 12423ms
Test Files  1 passed (1)
Tests       6 passed (6)
```

### 2.3. Маскот/аватар

После изменения дефолта тела аватара на `circle` и удаления растрового унаследованного маскота обновлены ожидания тестов (`shared/bot-body.test.ts`, `scripts/mascot-bodies/catalog.test.mjs`, `BotProfileAvatarCard.test.ts`, `BotSettingsDialog.simple.test.ts`, `Avatar.test.ts`). Итог: 12 файлов, 262 passed. `Avatar.test.ts` после финальной правки — 22 passed.

### 2.4. Electron node-тесты

```
ℹ tests 101
ℹ pass 101
ℹ fail 0
ℹ skipped 0
```

`electron/updater.test.mjs` (vitest): 17 passed.

### 2.5. CLI `server/cli.test.ts`

- PASS: `the pairing block > still gives the camera a QR for an address the phone app refuses, and says what the app needs` — после перевода `server/cli-pairing.ts` на `BRAND.latinName`.
- FAIL (среда): `serve: starts the server, prints the pairing link, and stops on SIGTERM` и `serve --lan > answers on this network's address...` — дочерний сервер падает на старте из-за `EPERM` в `refreshModels` (`server/drivers/muse-code.ts:349`, `rmSync(cwd)` для `D:\AI\tmp\omb-muse-models-*`). Не связано с ребрендингом; воспроизводится при TEMP на диске D. Остаточные каталоги `omb-muse-models-*` в `D:\AI\tmp` созданы этим тестом.

### 2.6. Сборки

- `pnpm build` — EXIT=0, 1m 6s, предупреждение о размере чанков (не ошибка).
- `pnpm build:server` — EXIT=0.
- `pnpm check:electron` — `Syntax-checked 629 Electron modules.`
- `pnpm typecheck` — без ошибок.
- `pnpm lint` — `Found 0 warnings and 0 errors. Finished in 1.7s on 9939 files`.

### 2.7. Фикстуры данных

**Существующие данные → миграция:**

```json
{
  "dataDir": "D:\\AI\\tmp\\omb-fixture-KQQ5As\\.agentsfera",
  "targetExists": true,
  "copiedConfig": "{\"language\":\"ru\"}",
  "copiedBot": "bot",
  "sourceKept": true,
  "marker": {
    "from": "D:\\AI\\tmp\\omb-fixture-KQQ5As\\.openmausbot",
    "to": "D:\\AI\\tmp\\omb-fixture-KQQ5As\\.agentsfera",
    "at": "2026-12-19T13:18:19.248Z",
    "mode": "copy",
    "sourceKept": true
  },
  "entries": ["bots", "brand-migration.json", "config.json", "events", "native"]
}
{"rolledBack":true,"targetAfterRollback":false,"sourceStillThere":true}
```

**Новые данные:**

```json
{"dataDir":"D:\\AI\\tmp\\omb-fresh-aG8MSV\\.agentsfera","targetExists":true,"entries":["events","native"],"legacyCreated":false}
```

### 2.8. Smoke изолированного сервера

- `launch`: `http://127.0.0.1:21184`, pid 25372, dataDir `D:\AI\tmp\openmausbot-verify-data-WhPsRD`, лог `D:\AI\tmp\openmausbot-verification-evidence\server-1797686231945-20880.log`.
- `doctor`: `ok: true`, `availableEngines: ["claude","grokBuild"]`.
- `new-bot Probe`: id `61b0a6b1-e315-4770-a969-2a518be096f0`.
- `send "hello"` → task `21897104-17b9-4f52-98eb-240ec2114873`; `wait` → settled; `messages` → ответ `hello from fake claude`.
- Журнал сервера: только локальные адреса; внешних обращений нет.
- После проверки лаунчер остановлен, сервер не отвечает (`curl` → остановлен).

## 3. Ограничения проверки

- Визуальный GUI Electron и установщик не проверялись (нет дисплея; пересборка установщика — этап №10).
- Полный прогон всех тестов репозитория не выполнялся; изменённые области покрыты целевыми наборами.
- Документационный сайт `apps/docs` после массовой замены бренда требует редакторской вычитки (см. `STAGE_04_REBRANDING.md`, раздел 8).

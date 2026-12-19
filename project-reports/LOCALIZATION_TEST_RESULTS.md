# Результаты проверок этапа №2 (русификация)

Дата: 2026-12-19. Все журналы — в `project-reports/logs/*-final.log`, `*-mid*.log`.

## 1. Обязательный набор

| Проверка | Результат | Журнал / примечание |
|---|---|---|
| `pnpm i18n:check` | **PASS** | `i18n-check-final.log`: 19 языков, 14 557 английских строк, EXIT=0 |
| `pnpm exec vitest run src/locales` | **PASS** | `vitest-locales-final.log`: 16 файлов, 57 passed, 3 todo |
| `pnpm lint` | **PASS** | `lint-final.log`: 0 warnings, 0 errors, 9940 файлов |
| `pnpm typecheck` | **PASS** | `typecheck-final.log`, EXIT=0 |
| `pnpm build` | **PASS** | `build-final.log`: 6795 модулей, vite build OK |
| `pnpm check:electron` | **PASS** | `check-electron-final.log`: 626 модулей |
| `pnpm exec vitest run src/locales/server-lines.test.ts` | **PASS** | 8/8, PENDING = 0 |

## 2. Серверные модули, затронутые локализацией

| Набор | Результат |
|---|---|
| `server/routine-requests.test.ts`, `server/app-triggers.test.ts`, `server/computer-wait.test.ts`, `server/quota-switch.test.ts`, `server/computer-engine-removal.test.ts`, `server/cloud-credit-moves.test.ts`, `shared/plain-time-zone.test.ts` | 7 файлов, **278 passed** (`vitest-subagents-modules.log`) |
| `server/live-call-record.test.ts`, `server/webhook-requests.test.ts`, `server/host/delegated-level.test.ts`, `server/store.test.ts` | **204 passed**, 1 skipped (`vitest-last-area.log`, повторный прогон) |
| `server/browser/viewers/stream-v2.test.ts`, `server/routes/browser-viewers.test.ts` | **100 passed** (вместе со стражем 108) |
| `server/drivers/acp/quiet-status.test.ts`, `server/drivers/acp/quiet-watch.test.ts`, `server/first-reply-rescue.test.ts`, `server/host/warm-summary-host.test.ts`, `src/lib/server-word-contracts.test.ts`, `src/lib/fixed-server-lines.test.ts` | **625 passed**, 2 skipped; `first-reply-rescue` отдельно 25/25 после правки |
| `server/auto-approve*.test.ts`, `server/host/ask-cards.test.ts`, `server/model-requests.test.ts`, `server/outbound-hold.test.ts`, `server/profile-requests*.test.ts`, `server/read-and-draft*.test.ts`, `server/skill-request-card.test.ts`, `server/team-memory-requests.test.ts`, `server/team-setup-requests.test.ts`, `server/host/proactive*.test.ts` | 15 файлов, все **PASS** (после импорта `serverLine` в `team-setup-requests.ts`: 84/84) |

## 3. Electron

| Проверка | Результат | Примечание |
|---|---|---|
| `node --test electron/lend-automatically.node-test.mjs` | **PASS** | 27/27, EXIT=0 (`test-lend-automatically.log`) — целевой тест журнала этапа 2 |
| `node --test electron/data-dir-lease.node-test.mjs` | **PASS** | 26 pass, 12 skip, 0 fail (`test-data-dir-lease.log`) — `reg.exe` доступен |
| `pnpm test:electron` (TEMP на D:) | **PASS (2 средовых)** | 3233 теста: 3170 pass, 2 fail, 61 skip (`test-electron-final.log`); оба падения — `shared-computer-access` |
| `TEMP=C:\...\Temp node --test electron/shared-computer-access.node-test.mjs` | **PASS** | 32 pass, 0 fail, 2 skip (`test-shared-computer-access-final.log`) |

## 4. Изолированный smoke-тест (docs/verification/README.md)

| Шаг | Результат |
|---|---|
| `node --experimental-strip-types scripts/control-omb.ts launch` | **PASS**: `http://127.0.0.1:20757`, временный data dir на D:, лог в `D:\AI\tmp\openmausbot-verification-evidence` |
| `pnpm control:omb doctor --url ...` | **PASS**: `ok: true`, движки `claude`, `grokBuild` |
| `pnpm control:omb new-bot --name ProbeRU --url ...` | **PASS**: бот `01aa5443-…` |
| `pnpm control:omb send --bot … --text "hello"` | **PASS** |
| `pnpm control:omb wait --bot … --timeout 30` | **PASS**: settled, `idle` |
| `pnpm control:omb messages --bot … --limit 10` | **PASS**: ответ фиктивного движка «hello from fake claude» |
| `GET /api/edition` | `{"edition":"oss","features":[],"notice":"enterprise layer present but there is no licence…"}` |
| Русские строки сервера из каталога (`serverLine("ru", …)`) | **PASS**: `routines.card.dailyAt`, `quotaSwitch.switchedCardWaiting`, `computerWait.waiting`, `firstReply.waiting`, `skills.enableTitle` — русский текст; `en`/`de` — соответствующие языки |
| `node --experimental-strip-types project-reports/verify-static-ui.mjs` | **PASS**: `GET /` → 200 text/html (title `MausBot`), ассет `/assets/index-*.js` → 200, фикстура закрыта |

Фикстуры остановлены точечно по PID; временные каталоги `D:\AI\tmp\openmausbot-verify-data-*` удалены.

## 5. Визуальная проверка экранов

**BLOCKED**: в этой среде нет графического дисплея для GUI Electron и браузера с ручной проверкой вёрстки. Программно подтверждены: раздача веб-интерфейса, дефолтный русский язык (юнит-тесты `language-preference` и Electron-тесты языка), русские серверные строки и отсутствие обрезания не проверялись. Рекомендуется выполнить визуальный прогон (первый запуск, создание агента, чат, настройки, коннекторы, провайдеры, автоматизации, меню Electron, ошибки) на машине с дисплеем перед релизом (этап №12).

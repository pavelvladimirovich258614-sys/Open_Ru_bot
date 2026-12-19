# Этап №2 — русификация OpenMausBot-RU

Дата: 2026-12-19. Ветка `russian-edition`. Исполнитель: Qoder (после CLODEx CODE и WorkBuddy AI).

## 1. Итог

| Показатель | Значение |
|---|---|
| Ключей в `en.json` / `ru.json` | 14 557 / 14 557 (**100 %**) |
| Отсутствующих / лишних ключей | 0 / 0 |
| Несовпадений placeholders | 0 |
| Пустых переводов | 0 |
| Совпадений с английским | 180 (бренды, модели, аббревиатуры, имя функции «Skill Burger»; непереведённых предложений нет) |
| Ошибок кодировки (mojibake) | 0 |
| Серверных ключей `server.*` | 742, все в `en`, `de`, `ru` |
| PENDING-строк в `src/locales/server-lines.test.ts` | **0** (было 170) |
| Строк в `ALLOWED` (английский осознанно) | 5 |

Русский язык — язык новых установок по умолчанию (web, desktop, нативное меню); явный выбор пользователя (включая «Системный») сохраняется и имеет приоритет. Это закреплено тестами `src/lib/language-preference.test.ts`, `electron/native-language.node-test.mjs`, `electron/desktop-prefs.node-test.mjs`.

## 2. Что сохранилось от WorkBuddy

- Полный русский каталог всех 14 347 исходных ключей (100 %), `source-hashes.json`, глоссарий `docs/localization-ru.md`.
- Русский по умолчанию в web/desktop/меню, исправленная строка `lending.action.chrome` в `electron/lending-words.mjs`.
- Отчёты этапа №1 в `project-reports/`, журналы в `project-reports/logs/`.

## 3. Что исправлено в этой сессии

### 3.1. Терминология каталога (по глоссарию `docs/localization-ru.md`)

Найдено расхождение: «Routine» переводился четырьмя способами (процедура / расписание / рутина / автоматизация), «Thread» — шестью (ветка / поток / тред / диалог / обсуждение / беседа). Приведено к глоссарию: **автоматизация** и **беседа** (плюс согласование рода, ~210 строк `src/locales/ru.json`).

- `server/host/first-hour-words.ts`: русская форма множественного числа «рутина/рутины/рутин» → «автоматизация/автоматизации/автоматизаций».

### 3.2. Захардкоженные серверные строки: 170 → 0

Строки перенесены в `server.*` каталоги (`en.json`, `de.json`, `ru.json`) и выводятся через `serverLine(language, key, params)` с языком пользователя/беседы:

| Область | Строк | Файлы |
|---|---:|---|
| runs and routines | 46 | `server/routine-requests.ts`, `server/app-trigger-requests.ts`, `server/webhook-requests.ts`, `packages/phone-protocol/src/plain-time-zone.ts` |
| AI engines and limits | 45 | `server/quota-switch.ts`, `server/computer-engine-removal.ts`, `server/cloud-credit-moves.ts`, `server/index.ts` |
| questions, approvals and setup cards | 32 | `server/host/ask-cards.ts`, `server/auto-approve.ts`, `server/model-requests.ts`, `server/profile-requests.ts`, `server/outbound-hold.ts`, `server/read-and-draft.ts`, `server/skill-request-card.ts`, `server/team-memory-requests.ts`, `server/team-setup-requests.ts`, `server/index.ts`; 2 строки `default-bot.ts` → `ALLOWED` |
| restarts, stops and context | 23 | `server/drivers/acp/quiet-status.ts`, `server/host/warm-summary-host.ts`, `server/first-reply-rescue.ts`, `server/index.ts` |
| computers and the browser | 20 | `server/computer-wait.ts`, `server/surface.ts`, `server/browser/viewers/stream-v2.ts`, `server/index.ts` |
| rooms and teammates | 3 | `server/host/delegated-level.ts`, `server/store.ts` |
| calls | 1 | `server/live-call-record.ts` (текст строки звонка — через каталог) |

Особенности реализации:

- `quiet-status.ts` переведён на существующий механизм `chat.notice.*` с кодами (`chatNotice(key, params)` + `quietNoticeText`), клиент переводит по ключу; добавлено 8 новых `chat.notice.*` и 7 `chat.notice.part.*` ключей.
- `liveCallRowText` и `firstReplyWaitingName` в `packages/phone-protocol` остаются английскими фолбэками для клиентов, не знающих соответствующую структуру; сервер пишет локализованный текст. Для `liveCallRowText` добавлена запись в `ALLOWED` с обоснованием; `first-reply-rescue` полностью перенесён в каталог (включая закрытие оставшихся уведомлений при рестарте).
- `default-bot.ts`: английский текст вступления хранится осознанно — клиенты с `helperIntro` рисуют его из переведённых `helperIntro.*`; 2 строки добавлены в `ALLOWED`.
- Для всех кастомных `language`-зависимостей в `server/index.ts` передаётся `threadLanguage` (`personLanguages.forThread`) или `personLanguages.forLine`; при отсутствии языка выводится тот же английский текст из каталога, поэтому существующие тесты не менялись.
- Найденная стражем `everyday-words` формулировка «server» в тексте повтора запроса заменена на «service error» (тестами текст не проверялся).
- Ключ `server.computerWait.ordinal` заменён на четыре ключа с суффиксами (`ordinalSt/Nd/Rd/Th`) — у всех языков один placeholder `{position}`.

### 3.3. Проверка Electron из журнала этапа 2

- `electron/lend-automatically.node-test.mjs`: **27 из 27 PASS** (несовпадение `lending.action.chrome` исправлено коммитом `6c74116`).
- `electron/data-dir-lease.node-test.mjs`: **26 pass, 12 skip, 0 fail** (`reg.exe` в этом окружении доступен).
- Полный `pnpm test:electron`: 3233 теста, 3170 pass, 2 fail (только `shared-computer-access` при `TEMP` на диске D:), 61 skip. С `TEMP` на C: `shared-computer-access` — 32 pass, 0 fail, 2 skip.

## 4. Проверки

См. `project-reports/LOCALIZATION_TEST_RESULTS.md`. Итог: `i18n:check`, `vitest src/locales`, `lint`, `typecheck`, `build`, `check:electron`, тесты затронутых серверных модулей, целевые Electron-тесты и изолированный smoke-фикстура — **PASS**. Визуальный GUI-прогон экранов — **BLOCKED** (нет GUI/дисплея; проверены HTML-раздача и рендер RU/DE/EN серверных строк программно).

## 5. Коммиты

| Коммит | Содержание |
|---|---|
| `238aded` | терминология по глоссарию; серверные строки AI engines, routines, app triggers, computer waits |
| `7fce32f` | calls, webhooks, handoffs, goals, computer waits, browser notices |
| `dc2722e` | ACP quiet notices, compaction, first-reply rescue, image errors |
| `f474f13` | последние PENDING-строки (approvals, setup cards, skills, rescue); PENDING пуст |
| `d208c8f` | ordinal-ключи с едиными placeholders |
| `aa1af34` | «service error» вместо «server error» в уведомлении повтора |

Документы этапа №2 — отдельный коммит; `git push` не выполнялся.

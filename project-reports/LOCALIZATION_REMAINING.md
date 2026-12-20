# Остаток по локализации OpenMausBot-RU

Обновлено: 2026-12-19 (после прохода по остаткам UI-копирайта, коммит `f3cb071`).

## 1. Каталог

- `en.json` и `ru.json`: 14 637 / 14 637 ключей, **100 %**. Пропусков, пустых значений и расхождений placeholders нет (`pnpm i18n:check` — PASS).
- Совпадения с английским — только названия продуктов/сервисов/моделей, аббревиатуры, имя функции «Skill Burger», пример `Mac mini`. Переводу не подлежат по глоссарию.
- `server.*`-ключи добавлены в `en`, `de`, `ru` (остальные языки — английский фолбэк, как и раньше).

## 2. Серверные строки

- `PENDING` в `src/locales/server-lines.test.ts`: **0** (было 170). `ALLOWED`: 5 записей с обоснованием.
- Дополнительно локализованы пользовательские строки карточек вне стражей (шаг 3 этапа №4):
  - `ACTION_TITLE` вебхуков и триггеров приложений (`server.webhooks.action.*`, `server.appTriggers.action.*`);
  - действия/детали карточки автоматизаций (`server.routines.action.*`, `server.routines.card.*`: заголовок с `for @bot`, `Action:/Name:/Schedule:/Instructions:`, `· Remains paused`, `Now`, `None`);
  - `Why:` (`server.common.why`), переходы моделей и примечания (`server.common.*`, `server.modelRequest.summarySuffix`);
  - карточка профиля (`server.profileRequest.*`: метки полей, `on/off`, рабочая папка, профиль браузера, личная папка, примечания);
  - карточка настройки команды (`server.teamSetup.*`: удаление, отделы, операции, chief of staff, MCP, поля, примечания, заголовки).
- Формулировки приведены к правилу `words.test.ts` («folder»/«installation» вместо «workspace»), ожидания в `profile-requests.test.ts` и `team-setup-requests.test.ts` обновлены под новую точную копирайт-норму.

## 3. «Skill Burger»

Оставлено как имя функции upstream (8 en / 9 ru строк; согласовано с глоссарием «названия функций не переводим»). Решение о переименовании — за владельцем при ребрендинге (D5 в `STAGE_04_BRAND_AUDIT.md`).

## 4. Что остаётся английским осознанно

1. Идентификаторы действий карточек (`Allow`/`Deny`, `Enable`/`Rename`/`Update`, `Delete bot`/`Apply setup`, `Remember`/`Skip`, `Cancel`) — по ним клиент и сервер различают ответ (`src/lib/card-answer.ts`, `OptionCard.tsx`).
2. Имена инструментов и API-параметры (`schedule_routine`, `stage_skill`, `trigger_info` и т. п.), технические идентификаторы, имена сторонних моделей/продуктов, технические журналы разработчика.
3. Промпты для модели (намеренно английские).
4. `ALLOWED` в `server-lines.test.ts` (5 строк совместимости).
5. Технический вывод CLI `openmausbot doctor` и `server/doctor/**` (заголовки и тексты проверок, `doctor/command.ts`, `headless/commands.ts`, логи `[doctor]`, отчёт `self-doctor` для `app_settings doctor`) — только английский: это CLI, серверные логи и текст-инструкция для модели («перескажи человеку своими словами»), в интерфейсе приложения он не показывается, а механизма локализации CLI в проекте нет (`serverLine` покрывает только строки, которые сервер пишет людям в приложение).

## 5. Кандидаты на следующий проход (не входили в шаг 3)

Английские пользовательские строки вне текущих стражей, обнаруженные контрольным поиском:

- `server/doctor/checks/*` — заголовки/тексты проверок (CLI doctor; оставлены английскими осознанно, см. п. 4.5);
- `server/boat-sign-in.ts`, `server/boat-sign-in-host.ts` — HTML-страницы входа Boat;
- `server/drivers/*` — `title`/`warning` обновлений и предупреждений (Codex, Claude Code, Muse Code, WSL);
- ошибки валидации (`RoutineRequestError` и аналогичные) — идут модели/в API, а не в UI;
- пунктирный аудит `src/` и `electron/` (список `HARDCODED` в `words.test.ts`) перед этапом №12.

Локализованы в проход 2026-12-21: `server/spend.ts` (`server.spend.*`), `server/host/access-requests.ts` (`server.access.*`) и `server/host/share-notice.ts` (`server.share.botShared*`, `server.common.anAdmin`).

## 6. Известные ограничения

1. Визуальная проверка GUI — BLOCKED (нет дисплея), выполнить на машине с дисплеем (этап №12).
2. Хеши `source-hashes.json` для новых ключей — зафиксировать на релизном шаге (`node scripts/generate-locale.mjs --record-hashes`).
